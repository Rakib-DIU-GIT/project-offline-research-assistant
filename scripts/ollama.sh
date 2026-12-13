#!/usr/bin/env bash
# Local LLM helper. Uses a system Ollama if present, otherwise a standalone copy in tools/ollama (nothing system-wide is touched).
#   scripts/ollama.sh install   download the standalone binary (macOS) if no Ollama is available
#   scripts/ollama.sh ensure    start the server in the background if it is not already reachable
#   scripts/ollama.sh pull      pull the configured model (LLM_MODEL from .env, default llama3.2:3b); needs internet
#   scripts/ollama.sh serve     run the server in the foreground
#   scripts/ollama.sh stop      stop a server started by 'ensure'
#   scripts/ollama.sh status
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
set -a; [ -f .env ] && . ./.env; set +a
URL="${OLLAMA_BASE_URL:-http://localhost:11434}"
MODEL="${LLM_MODEL:-llama3.2:3b}"
LOCAL_BIN="$ROOT/tools/ollama/ollama"
PIDFILE="$ROOT/storage/ollama.pid"
mkdir -p storage

reachable() { curl -fs --max-time 2 "$URL/api/tags" >/dev/null 2>&1; }
bin() { if command -v ollama >/dev/null 2>&1; then command -v ollama; elif [ -x "$LOCAL_BIN" ]; then echo "$LOCAL_BIN"; fi; }
# a standalone binary keeps its models inside the repo; a system install keeps its own
if [ "$(bin)" = "$LOCAL_BIN" ]; then export OLLAMA_MODELS="$ROOT/models/ollama"; fi
have_model() { curl -fs --max-time 5 "$URL/api/tags" 2>/dev/null | grep -q "\"name\":\"$MODEL\""; }

cmd_install() {
  if [ -n "$(bin)" ]; then echo "Ollama already available: $(bin)"; return; fi
  [ "$(uname -s)" = "Darwin" ] || { echo "Automatic Ollama download is macOS-only. Install it from https://ollama.com/download, then re-run." >&2; exit 1; }
  echo "Downloading standalone Ollama into tools/ollama ..."
  mkdir -p tools/ollama models/ollama
  curl -fL --progress-bar -o tools/ollama/ollama-darwin.tgz https://github.com/ollama/ollama/releases/latest/download/ollama-darwin.tgz
  tar -xzf tools/ollama/ollama-darwin.tgz -C tools/ollama
  [ -x "$LOCAL_BIN" ] || { echo "Download did not contain tools/ollama/ollama" >&2; exit 1; }
  echo "Installed: $("$LOCAL_BIN" --version 2>&1 | tail -1)"
}

cmd_ensure() {
  if reachable; then echo "Ollama already running at $URL"; return; fi
  [ -n "$(bin)" ] || { echo "Ollama is not installed - run 'make install' (or install from https://ollama.com/download)." >&2; return 1; }
  echo "Starting Ollama in the background (log: storage/ollama.log) ..."
  nohup "$(bin)" serve >"$ROOT/storage/ollama.log" 2>&1 &
  echo $! >"$PIDFILE"
  for _ in $(seq 1 30); do reachable && { echo "Ollama is up."; return; }; sleep 1; done
  echo "Ollama did not become reachable; see storage/ollama.log" >&2; return 1
}

cmd_pull() {
  [ -n "$(bin)" ] || { echo "Ollama is not installed - run 'scripts/ollama.sh install' first." >&2; exit 1; }
  started=0
  if ! reachable; then cmd_ensure; started=1; fi
  if have_model; then echo "Model $MODEL already installed."; else echo "Pulling $MODEL (one-time download, ~2 GB) ..."; "$(bin)" pull "$MODEL"; fi
  [ "$started" = 1 ] && cmd_stop || true
}

cmd_serve() { [ -n "$(bin)" ] || { echo "Ollama is not installed." >&2; exit 1; }; exec "$(bin)" serve; }

cmd_stop() {
  if [ -f "$PIDFILE" ]; then kill "$(cat "$PIDFILE")" 2>/dev/null && echo "Stopped Ollama started by this project." || true; rm -f "$PIDFILE"; fi
}

cmd_status() {
  echo "binary : $(bin || true)"; [ -n "$(bin)" ] || echo "         (not installed)"
  if reachable; then echo "server : running at $URL"; else echo "server : not running"; fi
  if reachable; then have_model && echo "model  : $MODEL installed" || echo "model  : $MODEL MISSING -> make pull-model"; fi
}

case "${1:-status}" in
  install) cmd_install ;; ensure) cmd_ensure ;; pull) cmd_pull ;; serve) cmd_serve ;; stop) cmd_stop ;; status) cmd_status ;;
  *) sed -n '2,10p' "$0"; exit 2 ;;
esac
