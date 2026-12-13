"""Metadata extraction: title, authors, year, keywords (explicit or TF-IDF), abstract. Best-effort, never invented."""

from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, datetime

from app.nlp.extraction import ExtractionResult
from app.nlp.sections import Paragraph, is_keywords_paragraph

_BAD_TITLE = re.compile(r"(untitled|microsoft word|powerpoint|\.(?:docx?|pdf|tex|dvi|indd)\b|^\s*\w+\.\w{2,4}\s*$)", re.IGNORECASE)
_AFFIL = re.compile(
    r"(universit|institut|department|dept\.|school of|laborator|college|faculty|corporation|research|@|\.edu|\.com|\.org|"
    r"inc\.|ltd|gmbh|centre|center|academy|hospital)", re.IGNORECASE)
_NAME_WORD = re.compile(r"^[A-Z][A-Za-z'’\-\.]*$")
_YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
_YEAR_CONTEXT = re.compile(r"(©|copyright|published|accepted|received|proceedings|conference|journal|vol\.|arxiv|preprint)", re.IGNORECASE)


def sane_pdf_title(raw: str | None) -> str | None:
    if not raw:
        return None
    t = re.sub(r"\s+", " ", raw).strip()
    if len(t) < 8 or len(t) > 250 or " " not in t or _BAD_TITLE.search(t):
        return None
    return t


def _page1_blocks(ex: ExtractionResult):
    return ex.pages[0].blocks if ex.pages else []


def title_from_layout(ex: ExtractionResult) -> tuple[str | None, int]:
    """Largest-font text on page 1. Returns (title, index of last title block in reading order)."""
    blocks = _page1_blocks(ex)
    if not blocks or not ex.pages[0].height:
        return None, -1
    top = [(i, b) for i, b in enumerate(blocks) if b.bbox[1] < ex.pages[0].height * 0.6]
    sizes = [line.size for b in blocks for line in b.lines for _ in range(max(1, len(line.text) // 20))]
    if not top or not sizes:
        return None, -1
    body = sorted(sizes)[len(sizes) // 2]
    cands = [(i, b) for i, b in top if len(b.text.strip()) >= 4 and not re.match(r"(?i)^\s*abstract", b.text)]
    if not cands:
        return None, -1
    max_size = max(b.size for _, b in cands)
    if max_size < body * 1.15:
        return None, -1
    chosen = [(i, b) for i, b in cands if b.size >= max_size * 0.92]
    # keep the first contiguous group of blocks with the title font size
    group = [chosen[0]]
    for i, b in chosen[1:]:
        if i - group[-1][0] <= 2 and b.bbox[1] - group[-1][1].bbox[3] < max_size * 2.5:
            group.append((i, b))
        else:
            break
    title = ""
    for _, b in group:
        for line in b.lines:
            t = line.text.strip()
            title = title[:-1] + t if title.endswith("-") and t[:1].islower() else f"{title} {t}"
    return re.sub(r"\s+", " ", title).strip(" -–—:"), group[-1][0]


def _parse_names(line: str) -> list[str] | None:
    line = re.sub(r"[\*†‡§¶\d]+", "", line)
    line = re.sub(r"\band\b|&|·|•", ",", line)
    names = [re.sub(r"\s+", " ", n).strip(" ,;") for n in re.split(r"[,;]", line)]
    names = [n for n in names if n]
    if not names:
        return None
    for n in names:
        words = n.split()
        if not (2 <= len(words) <= 5) or not all(_NAME_WORD.match(w) for w in words):
            return None
    return names


def authors_from_layout(ex: ExtractionResult, title_end_idx: int) -> list[str]:
    blocks = _page1_blocks(ex)
    if title_end_idx < 0:
        return []
    authors: list[str] = []
    for b in blocks[title_end_idx + 1 : title_end_idx + 8]:
        if re.match(r"(?i)^\s*(abstract|keywords|index terms|1\.?\s+introduction)", b.text):
            break
        for line in b.lines:
            if _AFFIL.search(line.text):
                continue
            names = _parse_names(line.text)
            if names:
                authors.extend(n for n in names if n not in authors)
        if len(authors) >= 12:
            break
    return authors[:12]


def extract_year(ex: ExtractionResult) -> int | None:
    this_year = datetime.now(UTC).year
    head = ex.pages[0].text[:3500] if ex.pages else ""
    cands: Counter[int] = Counter()
    for line in head.split("\n"):
        ctx = bool(_YEAR_CONTEXT.search(line))
        for m in _YEAR_RE.finditer(line):
            y = int(m.group(1))
            if y <= this_year + 1:
                cands[y] += 3 if ctx else 1
    if cands:
        best = max(cands.items(), key=lambda kv: (kv[1], kv[0]))
        return best[0]
    m = re.match(r"D:(\d{4})", ex.pdf_meta.get("creationDate", "") or "")
    if m and 1950 <= int(m.group(1)) <= this_year:
        return int(m.group(1))
    return None


_KW_RE = re.compile(r"(?is)(?:^|\n)\s*(?:key\s*words?|index terms)\s*[—–\-:.]+\s*(.+?)(?:\n\s*\n|$)")


def explicit_keywords(text: str) -> list[str]:
    m = _KW_RE.search(text)
    if not m:
        return []
    raw = re.sub(r"\s+", " ", m.group(1)).strip().rstrip(".")
    parts = re.split(r"\s*[;,·•]\s*", raw)
    kws = [p.strip() for p in parts if 2 <= len(p.strip()) <= 60]
    return kws[:12]


def tfidf_keywords(paragraphs: list[str], top_n: int = 8) -> list[str]:
    """Top TF-IDF terms of the paper body (paragraphs as pseudo-documents). Extracted terms, not generated."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    docs = [p for p in paragraphs if len(p) > 60]
    if len(docs) < 3:
        return []
    try:
        vec = TfidfVectorizer(
            stop_words="english", ngram_range=(1, 2), sublinear_tf=True, max_df=0.8,
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]{2,}\b", lowercase=True,
        )
        x = vec.fit_transform(docs)
    except ValueError:
        return []
    scores = x.sum(axis=0).A1
    terms = vec.get_feature_names_out()
    order = scores.argsort()[::-1]
    picked: list[str] = []
    for i in order:
        term = str(terms[i])
        if any(term in p or p in term for p in picked):
            continue
        picked.append(term)
        if len(picked) >= top_n:
            break
    return picked


def extract_abstract(paragraphs: list[Paragraph]) -> str | None:
    body = [p for p in paragraphs if p.section == "Abstract" and not p.is_heading and not is_keywords_paragraph(p.text)]
    text = " ".join(p.text for p in body).strip()
    text = re.sub(r"\s+", " ", text)
    if len(text) < 40:
        return None
    return text[:3000]


def keywords_from_paragraphs(paragraphs: list[Paragraph]) -> list[str]:
    for p in paragraphs:
        if is_keywords_paragraph(p.text):
            kws = explicit_keywords("\n" + p.text)
            if kws:
                return kws
    return []
