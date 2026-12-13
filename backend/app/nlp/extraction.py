"""PDF text extraction with PyMuPDF: per-page, reading-order aware, with layout info for metadata."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

from app.core.errors import IngestionError
from app.nlp.ocr import OCR_HELP, OcrEngine

log = logging.getLogger(__name__)

MIN_PAGE_CHARS = 25  # fewer non-space characters than this => page has no usable text layer


@dataclass
class Line:
    text: str
    size: float
    bold: bool


@dataclass
class Block:
    bbox: tuple[float, float, float, float]
    lines: list[Line]

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    @property
    def size(self) -> float:
        return max((line.size for line in self.lines), default=0.0)

    @property
    def bold(self) -> bool:
        return bool(self.lines) and all(line.bold for line in self.lines)


@dataclass
class PageContent:
    number: int  # 1-based
    text: str
    blocks: list[Block]
    width: float
    height: float
    image_count: int = 0
    ocr: bool = False


@dataclass
class ExtractionResult:
    pages: list[PageContent]
    page_count: int
    pdf_meta: dict[str, str] = field(default_factory=dict)
    used_ocr: bool = False
    ocr_pages: list[int] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.pages if p.text)

    @property
    def characters(self) -> int:
        return sum(len(p.text) for p in self.pages)


def _char_count(text: str) -> int:
    return sum(1 for ch in text if not ch.isspace())


def order_blocks(blocks: list[Block], page_width: float, page_height: float = 0.0) -> list[Block]:
    """Reading order: top-to-bottom, but left column before right column for two-column layouts.

    Blocks spanning the page centre ("wide": titles, figures, abstracts) split the page into bands;
    inside each band, if there are blocks in both halves, the left column is read first.
    """
    if not blocks:
        return []
    if page_height:  # running headers / footers live in the margins: keep them first / last regardless of columns
        head = [b for b in blocks if b.bbox[3] < page_height * 0.07]
        foot = [b for b in blocks if b.bbox[1] > page_height * 0.93]
        rest = [b for b in blocks if b not in head and b not in foot]
        key = lambda b: (b.bbox[1], b.bbox[0])  # noqa: E731
        return sorted(head, key=key) + order_blocks(rest, page_width) + sorted(foot, key=key)
    mid = page_width / 2
    tol = page_width * 0.04

    def is_wide(b: Block) -> bool:
        x0, _, x1, _ = b.bbox
        return x0 < mid - tol and x1 > mid + tol

    ordered = sorted(blocks, key=lambda b: (round(b.bbox[1], 1), b.bbox[0]))
    out: list[Block] = []
    band: list[Block] = []

    def flush() -> None:
        if not band:
            return
        left = [b for b in band if b.bbox[2] <= mid + tol]
        right = [b for b in band if b.bbox[0] >= mid - tol and b not in left]
        if left and right and len(left) + len(right) == len(band):
            out.extend(sorted(left, key=lambda b: b.bbox[1]))
            out.extend(sorted(right, key=lambda b: b.bbox[1]))
        else:
            out.extend(band)
        band.clear()

    for b in ordered:
        if is_wide(b):
            flush()
            out.append(b)
        else:
            band.append(b)
    flush()
    return out


def merge_fragmented_blocks(blocks: list[Block]) -> list[Block]:
    """Some PDFs emit one block per line. Consecutive blocks in the same column that are tightly spaced and not
    indented belong to one paragraph, so join them (paragraph gaps / indents keep them apart)."""
    out: list[Block] = []
    for b in blocks:
        if out:
            a = out[-1]
            size = max(a.size, 1.0)
            gap = b.bbox[1] - a.bbox[3]
            same_col = abs(b.bbox[0] - a.bbox[0]) < 3 and abs(b.size - a.size) < 0.6 and a.bold == b.bold
            if same_col and -size * 0.5 <= gap < size * 0.45 and len(a.lines) <= 80:
                a.lines.extend(b.lines)
                a.bbox = (min(a.bbox[0], b.bbox[0]), a.bbox[1], max(a.bbox[2], b.bbox[2]), b.bbox[3])
                continue
        out.append(Block(b.bbox, list(b.lines)))
    return out


def _page_blocks(page: fitz.Page) -> tuple[list[Block], int]:
    data = page.get_text("dict")
    blocks: list[Block] = []
    images = 0
    for raw in data.get("blocks", []):
        if raw.get("type") == 1:
            images += 1
            continue
        lines: list[Line] = []
        for ln in raw.get("lines", []):
            spans = ln.get("spans", [])
            text = "".join(s.get("text", "") for s in spans).rstrip()
            if not text.strip():
                continue
            size = max((s.get("size", 0.0) for s in spans), default=0.0)
            bold = any((s.get("flags", 0) & 16) or "bold" in s.get("font", "").lower() for s in spans)
            lines.append(Line(text=text, size=float(size), bold=bool(bold)))
        if lines:
            blocks.append(Block(bbox=tuple(raw["bbox"]), lines=lines))
    return blocks, images


def extract_pdf(
    path: Path,
    ocr: OcrEngine | None = None,
    progress: Callable[[int, int], None] | None = None,
    cancel_check: Callable[[], None] | None = None,
) -> ExtractionResult:
    """Extract text per page. Raises IngestionError(code=corrupted_pdf|encrypted_pdf|no_extractable_text|ocr_unavailable|ocr_failed)."""
    try:
        doc = fitz.open(path)
    except Exception as exc:  # noqa: BLE001
        raise IngestionError("The file could not be opened as a PDF; it appears to be corrupted.", code="corrupted_pdf") from exc

    with doc:
        if doc.needs_pass:
            raise IngestionError(
                "The PDF is password protected. Remove the password and upload it again.", code="encrypted_pdf"
            )
        if doc.page_count == 0:
            raise IngestionError("The PDF contains no pages.", code="corrupted_pdf")

        meta = {k: (v or "") for k, v in (doc.metadata or {}).items() if isinstance(v, str) or v is None}
        pages: list[PageContent] = []
        failures = 0
        for i in range(doc.page_count):
            if cancel_check:
                cancel_check()
            try:
                page = doc[i]
                blocks, images = _page_blocks(page)
                blocks = merge_fragmented_blocks(order_blocks(blocks, page.rect.width, page.rect.height))
                text = "\n\n".join(b.text for b in blocks)
                pages.append(PageContent(i + 1, text, blocks, page.rect.width, page.rect.height, images))
            except Exception as exc:  # noqa: BLE001
                failures += 1
                log.warning("page %d could not be read: %s", i + 1, type(exc).__name__)
                pages.append(PageContent(i + 1, "", [], 0.0, 0.0, 0))
            if progress:
                progress(i + 1, doc.page_count)
        if failures == doc.page_count:
            raise IngestionError("No page of the PDF could be read; the file appears to be corrupted.", code="corrupted_pdf")

        result = ExtractionResult(pages=pages, page_count=doc.page_count, pdf_meta=meta)

        blank = [p for p in pages if _char_count(p.text) < MIN_PAGE_CHARS]
        if blank and (ocr is not None and ocr.usable):
            for p in blank:
                if cancel_check:
                    cancel_check()
                try:
                    text = ocr.ocr_page(doc[p.number - 1]).strip()
                except Exception as exc:  # noqa: BLE001
                    log.warning("OCR failed on page %d: %s", p.number, type(exc).__name__)
                    if len(blank) == len(pages):
                        raise IngestionError(f"OCR failed: {str(exc)[:160]}", code="ocr_failed") from exc
                    continue
                if _char_count(text) >= MIN_PAGE_CHARS:
                    p.text, p.ocr = text, True
                    result.ocr_pages.append(p.number)
            result.used_ocr = bool(result.ocr_pages)

        if result.characters == 0 or all(_char_count(p.text) < MIN_PAGE_CHARS for p in pages):
            has_images = any(p.image_count for p in pages)
            ocr_tried = ocr is not None and ocr.usable
            if has_images and not ocr_tried:
                raise IngestionError(OCR_HELP, code="ocr_unavailable")
            raise IngestionError(
                "No extractable text was found in this PDF"
                + (" (OCR ran but recognised no text)." if ocr_tried else "."),
                code="no_extractable_text",
            )
        return result
