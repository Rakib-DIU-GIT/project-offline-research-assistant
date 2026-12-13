"""Verification of model-supplied evidence quotes against the cited chunk text (normalised substring + fuzzy match)."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_for_match(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).lower()
    t = re.sub(r"-\s*\n\s*", "", t)  # hyphenation across line breaks
    t = t.replace("’", "'").replace("‘", "'")
    return _NON_ALNUM.sub(" ", t).strip()


def verify_quote(quote: str, chunk_text: str, min_words: int = 4, fuzzy_threshold: float = 0.85) -> bool:
    """True iff the quote appears in the chunk (case/punctuation/whitespace-insensitive), or nearly so.

    Fuzzy rule: >= `fuzzy_threshold` of the quote's words matched in order, with one contiguous run covering at least
    half of the quote (prevents scattered stop-word matches from passing).
    """
    q = normalize_for_match(quote)
    words = q.split()
    if len(words) < min_words:
        return False
    c = normalize_for_match(chunk_text)
    if q in c:
        return True
    cw = c.split()
    sm = SequenceMatcher(None, words, cw, autojunk=False)
    blocks = sm.get_matching_blocks()
    matched = sum(b.size for b in blocks)
    longest = max((b.size for b in blocks), default=0)
    return matched / len(words) >= fuzzy_threshold and longest >= max(min_words, len(words) // 2)
