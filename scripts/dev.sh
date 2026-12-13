#!/usr/bin/env bash
# Start backend (uvicorn, http://localhost:8000) and frontend (Next.js, http://localhost:3000). Ctrl-C stops both.
#   scripts/dev.sh [--backend-only]
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
VENV="$ROOT/backend/.venv"
[ -x "$VENV/bin/python" ] || { echo "Run scripts/setup.sh first." >&2; exit 1; }
set -a; [ -f .env ] && . ./.env; set +a
HOST="${API_HOST:-127.0.0.1}"; PORT="${API_PORT:-8000}"
PIDS=()
cleanup() { trap - INT TERM EXIT; for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null; done; wait 2>/dev/null; }
trap cleanup INT TERM EXIT

# Ollama: use the one that is already running; otherwise start a standalone copy from tools/ollama if present.
LLM_URL="${OLLAMA_BASE_URL:-http://localhost:11434}"
if ! curl -fs --max-time 2 "$LLM_URL/api/tags" >/dev/null 2>&1; then
  if [ -x tools/ollama/ollama ]; then
    echo "[dev] starting standalone Ollama (models in models/ollama)"
    OLLAMA_MODELS="$ROOT/models/ollama" tools/ollama/ollama serve >"$ROOT/storage/ollama.log" 2>&1 & PIDS+=($!)
  else
    echo "[dev] Ollama is not running at $LLM_URL - chat/analysis jobs will fail with llm_unavailable until you run: ollama serve"
  fi
fi

echo "[dev] backend  -> http://$HOST:$PORT  (docs: /docs)"
(cd backend && exec .venv/bin/uvicorn app.main:app --host "$HOST" --port "$PORT") & PIDS+=($!)

if [ "${1:-}" != "--backend-only" ] && [ -f frontend/package.json ]; then
  echo "[dev] frontend -> http://localhost:3000"
  (cd frontend && exec npm run dev) & PIDS+=($!)
fi
wait
