"""Rule-based sentence splitter with abbreviation protection; returns offsets."""

from __future__ import annotations

import re

_BOUNDARY = re.compile(r"[.!?][\"”')\]]*\s+")
_ABBREV = {
    "al", "e.g", "i.e", "fig", "figs", "eq", "eqs", "vs", "cf", "dr", "mr", "mrs", "ms", "prof", "no", "sec", "ref",
    "refs", "approx", "etc", "resp", "ch", "vol", "pp", "ed", "eds", "viz", "ca", "st", "tab", "ex",
}


def split_sentences(text: str) -> list[tuple[str, int, int]]:
    """Return [(sentence, start, end)] with offsets relative to `text`."""
    out: list[tuple[str, int, int]] = []
    start = 0
    for m in _BOUNDARY.finditer(text):
        nxt = text[m.end() : m.end() + 1]
        if not nxt:
            continue
        words = text[start : m.start()].split()
        w = (words[-1] if words else "").strip("()[]\"'“”").lower().rstrip(".")
        if w in _ABBREV or (len(w) == 1 and w.isalpha()):
            continue
        if text[m.start()] == "." and nxt.islower():
            continue
        seg = text[start : m.end()].rstrip()
        if seg:
            out.append((seg, start, start + len(seg)))
        start = m.end()
    tail = text[start:].rstrip()
    if tail:
        out.append((tail, start, start + len(tail)))
    return out
