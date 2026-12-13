"""Deterministic citation validation. Only markers backed by a registered source survive; the CitationMap is built
from real chunk metadata, so an API response can never contain a citation that was not retrieved."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MARKER_RE = re.compile(r"\[\s*(S\d+(?:\s*[,;]\s*S\d+)*)\s*\]")
# bracketed numeric / "Source N" forms are NOT valid in this system and are never kept
FOREIGN_RE = re.compile(r"\[\s*(?:sources?\s*)?\d+(?:\s*[,\-–;]\s*\d+)*\s*\]", re.IGNORECASE)
_REF_RE = re.compile(r"S\d+")


@dataclass
class CitationCheck:
    text: str
    found: int = 0
    valid: int = 0
    removed: int = 0
    used: list[str] = field(default_factory=list)


_TRAILING = re.compile(r"([.!?])[ \t]*((?:\[S\d+\])+)(?=\s|$)")


def attach_trailing_markers(text: str) -> str:
    """"claim. [S1] Next" -> "claim [S1]. Next": a marker belongs to the sentence it follows, not to the next one."""
    return _TRAILING.sub(lambda m: f" {m.group(2)}{m.group(1)}", text)


def normalize_markers(text: str) -> str:
    """[S1, S2] -> [S1][S2]"""
    return MARKER_RE.sub(lambda m: "".join(f"[{r}]" for r in _REF_RE.findall(m.group(1))), text)


def extract_refs(text: str) -> list[str]:
    out: list[str] = []
    for m in MARKER_RE.finditer(text):
        out.extend(_REF_RE.findall(m.group(1)))
    return out


def validate_citations(text: str, allowed: set[str]) -> CitationCheck:
    res = CitationCheck(text="")
    used: list[str] = []

    def repl(m: re.Match[str]) -> str:
        refs = _REF_RE.findall(m.group(1))
        keep: list[str] = []
        for r in refs:
            res.found += 1
            if r in allowed:
                res.valid += 1
                keep.append(r)
                if r not in used:
                    used.append(r)
            else:
                res.removed += 1
        return "".join(f"[{r}]" for r in keep)

    out = MARKER_RE.sub(repl, text)

    def foreign(m: re.Match[str]) -> str:
        res.found += 1
        res.removed += 1
        return ""

    out = FOREIGN_RE.sub(foreign, out)
    out = re.sub(r"(\[S\d+\])(?=\1)", "", out)  # [S1][S1] -> [S1]
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"[ \t]+([.,;:!?])", r"\1", out)
    res.text = attach_trailing_markers(out).strip()
    res.used = used
    return res
