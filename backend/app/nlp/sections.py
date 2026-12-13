"""Section detection by heading heuristics (no layout needed) and paragraph segmentation."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.nlp.cleaning import CleanedDocument

# (canonical name, regex on the lower-cased heading title). Order = priority when several match at the same position.
SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Abstract", re.compile(r"\babstract\b")),
    ("References", re.compile(r"\b(references|bibliography|works cited|literature cited)\b")),
    ("Appendix", re.compile(r"\b(appendix|appendices|supplementary material)\b")),
    ("Acknowledgements", re.compile(r"\backnowledg(?:e)?ments?\b")),
    ("Introduction", re.compile(r"\bintroduction\b")),
    ("Related Work", re.compile(r"\b(related work|related works|literature review|prior work|previous work)\b")),
    ("Background", re.compile(r"\b(background|preliminaries)\b")),
    ("Limitations", re.compile(r"\b(limitations?|threats to validity)\b")),
    ("Future Work", re.compile(r"\bfuture (work|directions|research)\b")),
    ("Conclusion", re.compile(r"\b(conclusions?|concluding remarks)\b")),
    ("Discussion", re.compile(r"\bdiscussion\b")),
    ("Results", re.compile(r"\b(results?|findings)\b")),
    ("Experiments", re.compile(r"\b(experiments?|experimental|evaluation|empirical study)\b")),
    ("Methods", re.compile(r"\b(methods?|methodology|materials and methods|proposed (?:method|approach|model)|approach|framework)\b")),
]
_HEADING_RE = re.compile(r"^(?:(?:\d+|[IVXivx]+)(?:\.\d+)*\.?\)?\s+|[A-Z]\.\s+)?(?P<title>[A-Za-z][A-Za-z0-9 ,:&/\-–']{2,70})\.?$")
_INLINE_ABSTRACT_RE = re.compile(r"^(abstract)\s*[—–\-:.]+\s*(?P<rest>\S.*)$", re.IGNORECASE | re.DOTALL)
_INLINE_KEYWORDS_RE = re.compile(r"^(?:keywords?|index terms)\s*[—–\-:.]+\s*\S", re.IGNORECASE)
_MAX_HEADING_WORDS = 8


def canonical_heading(paragraph: str) -> str | None:
    """Return the canonical section name if the paragraph is a section heading, else None."""
    text = paragraph.strip()
    if "\n" in text or not text or len(text) > 80:
        return None
    m = _HEADING_RE.match(text)
    if not m:
        return None
    title = m.group("title").strip()
    if len(title.split()) > _MAX_HEADING_WORDS:
        return None
    # a heading is capitalised / upper-case words, never a sentence fragment starting lower-case
    if title[0].islower():
        return None
    low = title.lower()
    best: tuple[int, str] | None = None
    for name, pat in SECTION_PATTERNS:
        hit = pat.search(low)
        if hit and (best is None or hit.start() < best[0]):
            best = (hit.start(), name)
    return best[1] if best else None


@dataclass
class Paragraph:
    text: str
    start: int
    end: int
    page: int
    section: str
    is_heading: bool = False


@dataclass
class SectionSpan:
    name: str
    start: int
    end: int
    page_start: int
    page_end: int


def _split_paragraphs(full_text: str) -> list[tuple[str, int, int]]:
    out, pos = [], 0
    for raw in full_text.split("\n\n"):
        if raw.strip():
            lead = len(raw) - len(raw.lstrip())
            out.append((raw.strip(), pos + lead, pos + lead + len(raw.strip())))
        pos += len(raw) + 2
    return out


def segment(cleaned: CleanedDocument) -> tuple[list[Paragraph], list[SectionSpan]]:
    """Split the cleaned text into paragraphs tagged with page + section, and derive section spans."""
    paragraphs: list[Paragraph] = []
    current = "Unknown"
    for text, start, end in _split_paragraphs(cleaned.full_text):
        page = cleaned.page_at(start)
        name = canonical_heading(text)
        inline = _INLINE_ABSTRACT_RE.match(text)
        if name is not None:
            current = name
            paragraphs.append(Paragraph(text, start, end, page, current, is_heading=True))
        elif inline:
            current = "Abstract"
            head_end = start + inline.start("rest")
            paragraphs.append(Paragraph(text[: inline.start("rest")].strip(), start, head_end, page, current, True))
            paragraphs.append(Paragraph(inline.group("rest").strip(), head_end, end, page, current))
        else:
            paragraphs.append(Paragraph(text, start, end, page, current))

    spans: list[SectionSpan] = []
    for p in paragraphs:
        if spans and spans[-1].name == p.section:
            s = spans[-1]
            s.end, s.page_end = p.end, max(s.page_end, p.page)
        else:
            spans.append(SectionSpan(p.section, p.start, p.end, p.page, p.page))
    return paragraphs, spans


def section_text(paragraphs: list[Paragraph], name: str, include_headings: bool = False) -> str:
    return "\n\n".join(p.text for p in paragraphs if p.section == name and (include_headings or not p.is_heading))


def is_keywords_paragraph(text: str) -> bool:
    return bool(_INLINE_KEYWORDS_RE.match(text.strip()))
