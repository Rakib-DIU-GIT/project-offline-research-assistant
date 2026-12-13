#!/usr/bin/env python3
"""Download the local models ONCE while online. Afterwards the app runs fully offline.

* Embedding model (sentence-transformers) -> MODELS_DIR/embedding/<name with / replaced by __>
* Optional (--llm): `ollama pull <LLM_MODEL>` (requires the `ollama` CLI and a running `ollama serve`)

Idempotent: an already complete model directory is left untouched (use --force to re-download).
Settings come from the same env vars / .env as the backend (EMBEDDING_MODEL, MODELS_DIR, ...).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="Embedding model id (default: EMBEDDING_MODEL)")
    parser.add_argument("--force", action="store_true", help="Re-download even if present")
    parser.add_argument("--llm", action="store_true", help="Also run `ollama pull <LLM_MODEL>`")
    parser.add_argument("--llm-model", help="Ollama model tag (default: LLM_MODEL)")
    args = parser.parse_args()

    from app.core.config import get_settings

    settings = get_settings()
    model_id = args.model or settings.embedding_model
    target = settings.embedding_model_path if not args.model else (
        settings.models_dir / "embedding" / model_id.replace("/", "__")
    )

    complete = target.is_dir() and (target / "modules.json").exists() and any(target.glob("*.safetensors")) or (
        target.is_dir() and (target / "modules.json").exists() and any(target.glob("pytorch_model.bin"))
    )
    if complete and not args.force:
        print(f"[ok] embedding model already present: {target}")
    else:
        # downloading needs network: make sure offline flags are NOT set for this process
        import os

        for var in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
            os.environ.pop(var, None)
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        from sentence_transformers import SentenceTransformer

        print(f"[..] downloading {model_id} (needs internet)")
        model = SentenceTransformer(model_id, device="cpu")
        if args.force and target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".partial")
        if tmp.exists():
            shutil.rmtree(tmp)
        model.save(str(tmp))
        if target.exists():
            shutil.rmtree(target)
        tmp.rename(target)
        print(f"[ok] saved to {target}")

    if args.llm:
        tag = args.llm_model or settings.llm_model
        ollama = shutil.which("ollama") or str(ROOT / "tools" / "ollama" / "ollama")
        if not Path(ollama).exists() and not shutil.which("ollama"):
            print("[!!] `ollama` CLI not found. Install from https://ollama.com/download then run: ollama pull " + tag)
            return 1
        print(f"[..] ollama pull {tag}")
        return subprocess.call([ollama, "pull", tag])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
