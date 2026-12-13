"""Source registry (job-wide [S#] labels) and token-budgeted context builder with untrusted-content delimiters."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Source:
    ref: str  # "S1"
    chunk_id: int
    document_id: str
    document_title: str
    authors: list[str]
    year: int | None
    page: int
    page_end: int
    section: str
    text: str
    score: float

    def citation(self) -> dict[str, Any]:
        snippet = re.sub(r"\s+", " ", self.text).strip()
        return {
            "id": self.chunk_id, "document_id": self.document_id, "document_title": self.document_title,
            "authors": self.authors, "year": self.year, "page": self.page, "page_end": self.page_end,
            "section": self.section, "snippet": snippet[:300], "score": round(float(self.score), 4),
        }


class SourceRegistry:
    """Assigns stable labels S1, S2... to chunks for the whole job. Only registered chunks can ever be cited."""

    def __init__(self) -> None:
        self._by_chunk: dict[int, Source] = {}
        self._by_ref: dict[str, Source] = {}
        self._lock = threading.Lock()

    def register(self, chunk: dict[str, Any], doc: dict[str, Any], score: float) -> Source:
        with self._lock:
            src = self._by_chunk.get(chunk["id"])
            if src is not None:
                src.score = max(src.score, score)
                return src
            ref = f"S{len(self._by_chunk) + 1}"
            src = Source(
                ref=ref, chunk_id=chunk["id"], document_id=doc["id"], document_title=doc["title"], authors=list(doc["authors"]),
                year=doc["year"], page=chunk["page_start"], page_end=chunk["page_end"], section=chunk["section"],
                text=chunk["text"], score=float(score),
            )
            self._by_chunk[chunk["id"]] = src
            self._by_ref[ref] = src
            return src

    def get(self, ref: str) -> Source | None:
        return self._by_ref.get(ref)

    def all(self) -> dict[str, Source]:
        return dict(self._by_ref)

    def citation_map(self, refs: set[str] | list[str]) -> dict[str, dict[str, Any]]:
        """CitationMap built only from real chunk metadata, only for refs that exist."""
        out = {}
        for ref in sorted(set(refs), key=lambda r: int(r[1:])):
            src = self._by_ref.get(ref)
            if src:
                out[ref] = src.citation()
        return out


@dataclass
class ContextBundle:
    text: str
    sources: list[Source]
    tokens: int
    budget: int
    truncated: bool
    refs: set[str] = field(default_factory=set)


_MARKER_LIKE = re.compile(r"\[\s*(S\d+(?:\s*[,;]\s*S\d+)*)\s*\]")


def sanitize_excerpt(text: str) -> str:
    """Neutralise anything in document text that could imitate our delimiters or citation markers."""
    text = text.replace("<<<", "‹‹‹").replace(">>>", "›››")
    return _MARKER_LIKE.sub(r"(\1)", text)


def format_source(src: Source) -> str:
    pages = f"p.{src.page}" if src.page == src.page_end else f"pp.{src.page}-{src.page_end}"
    title = src.document_title.replace('"', "'")[:120]
    return (
        f'<<<SOURCE {src.ref} | paper: "{title}" | {pages} | section: {src.section}>>>\n'
        f"{sanitize_excerpt(src.text)}\n<<<END {src.ref}>>>"
    )


def build_context(sources: list[Source], budget_tokens: int, count: Callable[[list[str]], list[int]]) -> ContextBundle:
    """Add sources in order until the token budget is exhausted. `truncated` is True when something was left out."""
    blocks = [format_source(s) for s in sources]
    counts = count(blocks) if blocks else []
    used, kept, parts = 0, [], []
    truncated = False
    for src, block, n in zip(sources, blocks, counts, strict=True):
        if used + n > budget_tokens:
            truncated = True
            if kept:
                break
            continue  # even the first block is too big: skip it rather than blow the budget
        kept.append(src)
        parts.append(block)
        used += n
    return ContextBundle("\n\n".join(parts), kept, used, budget_tokens, truncated, {s.ref for s in kept})
