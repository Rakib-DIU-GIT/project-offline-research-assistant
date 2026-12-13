"""FAISS cosine index: IndexIDMap2(IndexFlatIP) over L2-normalised vectors, id == chunk_id. Persisted to disk."""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

import faiss
import numpy as np

log = logging.getLogger(__name__)


class VectorStore:
    def __init__(self, dim: int | None = None, path: Path | None = None):
        """`dim` may be unknown at startup (model not loaded yet); it is fixed by the first add/restore."""
        self.dim = dim
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self._index = self._new_index() if dim else None

    def _new_index(self):
        return faiss.IndexIDMap2(faiss.IndexFlatIP(self.dim))

    def _ensure(self, dim: int) -> None:
        if self._index is None:
            self.dim = dim
            self._index = self._new_index()

    @property
    def size(self) -> int:
        with self._lock:
            return int(self._index.ntotal) if self._index is not None else 0

    def add(self, ids: list[int] | np.ndarray, vectors: np.ndarray) -> None:
        vecs = np.ascontiguousarray(vectors, dtype=np.float32)
        if len(ids) == 0:
            return
        with self._lock:
            self._ensure(vecs.shape[1])
            if vecs.shape[1] != self.dim:
                raise ValueError(f"vector dimension {vecs.shape[1]} != index dimension {self.dim}")
            self._index.add_with_ids(vecs, np.asarray(ids, dtype=np.int64))

    def remove(self, ids: list[int] | np.ndarray) -> int:
        if len(ids) == 0:
            return 0
        with self._lock:
            if self._index is None:
                return 0
            return int(self._index.remove_ids(np.asarray(ids, dtype=np.int64)))

    def swap(self, old_ids: list[int], new_ids: list[int], vectors: np.ndarray) -> None:
        """Replace one document's vectors under a single lock (readers never see old+new mixed)."""
        with self._lock:
            self.remove(old_ids)
            self.add(new_ids, vectors)

    def search(self, query: np.ndarray, k: int, allowed_ids: list[int] | set[int] | None = None) -> list[tuple[int, float]]:
        """Top-k (chunk_id, cosine). `allowed_ids` restricts the search through a FAISS IDSelector."""
        q = np.ascontiguousarray(query, dtype=np.float32).reshape(1, -1)
        with self._lock:
            if self._index is None or self._index.ntotal == 0 or k <= 0:
                return []
            if allowed_ids is not None:
                if len(allowed_ids) == 0:
                    return []
                params = faiss.SearchParameters()
                params.sel = faiss.IDSelectorBatch(np.asarray(list(allowed_ids), dtype=np.int64))
                scores, ids = self._index.search(q, k, params=params)
            else:
                scores, ids = self._index.search(q, k)
        return [(int(i), float(s)) for i, s in zip(ids[0], scores[0], strict=True) if i != -1]

    def reconstruct(self, chunk_id: int) -> np.ndarray:
        with self._lock:
            return self._index.reconstruct(int(chunk_id))

    def contains(self, chunk_id: int) -> bool:
        with self._lock:
            if self._index is None:
                return False
            try:
                self._index.reconstruct(int(chunk_id))
                return True
            except RuntimeError:
                return False

    def ids(self) -> np.ndarray:
        with self._lock:
            if self._index is None:
                return np.zeros(0, dtype=np.int64)
            return np.asarray(faiss.vector_to_array(self._index.id_map), dtype=np.int64)

    # ---- persistence ----
    def save(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with self._lock:
            if self._index is None:
                return
            faiss.write_index(self._index, str(tmp))
        os.replace(tmp, self.path)

    def load_file(self) -> bool:
        if not self.path or not self.path.exists():
            return False
        try:
            idx = faiss.read_index(str(self.path))
        except Exception as exc:  # noqa: BLE001
            log.warning("could not read FAISS index file (%s); it will be rebuilt", type(exc).__name__)
            return False
        if self.dim and idx.d != self.dim:
            return False
        with self._lock:
            self.dim, self._index = idx.d, idx
        return True

    def rebuild(self, ids: np.ndarray, vectors: np.ndarray) -> None:
        with self._lock:
            self._index = None
            if len(ids):
                self.dim = None
                self.add(ids, vectors)

    def restore(self, db_ids: np.ndarray, db_vectors: np.ndarray) -> str:
        """Load the persisted file and verify it matches the SQLite vectors; otherwise rebuild from SQLite."""
        loaded = self.load_file()
        if loaded and set(self.ids().tolist()) == set(db_ids.tolist()):
            return "loaded"
        self.rebuild(db_ids, db_vectors)
        self.save()
        return "rebuilt" if loaded or len(db_ids) else "empty"
