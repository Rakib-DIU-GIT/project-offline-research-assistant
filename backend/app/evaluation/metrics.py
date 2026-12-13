"""Pure metric functions. Relevance rules are those of docs/API.md (EvaluationDataset)."""

from __future__ import annotations

from typing import Any


def resolve_documents(ref: str, docs: list[dict[str, Any]]) -> list[str]:
    """A gold `document` reference is a filename, a title or a sha256 (full, or a >=12 char prefix)."""
    r = ref.strip().lower()
    out = []
    for d in docs:
        h = d["content_hash"].lower()
        if r in (d["filename"].lower(), d["title"].lower(), h) or (len(r) >= 12 and h.startswith(r)):
            out.append(d["id"])
    return out


def chunk_matches_entry(chunk: dict[str, Any], entry_doc_ids: set[str], pages: list[int] | None, contains: list[str] | None) -> bool:
    """relevant iff the chunk belongs to a listed document AND (pages absent OR page range overlaps)
    AND (contains absent OR the chunk text contains any phrase, case-insensitive)."""
    if chunk["document_id"] not in entry_doc_ids:
        return False
    if pages:
        lo, hi = chunk["page_start"], chunk["page_end"]
        if not any(lo <= p <= hi for p in pages):
            return False
    if contains:
        text = chunk["text"].lower()
        if not any(phrase.lower() in text for phrase in contains if phrase):
            return False
    return True


def precision_at_k(relevance: list[bool], k: int) -> float:
    """relevant retrieved in the top k / k (k is the denominator even when fewer than k results exist)."""
    return sum(relevance[:k]) / k


def recall_at_k(entry_relevance: list[list[bool]], k: int) -> float:
    """Fraction of gold entries (each `relevant` item of the question) with at least one relevant chunk in the top k."""
    if not entry_relevance:
        raise ValueError("no gold entries")
    return sum(any(r[:k]) for r in entry_relevance) / len(entry_relevance)


def reciprocal_rank(relevance: list[bool]) -> float:
    for i, rel in enumerate(relevance, start=1):
        if rel:
            return 1.0 / i
    return 0.0


def mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def topic_coverage(topics: list[str], text: str) -> float:
    low = text.lower()
    return sum(1 for t in topics if t.lower() in low) / len(topics)
