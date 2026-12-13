#!/usr/bin/env bash
# Checks prerequisites for a fresh machine and says exactly what to install. Exit 1 if something required is missing.
#   scripts/doctor.sh
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
bad=0
ok()   { printf '  [ok]   %s\n' "$1"; }
warn() { printf '  [warn] %s\n' "$1"; }
fail() { printf '  [FAIL] %s\n' "$1"; bad=1; }

echo "Prerequisites"
case "$(uname -s)" in Darwin|Linux) ok "OS: $(uname -s) $(uname -m)" ;; *) fail "Unsupported OS $(uname -s). On Windows use WSL2 (Ubuntu)." ;; esac

if command -v node >/dev/null; then
  major="$(node -v | sed 's/^v//; s/\..*//')"
  if [ "$major" -ge 20 ]; then ok "Node.js $(node -v)"; else fail "Node.js $(node -v) is too old (need 20+). Install: https://nodejs.org or 'brew install node'"; fi
else fail "Node.js not found. Install: https://nodejs.org or 'brew install node'"; fi
command -v npm  >/dev/null && ok "npm $(npm -v)" || fail "npm not found (comes with Node.js)"
command -v curl >/dev/null && ok "curl" || fail "curl not found"

if command -v uv >/dev/null; then ok "uv $(uv --version | cut -d' ' -f2) (will provide Python 3.12 automatically)"
elif command -v python3.12 >/dev/null; then ok "python3.12"
else fail "Need uv or Python 3.12. Easiest: 'brew install uv'  (or: pip install uv  /  https://docs.astral.sh/uv/)"; fi

echo "Optional"
if command -v ollama >/dev/null; then ok "Ollama (system): $(command -v ollama)"
elif [ -x "$ROOT/tools/ollama/ollama" ]; then ok "Ollama (standalone in tools/ollama)"
else warn "Ollama not installed. 'make install' downloads a standalone copy into tools/ (macOS), or: brew install ollama"; fi
if command -v tesseract >/dev/null; then ok "Tesseract OCR (set OCR_ENABLED=true in .env to use it)"
else warn "Tesseract not installed: scanned PDFs will be rejected. Optional: 'brew install tesseract'"; fi

echo "State"
[ -x "$ROOT/backend/.venv/bin/python" ] && ok "backend/.venv exists" || warn "backend not installed yet -> make install"
[ -d "$ROOT/frontend/node_modules" ]    && ok "frontend/node_modules exists" || warn "frontend not installed yet -> make install"
[ -d "$ROOT/models/embedding" ] && [ -n "$(ls -A "$ROOT/models/embedding" 2>/dev/null)" ] && ok "embedding model downloaded" || warn "embedding model missing -> make install"
[ -f "$ROOT/.env" ] && ok ".env present" || warn ".env missing (created by make install)"
exit $bad
