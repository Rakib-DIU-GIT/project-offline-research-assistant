#!/usr/bin/env python3
"""Verify the app can run fully offline.

1. Forces HF_HUB_OFFLINE / TRANSFORMERS_OFFLINE and BLOCKS every non-loopback network connection in this process.
2. Loads the embedding model from its local path, tokenizes, encodes, round-trips a FAISS index.
3. Checks that the local LLM (Ollama, loopback HTTP) is reachable and the configured model is installed.
4. Reports whether OCR (Tesseract) is available.

Exit code: 0 all good - 1 embedding/index problem - 2 LLM not ready (embedding OK). Use --allow-no-llm to treat 2 as success.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def block_network() -> None:
    """Any attempt to reach a non-loopback host raises; proves nothing silently goes online."""
    real_connect = socket.socket.connect

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else None
        if host is not None:
            try:
                ok = ipaddress.ip_address(socket.gethostbyname(host) if not host.replace(".", "").isdigit() else host).is_loopback
            except Exception:  # noqa: BLE001 - name resolution failure == offline
                ok = False
            if not ok:
                raise OSError(f"network access blocked by check_offline.py: {host}")
        return real_connect(self, address)

    socket.socket.connect = guarded  # type: ignore[method-assign]


def mark(ok: bool) -> str:
    return "[ok]" if ok else "[!!]"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--allow-no-llm", action="store_true")
    args = ap.parse_args()

    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    block_network()

    from app.core.config import get_settings

    s = get_settings()
    print(f"offline_mode={s.offline_mode}  HF_HUB_OFFLINE={os.environ['HF_HUB_OFFLINE']}  TRANSFORMERS_OFFLINE={os.environ['TRANSFORMERS_OFFLINE']}")
    print(f"embedding model: {s.embedding_model}\n  path: {s.embedding_model_path}")

    code = 0
    try:
        import numpy as np

        from app.rag.embedder import Embedder
        from app.rag.vector_store import VectorStore

        emb = Embedder(s)
        n_tok = emb.count_tokens(["Offline check: tokenizer loaded from the local directory."])[0]
        vecs = emb.encode_documents(["offline retrieval of research papers", "a recipe for sourdough bread"])
        q = emb.encode_queries(["research paper retrieval"])[0]
        store = VectorStore()
        store.add([1, 2], vecs)
        top = store.search(q, 1)[0][0]
        ok = top == 1 and abs(float(np.linalg.norm(vecs[0])) - 1.0) < 1e-3
        print(f"{mark(ok)} embedding model loaded locally (dim={emb.dimension}, device={emb.device}, tokens={n_tok}); FAISS round-trip {'ok' if ok else 'FAILED'}")
        code = 0 if ok else 1
    except Exception as exc:  # noqa: BLE001
        print(f"{mark(False)} embedding model: {type(exc).__name__}: {exc}")
        print("    -> run once while online:  python scripts/download_models.py")
        code = 1

    from app.rag.llm import OllamaClient

    h = OllamaClient(s).health()
    if h["reachable"] and h["model_available"]:
        print(f"{mark(True)} Ollama reachable at {h['base_url']} and model '{h['model']}' installed")
    else:
        print(f"{mark(False)} Ollama: {h['error']}")
        print(f"    -> start it:  ollama serve        install the model (online, once):  ollama pull {s.llm_model}")
        if code == 0 and not args.allow_no_llm:
            code = 2

    from app.nlp.ocr import OcrEngine

    ocr = OcrEngine(s.ocr_enabled, s.ocr_languages, s.tesseract_cmd).status()
    print(f"{mark(ocr.available)} OCR (optional): enabled={ocr.enabled} available={ocr.available}"
          + (f" tesseract {ocr.version}" if ocr.version else f" ({ocr.error})"))
    print("RESULT:", {0: "offline-ready", 1: "NOT ready (embedding model)", 2: "embedding OK, LLM not ready"}[code])
    return 0 if code == 0 else code


if __name__ == "__main__":
    raise SystemExit(main())
