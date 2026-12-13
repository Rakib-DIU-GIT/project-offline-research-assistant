#!/usr/bin/env bash
# One-time setup (needs internet): Python env + backend deps, frontend deps, local models. Idempotent.
#   scripts/setup.sh [--skip-frontend] [--skip-models] [--with-llm]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PATH="$HOME/.local/bin:$PATH"
SKIP_FRONTEND=0; SKIP_MODELS=0; WITH_LLM=0
for a in "$@"; do
  case "$a" in
    --skip-frontend) SKIP_FRONTEND=1 ;;
    --skip-models) SKIP_MODELS=1 ;;
    --with-llm) WITH_LLM=1 ;;
    -h|--help) sed -n '2,3p' "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

echo "==> backend: Python 3.12 environment (backend/.venv)"
VENV="$ROOT/backend/.venv"
if command -v uv >/dev/null 2>&1; then
  [ -x "$VENV/bin/python" ] || uv venv --python 3.12 "$VENV"
  uv pip install --python "$VENV/bin/python" -r backend/requirements-dev.txt
else
  PY="$(command -v python3.12 || true)"
  [ -n "$PY" ] || { echo "Need Python 3.12 (or install uv: https://docs.astral.sh/uv/)." >&2; exit 1; }
  [ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV"
  "$VENV/bin/python" -m pip install --upgrade pip
  "$VENV/bin/python" -m pip install -r backend/requirements-dev.txt
fi

if [ ! -f .env ]; then cp .env.example .env && echo "==> created .env from .env.example"; fi
mkdir -p storage models

if [ "$SKIP_FRONTEND" = 0 ] && [ -f frontend/package.json ]; then
  echo "==> frontend: npm install"
  if command -v npm >/dev/null 2>&1; then (cd frontend && npm install); else echo "   npm not found - install Node.js 20+ and re-run"; fi
fi

if [ "$SKIP_MODELS" = 0 ]; then
  echo "==> models: embedding model (cached in models/embedding)"
  EXTRA=(); [ "$WITH_LLM" = 1 ] && EXTRA+=(--llm)
  "$VENV/bin/python" scripts/download_models.py ${EXTRA[@]+"${EXTRA[@]}"}
fi

cat <<MSG

==> Setup finished. Remaining manual steps (one-time, need internet):

 1) Local LLM (Ollama)  - https://ollama.com/download
      ollama serve                      # keep running (the app talks to http://localhost:11434)
      ollama pull llama3.2:3b           # or: scripts/setup.sh --with-llm
    Not installed system-wide? A standalone binary works too: see docs/OFFLINE_SETUP.md ("Ollama without installing").

 2) Optional OCR for scanned PDFs
      macOS:  brew install tesseract          Linux: sudo apt install tesseract-ocr
      then set OCR_ENABLED=true in .env

 3) Verify, then run offline:
      backend/.venv/bin/python scripts/check_offline.py
      scripts/dev.sh
MSG
