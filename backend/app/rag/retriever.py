"""Retrieval: query embedding -> FAISS (restricted to selected documents) -> threshold -> dedupe -> MMR -> per-document coverage."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from app.rag.embedder import Embedder
from app.rag.vector_store import VectorStore
from app.repositories.documents import DocumentRepo

NEAR_DUPLICATE_COSINE = 0.95
MMR_LAMBDA = 0.7


@dataclass
class Hit:
    chunk_id: int
    document_id: str
    score: float
    chunk: dict
    selected: bool = False


@dataclass
class RetrievalRequest:
    label: str
    query: str
    document_ids: list[str]
    top_k: int
    min_score: float
    ensure_doc_coverage: bool = False
    mmr: bool = True


@dataclass
class RetrievalResult:
    request: RetrievalRequest
    hits: list[Hit] = field(default_factory=list)  # all candidates, best first

    @property
    def selected(self) -> list[Hit]:
        return [h for h in self.hits if h.selected]


class Retriever:
    def __init__(self, embedder: Embedder, store: VectorStore, docs: DocumentRepo, candidate_factor: int = 4):
        self.embedder, self.store, self.docs = embedder, store, docs
        self.candidate_factor = candidate_factor

    def embed_queries(self, queries: list[str]) -> np.ndarray:
        return self.embedder.encode_queries(queries)

    def search(self, req: RetrievalRequest, qvec: np.ndarray | None = None) -> RetrievalResult:
        """References are never indexed, so they cannot be returned. Only chunks of `req.document_ids` are searched."""
        allowed = self.docs.chunk_ids_for_docs(req.document_ids)
        res = RetrievalResult(req)
        if not allowed:
            return res
        if qvec is None:
            qvec = self.embed_queries([req.query])[0]
        fetch = min(len(allowed), max(req.top_k * self.candidate_factor, 20))
        raw = self.store.search(qvec, fetch, allowed_ids=allowed)
        chunks = self.docs.get_chunks([cid for cid, _ in raw])
        res.hits = [Hit(cid, chunks[cid]["document_id"], score, chunks[cid]) for cid, score in raw if cid in chunks]
        self._select(res)
        return res

    # ---- selection ----
    def _vec(self, chunk_id: int) -> np.ndarray | None:
        try:
            return self.store.reconstruct(chunk_id)
        except RuntimeError:
            return None

    def _select(self, res: RetrievalResult) -> None:
        req = res.request
        above = [h for h in res.hits if h.score >= req.min_score]
        if not above:
            return
        vecs = {h.chunk_id: self._vec(h.chunk_id) for h in above}

        def too_similar(h: Hit, chosen: list[Hit]) -> bool:
            v = vecs.get(h.chunk_id)
            if v is None:
                return False
            return any(vecs.get(c.chunk_id) is not None and float(np.dot(v, vecs[c.chunk_id])) >= NEAR_DUPLICATE_COSINE for c in chosen)

        chosen: list[Hit] = []
        if req.ensure_doc_coverage and len({h.document_id for h in above}) > 1:
            seen: set[str] = set()
            for h in above:  # above is sorted best-first, so this is each document's best hit
                if h.document_id not in seen and len(chosen) < req.top_k:
                    seen.add(h.document_id)
                    chosen.append(h)
        remaining = [h for h in above if h not in chosen]
        while remaining and len(chosen) < req.top_k:
            if req.mmr and chosen:
                def mmr_score(h: Hit) -> float:
                    v = vecs.get(h.chunk_id)
                    redundancy = max(
                        (float(np.dot(v, vecs[c.chunk_id])) for c in chosen if v is not None and vecs.get(c.chunk_id) is not None),
                        default=0.0,
                    )
                    return MMR_LAMBDA * h.score - (1 - MMR_LAMBDA) * redundancy
                best = max(remaining, key=mmr_score)
            else:
                best = remaining[0]
            remaining.remove(best)
            if too_similar(best, chosen):
                continue
            chosen.append(best)
        for h in chosen:
            h.selected = True
