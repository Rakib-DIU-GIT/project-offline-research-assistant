"""Starting and presenting analysis jobs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.core.errors import DocumentsNotReadyError, NotFoundError, ValidationFailure
from app.pipelines.query import run_query_job

if TYPE_CHECKING:
    from app.core.deps import Container

KINDS = {"chat", "summary", "literature_review", "research_gaps", "comparison"}


class AnalysisService:
    def __init__(self, c: Container):
        self.c = c

    def resolve_documents(self, document_ids: list[str] | None) -> list[str]:
        """Validate ids (de-duplicated, order kept). None => all ready documents."""
        if document_ids is None:
            ready = [d["id"] for d in self.c.docs.list("ready")]
            if not ready:
                raise ValidationFailure("There are no ready documents. Upload a PDF and wait until it is processed.")
            return list(reversed(ready))  # oldest first
        ids = list(dict.fromkeys(document_ids))
        if not ids:
            raise ValidationFailure("document_ids must contain at least one document.")
        rows = {d["id"]: d for d in self.c.docs.get_many(ids)}
        missing = [i for i in ids if i not in rows]
        if missing:
            raise NotFoundError("One or more documents were not found.", details={"document_ids": missing})
        not_ready = [i for i in ids if rows[i]["status"] != "ready"]
        if not_ready:
            raise DocumentsNotReadyError("Some documents are not ready (still processing or failed).", details={"document_ids": not_ready})
        return ids

    def start(self, kind: str, document_ids: list[str] | None, query: str | None = None, options: dict[str, Any] | None = None) -> str:
        if kind not in KINDS:
            raise ValidationFailure(f"Unsupported analysis kind '{kind}'.")
        ids = self.resolve_documents(document_ids)
        opts = dict(options or {})
        if kind == "chat" and not (query and query.strip()):
            raise ValidationFailure("A non-empty query is required for chat.")
        if kind == "comparison" and not 2 <= len(ids) <= 8:
            raise ValidationFailure("Comparison needs between 2 and 8 documents.")
        if kind == "summary" and len(ids) != 1:
            raise ValidationFailure("A summary covers exactly one document.")
        aid = self.c.jobs.create(kind, ids, query, {k: v for k, v in opts.items() if k != "history"} | (
            {"history_turns": len(opts["history"])} if opts.get("history") else {}))
        self.c.jobs.submit(aid, lambda ctx: run_query_job(ctx, self.c, kind, ids, query, opts), pool="query")
        return aid

    def public(self, a: dict[str, Any]) -> dict[str, Any]:
        return {k: a.get(k) for k in (
            "id", "kind", "status", "document_ids", "query", "options", "created_at", "started_at", "finished_at",
            "elapsed_ms", "error", "stages", "result")}
