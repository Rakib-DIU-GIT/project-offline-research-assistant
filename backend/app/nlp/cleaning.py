"""Text cleaning that keeps page boundaries: de-hyphenation, header/footer removal, unicode normalisation."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field

from app.nlp.extraction import PageContent

PAGE_NUM_RE = re.compile(r"^\s*[-–—]?\s*(?:page\s*)?\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?\s*[-–—]?\s*$", re.IGNORECASE)
SENTENCE_END = tuple('.!?:;"”)]')
HEADING_LIKE_RE = re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+)?[A-Z][A-Za-z &/\-]{2,45}$")


@dataclass
class CleanPage:
    number: int
    text: str


@dataclass
class CleaningStats:
    chars_before: int = 0
    chars_after: int = 0
    headers_footers_removed: int = 0
    hyphenations_fixed: int = 0
    removed_examples: list[str] = field(default_factory=list)
    sample_before: str = ""
    sample_after: str = ""


@dataclass
class CleanedDocument:
    pages: list[CleanPage]
    full_text: str
    page_spans: list[tuple[int, int, int]]  # (page number, start, end) offsets into full_text
    stats: CleaningStats

    def page_at(self, offset: int) -> int:
        for page, start, end in self.page_spans:
            if start <= offset < end + 2:
                return page
        return self.page_spans[-1][0] if self.page_spans else 1


_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏⁠﻿]")


def normalize_text(text: str) -> str:
    """Unicode (NFKC: expands ligatures such as fi/fl), dashes, control chars, whitespace."""
    text = text.replace("­\n", "-\n").replace("­", "")
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("‐", "-").replace("‑", "-").replace(" ", " ")
    text = _CTRL_RE.sub("", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text


def _key(line: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", line.lower())).strip()


def find_repeated_lines(pages: list[list[list[str]]], edge: int = 3) -> set[str]:
    """Keys of lines that repeat at the top/bottom of many pages (running headers/footers)."""
    n = len(pages)
    if n < 2:
        return set()
    need = 2 if n == 2 else max(2, math.ceil(0.5 * n))
    counts: dict[str, int] = {}
    for blocks in pages:
        lines = [ln for b in blocks for ln in b]
        cands = {_key(ln) for ln in lines[:edge] + lines[-edge:] if ln.strip() and len(ln) <= 140}
        for k in cands:
            counts[k] = counts.get(k, 0) + 1
    return {k for k, c in counts.items() if c >= need and k and k != "#"}


def _join_lines(lines: list[str], stats: CleaningStats) -> str:
    out = lines[0]
    for nxt in lines[1:]:
        if out.endswith("-") and len(out) > 1 and out[-2].isalpha() and nxt[:1].islower():
            if stats.hyphenations_fixed == 0:
                stats.sample_before = f"{out[-40:]}\n{nxt[:40]}"
                stats.sample_after = f"{out[-40:-1]}{nxt[:40]}"
            out = out[:-1] + nxt
            stats.hyphenations_fixed += 1
        else:
            out = out + " " + nxt
    return re.sub(r" {2,}", " ", out).strip()


def _looks_like_heading(text: str) -> bool:
    return "\n" not in text and len(text) <= 60 and bool(HEADING_LIKE_RE.match(text)) and not text.endswith((".", "-"))


def clean_document(pages: list[PageContent]) -> CleanedDocument:
    stats = CleaningStats()
    stats.chars_before = sum(len(p.text) for p in pages)

    # 1) normalise + split to blocks -> lines
    page_blocks: list[list[list[str]]] = []
    for p in pages:
        blocks = []
        for raw_block in normalize_text(p.text).split("\n\n"):
            lines = [ln.strip() for ln in raw_block.split("\n") if ln.strip()]
            if lines:
                blocks.append(lines)
        page_blocks.append(blocks)

    # 2) running headers / footers / page numbers
    repeated = find_repeated_lines(page_blocks)
    for blocks in page_blocks:
        total = sum(len(b) for b in blocks)
        idx = 0
        for b in blocks:
            kept = []
            for ln in b:
                is_edge = idx < 3 or idx >= total - 3  # only top/bottom lines of a page are eligible
                idx += 1
                if is_edge and (_key(ln) in repeated or PAGE_NUM_RE.match(ln)):
                    stats.headers_footers_removed += 1
                    if len(stats.removed_examples) < 3:
                        stats.removed_examples.append(ln[:80])
                    continue
                kept.append(ln)
            b[:] = kept
        blocks[:] = [b for b in blocks if b]

    # 3) de-hyphenate + unwrap lines, 4) merge blocks that clearly continue each other
    clean_pages: list[CleanPage] = []
    for p, blocks in zip(pages, page_blocks, strict=True):
        paras: list[str] = []
        for b in blocks:
            text = _join_lines(b, stats)
            if (
                paras
                and not paras[-1].endswith(SENTENCE_END)
                and text[:1].islower()
                and not _looks_like_heading(paras[-1])
            ):
                paras[-1] = _join_lines([paras[-1], text], stats)
            else:
                paras.append(text)
        clean_pages.append(CleanPage(p.number, "\n\n".join(paras)))

    # 4b) a word hyphenated at the bottom of a page continues at the top of the next one
    for prev, nxt in zip(clean_pages, clean_pages[1:], strict=False):
        if prev.text.endswith("-") and len(prev.text) > 1 and prev.text[-2].isalpha() and nxt.text[:1].islower():
            head, _, rest = nxt.text.partition(" ")
            prev.text = prev.text[:-1] + head
            nxt.text = rest.lstrip()
            stats.hyphenations_fixed += 1

    # 5) full text with page spans
    parts: list[str] = []
    spans: list[tuple[int, int, int]] = []
    pos = 0
    for cp in clean_pages:
        if not cp.text:
            continue
        if parts:
            pos += 2
        spans.append((cp.number, pos, pos + len(cp.text)))
        parts.append(cp.text)
        pos += len(cp.text)
    full_text = "\n\n".join(parts)
    stats.chars_after = len(full_text)
    if not stats.sample_before:
        first = next((p for p in pages if p.text), None)
        if first:
            stats.sample_before = normalize_text(first.text)[:240]
            stats.sample_after = clean_pages[first.number - 1].text[:240]
    return CleanedDocument(pages=clean_pages, full_text=full_text, page_spans=spans, stats=stats)
