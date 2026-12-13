"""Local sentence-transformers wrapper. Loads from a local directory only; vectors are L2-normalised."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from app.core.config import Settings
from app.core.errors import EmbeddingModelUnavailable

log = logging.getLogger(__name__)


class Embedder:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.model_name = settings.embedding_model
        self.path: Path = Path(settings.embedding_model_path)  # type: ignore[arg-type]
        self.query_prefix = settings.embedding_query_prefix
        self._model = None
        self._tokenizer = None
        self._lock = threading.RLock()
        self.device: str | None = None
        self.dimension: int | None = None
        self.last_error: str | None = None

    # ---- availability ----
    def files_present(self) -> bool:
        return self.path.is_dir() and (self.path / "modules.json").exists()

    def _unavailable(self, detail: str | None = None) -> EmbeddingModelUnavailable:
        msg = (
            f"Embedding model '{self.model_name}' is not available at {self.path.name}/. "
            "Download it once while online with: python scripts/download_models.py"
        )
        if detail:
            msg += f" ({detail})"
        return EmbeddingModelUnavailable(msg)

    def _pick_device(self) -> str:
        pref = self.settings.embedding_device.lower()
        if pref != "auto":
            return pref
        import torch

        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
        return "cpu"

    # ---- tokenizer (cheap, no model weights) ----
    @property
    def tokenizer(self):
        with self._lock:
            if self._tokenizer is None:
                if not self.files_present():
                    raise self._unavailable()
                from transformers import AutoTokenizer

                try:
                    tok = AutoTokenizer.from_pretrained(str(self.path), local_files_only=True)
                except Exception as exc:  # noqa: BLE001
                    self.last_error = str(exc)[:200]
                    raise self._unavailable(type(exc).__name__) from exc
                tok.model_max_length = 10**9  # we count tokens of long texts; truncation is not wanted here
                self._tokenizer = tok
            return self._tokenizer

    def count_tokens(self, texts: list[str]) -> list[int]:
        if not texts:
            return []
        tok = self.tokenizer
        with self._lock:  # HF fast tokenizers are not safe for concurrent use from several threads
            enc = tok(texts, add_special_tokens=False, return_attention_mask=False, return_token_type_ids=False)
        return [len(ids) for ids in enc["input_ids"]]

    def tokenize_sample(self, text: str, limit: int = 48) -> list[str]:
        tok = self.tokenizer
        with self._lock:
            ids = tok(text[:2000], add_special_tokens=False)["input_ids"][:limit]
            return list(tok.convert_ids_to_tokens(ids))

    # ---- model ----
    def load(self):
        with self._lock:
            if self._model is not None:
                return self._model
            if not self.files_present():
                self.last_error = "model directory missing"
                raise self._unavailable()
            from sentence_transformers import SentenceTransformer

            device = self._pick_device()
            try:
                try:
                    model = SentenceTransformer(str(self.path), device=device, local_files_only=True)
                except Exception:
                    if device == "cpu":
                        raise
                    log.warning("embedding model failed on %s, falling back to cpu", device)
                    device = "cpu"
                    model = SentenceTransformer(str(self.path), device=device, local_files_only=True)
            except Exception as exc:  # noqa: BLE001
                self.last_error = f"{type(exc).__name__}: {str(exc)[:160]}"
                raise self._unavailable(type(exc).__name__) from exc
            self._model, self.device = model, device
            self.dimension = int(model.get_embedding_dimension())
            self.last_error = None
            log.info("embedding model loaded (%s dim=%d device=%s)", self.model_name, self.dimension, device)
            return model

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def _encode(self, texts: list[str], batch_size: int, on_batch: Callable[[int, int], None] | None = None) -> np.ndarray:
        model = self.load()
        if not texts:
            return np.zeros((0, self.dimension or 0), dtype=np.float32)
        out: list[np.ndarray] = []
        total = len(texts)
        for i in range(0, total, batch_size):
            batch = texts[i : i + batch_size]
            with self._lock:
                vecs = model.encode(batch, batch_size=batch_size, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
            out.append(np.asarray(vecs, dtype=np.float32))
            if on_batch:
                on_batch(min(i + batch_size, total), total)
        return np.vstack(out)

    def encode_documents(self, texts: list[str], on_batch: Callable[[int, int], None] | None = None) -> np.ndarray:
        return self._encode(texts, self.settings.embedding_batch_size, on_batch)

    def encode_queries(self, queries: list[str]) -> np.ndarray:
        return self._encode([self.query_prefix + q for q in queries], self.settings.embedding_batch_size)

    def timed_encode_documents(self, texts: list[str], on_batch=None) -> tuple[np.ndarray, float]:
        t = time.perf_counter()
        v = self.encode_documents(texts, on_batch)
        return v, time.perf_counter() - t

    def status(self) -> dict:
        available = self.files_present()
        err = self.last_error
        if not available and err is None:
            err = "model directory not found; run python scripts/download_models.py"
        return {
            "model": self.model_name,
            "path": self.path.name if available else None,  # never leak absolute filesystem paths
            "available": available,
            "loaded": self.loaded,
            "dimension": self.dimension,
            "device": self.device,
            "error": err,
        }
