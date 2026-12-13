"""Bulk cleanup: delete many papers, clear analysis history, or reset the whole workspace for a new research topic."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from app.core.errors import AppError, NotFoundError
from app.schemas.workspace import (
    BulkDeleteFailure,
    BulkDeleteResponse,
    ResetRequest,
    ResetResponse,
    WorkspaceSummary,
)

if TYPE_CHECKING:
    from app.core.deps import Container

log = logging.getLogger(__name__)
STOP_TIMEOUT_S = 10.0


class WorkspaceService:
    def __init__(self, c: Container):
        self.c = c

    # ------------------------------------------------------------- summary
    def summary(self) -> WorkspaceSummary:
        c = self.c
        pdf_bytes = sum(p.stat().st_size for p in c.settings.pdf_dir.glob("*.pdf") if p.is_file())
        return WorkspaceSummary(
            documents=len(c.docs.list()),
            analyses=sum(1 for a in c.analyses.list(limit=100_000) if a["kind"] != "ingest"),
            evaluation_runs=len(c.evals.list_runs()),
            storage_bytes=pdf_bytes,
            vectors=c.store.size,
        )

    # ------------------------------------------------------- documents
    def bulk_delete_documents(self, ids: list[str]) -> BulkDeleteResponse:
        deleted: list[str] = []
        failed: list[BulkDeleteFailure] = []
        for doc_id in dict.fromkeys(ids):  # de-duplicate, keep order
            try:
                self.c.document_service.delete(doc_id)
                deleted.append(doc_id)
            except NotFoundError as exc:
                failed.append(BulkDeleteFailure(id=doc_id, error={"code": exc.code, "message": exc.message}))
            except AppError as exc:
                failed.append(BulkDeleteFailure(id=doc_id, error={"code": exc.code, "message": exc.message}))
            except Exception:  # noqa: BLE001 - one bad document must not block the rest
                log.exception("bulk delete: %s failed", doc_id)
                failed.append(BulkDeleteFailure(id=doc_id, error={"code": "internal_error", "message": "Could not delete this paper."}))
        return BulkDeleteResponse(deleted=deleted, failed=failed)

    # -------------------------------------------------------- analyses
    def _stop(self, analysis_id: str) -> None:
        jobs = self.c.jobs
        if not jobs.is_active(analysis_id):
            return
        jobs.cancel(analysis_id)
        deadline = time.time() + STOP_TIMEOUT_S
        while jobs.is_active(analysis_id) and time.time() < deadline:
            time.sleep(0.05)

    def clear_analyses(self, kind: str | None = None, *, include_ingest_of_existing: bool = False) -> int:
        """Delete analyses (+ events, ratings). Ingestion runs of documents that still exist belong to the document and are kept."""
        existing = {d["id"] for d in self.c.docs.list()}
        removed = 0
        for a in self.c.analyses.list(kind, limit=100_000):
            if a["kind"] == "ingest" and not include_ingest_of_existing and existing.intersection(a["document_ids"] or []):
                continue
            self._stop(a["id"])
            self.c.analyses.delete(a["id"])
            removed += a["kind"] != "ingest"  # report what the user sees as analyses, not per-paper ingestion runs
        return removed

    # ------------------------------------------------------------ reset
    def reset(self, req: ResetRequest) -> ResetResponse:
        c = self.c
        docs_deleted = 0
        if req.documents:
            ids = [d["id"] for d in c.docs.list()]
            docs_deleted = len(self.bulk_delete_documents(ids).deleted)
        analyses_deleted = self.clear_analyses(include_ingest_of_existing=True) if req.analyses else (
            self.clear_analyses() if req.documents else 0
        )
        runs_deleted = 0
        if req.evaluation:
            runs_deleted = c.evals.delete_all_runs()
        return ResetResponse(documents_deleted=docs_deleted, analyses_deleted=analyses_deleted, evaluation_runs_deleted=runs_deleted)
