"""Token-aware chunking: paragraph first, then sentences, greedy merge up to size, sentence-aligned overlap.

Every chunk keeps page_start/page_end, its section and character offsets into the cleaned text.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from app.nlp.sections import Paragraph
from app.nlp.sentences import split_sentences

CountFn = Callable[[list[str]], list[int]]
EXCLUDED_SECTIONS = {"References"}


@dataclass
class Unit:
    start: int
    end: int
    page: int
    section: str
    tokens: int


@dataclass
class ChunkDraft:
    index: int
    text: str
    page_start: int
    page_end: int
    section: str
    token_count: int
    char_start: int
    char_end: int


def _split_long(text: str, base: int, page: int, section: str, size: int, count: CountFn) -> list[Unit]:
    """A sentence longer than `size` tokens is cut on word boundaries."""
    words = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    units: list[Unit] = []
    i = 0
    while i < len(words):
        lo, j = i, i
        # grow by words using a conservative estimate, then fix with a real count
        est = max(1, int(size * 0.7))
        j = min(len(words), lo + est)
        while j < len(words):
            piece = text[words[lo][0] : words[j][1]]
            if count([piece])[0] > size:
                break
            j += 1
        while j > lo + 1 and count([text[words[lo][0] : words[j - 1][1]]])[0] > size:
            j -= 1
        j = max(j, lo + 1)
        piece = text[words[lo][0] : words[j - 1][1]]
        units.append(Unit(base + words[lo][0], base + words[j - 1][1], page, section, count([piece])[0]))
        i = j
    return units


def _units_for(paragraphs: list[Paragraph], size: int, count: CountFn) -> list[Unit]:
    ptokens = count([p.text for p in paragraphs]) if paragraphs else []
    units: list[Unit] = []
    for p, n in zip(paragraphs, ptokens, strict=True):
        if n <= size:
            units.append(Unit(p.start, p.end, p.page, p.section, n))
            continue
        sents = split_sentences(p.text)
        stoks = count([s[0] for s in sents])
        for (stext, s0, s1), sn in zip(sents, stoks, strict=True):
            if sn <= size:
                units.append(Unit(p.start + s0, p.start + s1, p.page, p.section, sn))
            else:
                units.extend(_split_long(stext, p.start + s0, p.page, p.section, size, count))
    return units


def _word_tail(full_text: str, unit: Unit, overlap: int, count: CountFn) -> Unit | None:
    """Fallback overlap when the last unit alone exceeds `overlap`: trailing words of that unit."""
    text = full_text[unit.start : unit.end]
    words = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    best = None
    for k in range(1, min(len(words), 80) + 1):
        piece = text[words[-k][0] :]
        n = count([piece])[0]
        if n > overlap:
            break
        best = Unit(unit.start + words[-k][0], unit.end, unit.page, unit.section, n)
    return best


def chunk_paragraphs(
    paragraphs: list[Paragraph], full_text: str, count: CountFn, size: int = 256, overlap: int = 48
) -> list[ChunkDraft]:
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    body = [p for p in paragraphs if p.section not in EXCLUDED_SECTIONS]
    # group consecutive paragraphs of the same section (chunks never cross a section boundary)
    groups: list[list[Paragraph]] = []
    for p in body:
        if groups and groups[-1][0].section == p.section:
            groups[-1].append(p)
        else:
            groups.append([p])

    drafts: list[ChunkDraft] = []

    def emit(units: list[Unit]) -> None:
        a, b = units[0].start, units[-1].end
        drafts.append(
            ChunkDraft(
                index=len(drafts), text=full_text[a:b], page_start=min(u.page for u in units),
                page_end=max(u.page for u in units), section=units[0].section,
                token_count=0, char_start=a, char_end=b,
            )
        )

    for group in groups:
        units = _units_for(group, size, count)
        cur: list[Unit] = []
        cur_tokens = 0
        new_units = 0
        for u in units:
            if cur and cur_tokens + u.tokens > size:
                if new_units:
                    emit(cur)
                tail: list[Unit] = []
                t = 0
                for x in reversed(cur):
                    if t + x.tokens > overlap:
                        break
                    tail.insert(0, x)
                    t += x.tokens
                if not tail and overlap and new_units:
                    wt = _word_tail(full_text, cur[-1], overlap, count)
                    if wt:
                        tail, t = [wt], wt.tokens
                while tail and t + u.tokens > size:
                    t -= tail.pop(0).tokens
                cur, cur_tokens, new_units = tail, t, 0
            cur.append(u)
            cur_tokens += u.tokens
            new_units += 1
        if cur and new_units:
            emit(cur)

    counts = count([d.text for d in drafts]) if drafts else []
    for d, n in zip(drafts, counts, strict=True):
        d.token_count = n
    return drafts
