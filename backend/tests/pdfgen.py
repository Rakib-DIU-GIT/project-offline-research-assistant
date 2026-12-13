"""Programmatic generation of realistic research-paper PDFs for tests (PyMuPDF)."""

from __future__ import annotations

from pathlib import Path

import pymupdf

PAGE_W, PAGE_H = 595, 842
MARGIN_X, TOP, BOTTOM = 56, 70, 720
HYPHENATE = {"convolutional": "convo-lutional", "classification": "classifi-cation", "experimentation": "experimen-tation"}


def _wrap(text: str, width: float, size: float, font: str = "helv") -> list[str]:
    """Greedy wrap. Words in HYPHENATE are split with a visible hyphen at the end of a line (like real typesetting)."""
    lines: list[str] = []
    cur = ""
    for word in text.split():
        base = word.strip(".,;:()").lower()
        if base in HYPHENATE and cur:
            head, tail = HYPHENATE[base].split("-")
            lead = word[: len(word) - len(word.lstrip("(")) ]
            cand = f"{cur} {lead}{head}-"
            if pymupdf.get_text_length(cand, font, size) <= width:
                lines.append(cand)
                cur = tail + word[len(word.rstrip(".,;:)")):]
                continue
        cand = f"{cur} {word}".strip()
        if pymupdf.get_text_length(cand, font, size) <= width:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


class _Writer:
    def __init__(self, doc: pymupdf.Document, header: str | None, footer: str | None, columns: int):
        self.doc, self.header, self.footer, self.columns = doc, header, footer, columns
        self.page: pymupdf.Page | None = None
        self.col = 0
        self.y = TOP
        self.col_top = TOP
        self.new_page()

    def col_x(self) -> tuple[float, float]:
        total = PAGE_W - 2 * MARGIN_X
        if self.columns == 1 or self.in_front:
            return MARGIN_X, MARGIN_X + total
        gap = 20
        w = (total - gap) / 2
        x0 = MARGIN_X + self.col * (w + gap)
        return x0, x0 + w

    in_front = True

    def new_page(self) -> None:
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        n = self.doc.page_count
        if self.header:
            self.page.insert_text((MARGIN_X, 36), self.header, fontsize=8, fontname="helv")
        if self.footer:
            self.page.insert_text((MARGIN_X, 815), self.footer.format(n=n), fontsize=8, fontname="helv")
        self.col, self.y, self.col_top = 0, TOP, TOP

    def advance(self, need: float) -> None:
        if self.y + need > BOTTOM:
            if self.columns == 2 and not self.in_front and self.col == 0:
                self.col, self.y = 1, self.col_top
            else:
                self.new_page()

    def line(self, text: str, size: float, font: str = "helv", lead: float | None = None) -> None:
        lead = lead or size * 1.3
        self.advance(lead)
        x0, _ = self.col_x()
        self.page.insert_text((x0, self.y + size), text, fontsize=size, fontname=font)
        self.y += lead

    def paragraph(self, text: str, size: float = 10.5, gap: float = 9) -> None:
        x0, x1 = self.col_x()
        for ln in _wrap(text, x1 - x0, size):
            self.line(ln, size)
        self.y += gap

    def heading(self, text: str, size: float = 12) -> None:
        self.y += 6
        self.advance(size * 3)
        self.line(text, size, "hebo")
        self.y += 2


def build_paper_pdf(
    path: Path, *, title: str, authors: list[str], affiliation: str = "Department of Computer Science, Example University",
    abstract: str, keywords: list[str] | None, sections: list[tuple[str, list[str]]], references: list[str],
    header: str | None = "Journal of Offline Research - 2023", footer: str | None = "Page {n}", columns: int = 1,
    metadata_title: str | None = None, year_line: str | None = "Published 2023",
) -> Path:
    doc = pymupdf.open()
    w = _Writer(doc, header, footer, columns)
    for ln in _wrap(title, PAGE_W - 2 * MARGIN_X, 18, "hebo"):
        w.line(ln, 18, "hebo", 23)
    w.y += 6
    w.line(", ".join(authors), 11)
    w.line(affiliation, 9)
    if year_line:
        w.line(year_line, 9)
    w.y += 8
    w.heading("Abstract")
    w.paragraph(abstract, 10)
    if keywords:
        w.paragraph("Keywords: " + ", ".join(keywords), 9)
    w.in_front = False
    w.col_top = w.y
    for heading, paras in sections:
        w.heading(heading)
        for p in paras:
            w.paragraph(p)
    w.in_front = False
    w.heading("References")
    for i, ref in enumerate(references, start=1):
        w.paragraph(f"[{i}] {ref}", 8.5, gap=3)
    doc.set_metadata({"title": metadata_title or "", "author": "", "creationDate": "D:20230115120000"})
    doc.save(str(path))
    doc.close()
    return path


def build_scanned_pdf(path: Path, text: str = "This page is only an image of printed text and has no text layer.") -> Path:
    """Image-only PDF: text is rasterised, no text layer."""
    src = pymupdf.open()
    p = src.new_page(width=PAGE_W, height=PAGE_H)
    p.insert_text((60, 120), text, fontsize=14)
    pix = p.get_pixmap(dpi=100)
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_image(page.rect, pixmap=pix)
    doc.save(str(path))
    return path


def build_encrypted_pdf(path: Path, password: str = "secret") -> Path:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), "Confidential research paper content that should not be readable without the password.")
    doc.save(str(path), encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
    return path


def build_empty_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(path))
    return path


def build_corrupted_pdf(path: Path, source: Path | None = None) -> Path:
    """Valid %PDF- header followed by garbage: passes the cheap upload checks but cannot be parsed."""
    path.write_bytes(b"%PDF-1.7\n" + bytes(range(256)) * 20 + b"\nendobj garbage trailer\n")
    return path
