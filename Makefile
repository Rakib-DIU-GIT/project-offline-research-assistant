# Offline Research Assistant - one-command setup and run.
#   make install   (once, needs internet)    make dev   (every day)    make help
SHELL := /bin/bash
.DEFAULT_GOAL := help
PY := backend/.venv/bin/python
DB ?= storage/app.db

.PHONY: help doctor install install-backend install-frontend install-models install-ollama pull-model \
        doctor-required db db-shell db-summary dev backend frontend ollama stop status check test test-backend test-frontend lint build reset-data clean

help: ## Show this help
	@echo "Offline Research Assistant"; echo
	@echo "First time on a new machine (internet needed once):"; echo "  make doctor   # what is missing?"; echo "  make install  # everything: Python env, npm, embedding model, Ollama + LLM"; echo
	@echo "Every day:"; echo "  make dev      # backend :8000 + frontend :3000 (+ Ollama)  ->  open http://localhost:3000"; echo
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-17s %s\n",$$1,$$2}'

doctor: ## Check prerequisites and current state
	@scripts/doctor.sh

install: doctor-required install-backend install-frontend install-models install-ollama pull-model check ## Full one-time setup (needs internet)
	@echo; echo "All set. Start the app with:  make dev"

doctor-required:
	@scripts/doctor.sh || { echo; echo "Fix the [FAIL] items above, then run 'make install' again."; exit 1; }

install-backend: ## Python 3.12 venv + backend dependencies
	@scripts/setup.sh --skip-frontend --skip-models

install-frontend: ## npm install for the frontend
	@cd frontend && npm install

install-models: ## Download the embedding model into models/ (internet once)
	@$(PY) scripts/download_models.py

install-ollama: ## Install a standalone Ollama into tools/ if none is available
	@scripts/ollama.sh install

pull-model: ## Download the local LLM (LLM_MODEL in .env, default llama3.2:3b, ~2 GB)
	@scripts/ollama.sh pull

dev: ## Run everything: Ollama + backend (:8000) + frontend (:3000). Ctrl+C stops all
	@trap 'scripts/ollama.sh stop' EXIT; \
	  scripts/ollama.sh ensure || echo "(continuing without LLM: chat/analysis will report llm_unavailable)"; \
	  scripts/dev.sh

backend: ## Run only the backend (:8000, Swagger at /docs)
	@set -a; [ -f .env ] && . ./.env; set +a; cd backend && exec .venv/bin/uvicorn app.main:app --host $${API_HOST:-127.0.0.1} --port $${API_PORT:-8000}

frontend: ## Run only the frontend (:3000)
	@cd frontend && npm run dev

ollama: ## Run only the local LLM server in the foreground
	@scripts/ollama.sh serve

stop: ## Stop leftover backend/frontend processes and the Ollama started by this project
	@-pkill -f "uvicorn app.main:app" 2>/dev/null; pkill -f "next dev" 2>/dev/null; pkill -f "next-server" 2>/dev/null; true
	@scripts/ollama.sh stop

status: ## Is the backend / frontend / Ollama running?
	@printf 'backend  : '; curl -fs --max-time 2 localhost:8000/api/health >/dev/null && echo up || echo down
	@printf 'frontend : '; curl -fs --max-time 2 -o /dev/null localhost:3000 && echo up || echo down
	@scripts/ollama.sh status

db: ## Open the SQLite database in DB Browser for SQLite (view only: do not edit cells)
	@test -f "$(DB)" || { echo "No database at $(DB) yet. Start the app once ('make dev') so it is created."; exit 1; }
	@if [ -d "/Applications/DB Browser for SQLite.app" ]; then open -a "DB Browser for SQLite" "$(DB)"; \
	else echo "DB Browser for SQLite is not installed. Install: brew install --cask db-browser-for-sqlite"; echo "Or use 'make db-shell' / 'make db-summary' (terminal)."; exit 1; fi

db-shell: ## SQLite terminal on the database, read-only session (.tables, .schema documents, SELECT ...)
	@test -f "$(DB)" || { echo "No database at $(DB) yet. Start the app once ('make dev') so it is created."; exit 1; }
	@echo "Read-only session. Try: .tables | .schema documents | SELECT title,status FROM documents; | .quit"
	@sqlite3 -cmd "PRAGMA query_only=ON;" -header -column "$(DB)"

db-summary: ## Print what is stored: row counts and the paper list
	@test -f "$(DB)" || { echo "No database at $(DB) yet. Start the app once ('make dev') so it is created."; exit 1; }
	@sqlite3 -cmd "PRAGMA query_only=ON;" -header -column "$(DB)" \
	  "SELECT 'documents' AS tbl, COUNT(*) AS rows FROM documents UNION ALL SELECT 'chunks', COUNT(*) FROM chunks UNION ALL SELECT 'chunk_vectors', COUNT(*) FROM chunk_vectors UNION ALL SELECT 'analyses', COUNT(*) FROM analyses UNION ALL SELECT 'analysis_events', COUNT(*) FROM analysis_events UNION ALL SELECT 'evaluation_runs', COUNT(*) FROM evaluation_runs UNION ALL SELECT 'ratings', COUNT(*) FROM ratings;" \
	  "SELECT substr(title,1,48) AS title, status, page_count AS pages, num_chunks AS chunks FROM documents ORDER BY uploaded_at DESC;"

check: ## Verify offline readiness (loads models with the network blocked; starts Ollama if needed)
	@scripts/ollama.sh ensure || true
	@$(PY) scripts/check_offline.py

test: test-backend test-frontend ## Run all tests

test-backend: ## Backend tests (pytest)
	@cd backend && .venv/bin/python -m pytest -q

test-frontend: ## Frontend tests (vitest)
	@cd frontend && npm test

lint: ## ruff + eslint + tsc
	@cd backend && .venv/bin/ruff check . ../scripts
	@cd frontend && npm run lint && npm run typecheck

build: ## Production build of the frontend
	@cd frontend && npm run build

reset-data: ## DELETE uploaded PDFs, database and index (asks first; models are kept)
	@read -p "Delete everything in storage/ (PDFs, DB, index)? [y/N] " a; [ "$$a" = y ] && find storage -mindepth 1 ! -name .gitkeep -delete && echo "storage/ cleared" || echo "cancelled"

clean: ## Remove caches and build output (keeps data and models)
	@rm -rf frontend/.next backend/.pytest_cache backend/.ruff_cache; find backend -name __pycache__ -type d -prune -exec rm -rf {} + ; echo cleaned
