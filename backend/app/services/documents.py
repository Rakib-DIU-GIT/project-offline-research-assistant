"""Document lifecycle: validated upload, duplicate detection, ingestion jobs, reprocess, safe delete, restart recovery."""

from __future__ import annotations

import hashlib
import logging
import os
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi import UploadFile

from app.core.errors import ConflictError, NotFoundError, ValidationFailure
from app.pipelines.ingest import run_ingest
from app.schemas.documents import UploadItem, UploadResponse, document_from_row
from app.utils.files import filename_stem, new_id, sanitize_display_filename, utcnow_iso

if TYPE_CHECKING:
    from app.core.deps import Container

log = logging.getLogger(__name__)


class DocumentService:
    def __init__(self, c: Container):
        self.c = c

    # ------------------------------------------------------------------ upload
    async def upload(self, files: list[UploadFile]) -> UploadResponse:
        s = self.c.settings
        if not files:
            raise ValidationFailure("No files were provided (multipart field name: 'files').")
        if len(files) > s.max_files_per_upload:
            raise ValidationFailure(
                f"Too many files: at most {s.max_files_per_upload} per upload.",
                details={"max_files": s.max_files_per_upload},
            )
        results = [await self._upload_one(f) for f in files]
        return UploadResponse(results=results)

    def _reject(self, filename: str, code: str, message: str) -> UploadItem:
        return UploadItem(filename=filename, outcome="rejected", error={"code": code, "message": message})  # type: ignore[arg-type]

    async def _upload_one(self, f: UploadFile) -> UploadItem:
        s = self.c.settings
        display = sanitize_display_filename(f.filename)
        if not display.lower().endswith(".pdf"):
            return self._reject(display, "invalid_file_type", "Only PDF files (.pdf) are accepted.")

        tmp = s.tmp_dir / f"{new_id()}.upload"
        h = hashlib.sha256()
        size = 0
        head = b""
        try:
            with open(tmp, "wb") as out:
                while True:
                    block = await f.read(1024 * 1024)
                    if not block:
                        break
                    if not head:
                        head = block[:8]
                    size += len(block)
                    if size > s.max_upload_bytes:
                        return self._reject(display, "file_too_large", f"The file exceeds the {s.max_upload_mb} MB upload limit.")
                    h.update(block)
                    out.write(block)
            if size == 0:
                return self._reject(display, "empty_file", "The file is empty.")
            if not head.startswith(b"%PDF-"):
                return self._reject(display, "invalid_pdf_header", "The file does not look like a PDF (missing %PDF- header).")

            digest = h.hexdigest()
            existing = self.c.docs.get_by_hash(digest)
            if existing:
                return UploadItem(filename=display, outcome="duplicate", document=document_from_row(existing))

            doc_id = new_id()
            stored = f"{doc_id}.pdf"
            final = self.c.pdf_path(stored)
            os.replace(tmp, final)
            try:
                self.c.docs.insert({
                    "id": doc_id, "filename": display, "stored_name": stored, "title": filename_stem(display),
                    "size_bytes": size, "content_hash": digest, "status": "queued", "uploaded_at": utcnow_iso(),
                })
            except Exception:
                final.unlink(missing_ok=True)
                raise
            snapshot = self.c.docs.get(doc_id)  # taken before the worker can move it to "processing"
            snapshot["ingest_job_id"] = self._start_ingest(doc_id)
            return UploadItem(filename=display, outcome="accepted", document=document_from_row(snapshot))
        finally:
            tmp.unlink(missing_ok=True)

    def _start_ingest(self, doc_id: str) -> str:
        aid = self.c.jobs.create("ingest", [doc_id])
        self.c.docs.update(doc_id, ingest_job_id=aid)
        self.c.jobs.submit(aid, lambda ctx: run_ingest(ctx, self.c, doc_id), pool="ingest")
        return aid

    # --------------------------------------------------------------- read
    def get(self, doc_id: str) -> dict[str, Any]:
        row = self.c.docs.get(doc_id)
        if not row:
            raise NotFoundError("Document not found.")
        return row

    def file_path(self, doc_id: str) -> Path:
        row = self.get(doc_id)
        path = self.c.pdf_path(row["stored_name"])
        if not path.is_file():
            raise NotFoundError("The stored PDF file is missing.")
        return path

    # ------------------------------------------------------------ reprocess
    def reprocess(self, doc_id: str) -> dict[str, Any]:
        row = self.get(doc_id)
        old_job = row.get("ingest_job_id")
        if old_job and self.c.jobs.is_active(old_job):
            raise ConflictError("This document is already being processed.")
        if not self.c.pdf_path(row["stored_name"]).is_file():
            raise NotFoundError("The stored PDF file is missing; delete the document and upload it again.")
        self.c.docs.update(doc_id, status="queued", error=None)
        snapshot = self.c.docs.get(doc_id)
        snapshot["ingest_job_id"] = self._start_ingest(doc_id)
        return snapshot  # type: ignore[return-value]

    # --------------------------------------------------------------- delete
    def delete(self, doc_id: str) -> None:
        """Remove file, chunks, vectors, ingest analyses/events. Partial failures are logged, not fatal."""
        row = self.get(doc_id)
        job = row.get("ingest_job_id")
        if job and self.c.jobs.is_active(job):
            self.c.jobs.cancel(job)
            deadline = time.time() + 10
            while self.c.jobs.is_active(job) and time.time() < deadline:
                time.sleep(0.05)
        errors: list[str] = []

        def attempt(label: str, fn) -> None:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                errors.append(label)
                log.warning("delete %s: step '%s' failed: %s", doc_id, label, type(exc).__name__)

        ids = self.c.docs.chunk_ids(doc_id)
        attempt("vectors", lambda: self.c.store.remove(ids))
        attempt("index_file", self.c.store.save)
        attempt("chunks", lambda: self.c.docs.delete_chunks(doc_id))
        attempt("pdf", lambda: self.c.pdf_path(row["stored_name"]).unlink(missing_ok=True))
        attempt("ingest_events", lambda: self.c.analyses.delete_for_document(doc_id))
        attempt("document", lambda: self.c.docs.delete(doc_id))
        if errors:
            log.warning("delete %s finished with partial failures: %s", doc_id, errors)

    # ------------------------------------------------------------- recovery
    def recover(self) -> None:
        """Documents left queued/processing by a previous process: restore ready state or re-queue ingestion."""
        for row in self.c.docs.list():
            if row["status"] not in ("queued", "processing"):
                continue
            doc_id = row["id"]
            if self.c.docs.chunk_ids(doc_id):
                self.c.docs.update(doc_id, status="ready")
                continue
            if self.c.pdf_path(row["stored_name"]).is_file():
                log.info("re-queueing interrupted ingestion of %s", doc_id)
                self._start_ingest(doc_id)
            else:
                self.c.docs.update(doc_id, status="failed",
                                   error={"code": "internal_error", "message": "The stored PDF file is missing."})

