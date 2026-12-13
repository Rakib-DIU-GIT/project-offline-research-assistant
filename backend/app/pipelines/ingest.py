"""Ingestion pipeline (stages 1-7). Every event is emitted by the code that performs the work."""

from __future__ import annotations

import logging
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pymupdf as fitz

from app.core.errors import AppError, IngestionError, JobCancelled
from app.nlp import metadata as md
from app.nlp.chunking import chunk_paragraphs
from app.nlp.cleaning import clean_document
from app.nlp.extraction import extract_pdf
from app.nlp.references import split_references
from app.nlp.sections import canonical_heading, segment
from app.schemas.documents import document_from_row
from app.services.jobs import JobContext
from app.utils.files import filename_stem, utcnow_iso

if TYPE_CHECKING:
    from app.core.deps import Container

log = logging.getLogger(__name__)

_REFS_HEADING = re.compile(r"(?im)^\s*(?:\d+\.?\s+)?(references|bibliography)\s*$")


def _probe(path: Path) -> int:
    try:
        doc = fitz.open(path)
    except Exception as exc:  # noqa: BLE001
        raise IngestionError("The file could not be opened as a PDF; it appears to be corrupted.", code="corrupted_pdf") from exc
    with doc:
        if doc.needs_pass:
            raise IngestionError("The PDF is password protected. Remove the password and upload it again.", code="encrypted_pdf")
        if doc.page_count == 0:
            raise IngestionError("The PDF contains no pages.", code="corrupted_pdf")
        return doc.page_count


def _raw_body_paragraphs(pages) -> list[str]:
    """Paragraph strings from raw page text, stopping at the References heading (used for TF-IDF keywords)."""
    out: list[str] = []
    for p in pages:
        for block in p.text.split("\n\n"):
            flat = re.sub(r"\s+", " ", block).strip()
            if canonical_heading(flat) == "References":
                return out
            if flat:
                out.append(flat)
    return out


def run_ingest(ctx: JobContext, c: Container, document_id: str) -> dict[str, Any]:
    s = c.settings
    row = c.docs.get(document_id)
    if row is None:
        raise AppError("Document no longer exists.", code="not_found", status_code=404)
    previous_ready = row["status"] == "ready" and row["num_chunks"] > 0
    t_start = time.perf_counter()
    path = c.pdf_path(row["stored_name"])

    try:
        c.docs.update(document_id, status="processing", error=None, ingest_job_id=ctx.analysis_id)

        # 1) ingestion ------------------------------------------------------------------------------
        ctx.start_stage("ingestion")
        pages_n = _probe(path)
        ctx.complete_stage("ingestion", filename=row["filename"], size_bytes=row["size_bytes"], pages=pages_n,
                           sha256_prefix=row["content_hash"][:12])

        # 2) extraction -----------------------------------------------------------------------------
        ctx.start_stage("extraction")
        ex = extract_pdf(path, ocr=c.ocr, progress=lambda i, n: ctx.progress("extraction", i, n, label="page"),
                         cancel_check=ctx.check_cancelled)
        title = md.sane_pdf_title(ex.pdf_meta.get("title"))
        layout_title, title_idx = md.title_from_layout(ex)
        title = title or layout_title
        authors = md.authors_from_layout(ex, title_idx if layout_title else -1) if layout_title else []
        year = md.extract_year(ex)
        head_text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", "\n\n".join(p.text for p in ex.pages[:2]))
        keywords = md.explicit_keywords(head_text)
        kw_source = "explicit" if keywords else None
        if not keywords:
            keywords = md.tfidf_keywords(_raw_body_paragraphs(ex.pages))
            kw_source = "tfidf" if keywords else None
        raw_text = ex.text
        abstract_found = bool(re.search(r"(?im)^\s*abstract\b", raw_text))
        references_found = bool(_REFS_HEADING.search(raw_text))
        words = len(raw_text.split())
        display_title = title or filename_stem(row["filename"])
        c.docs.update(document_id, title=display_title, authors=authors, year=year, page_count=ex.page_count, used_ocr=ex.used_ocr)
        ctx.complete_stage(
            "extraction", pages=ex.page_count, characters=ex.characters, words=words, used_ocr=ex.used_ocr,
            ocr_pages=len(ex.ocr_pages), title=display_title, title_source="pdf_metadata" if title and title != layout_title else ("layout" if layout_title else "filename"),
            authors=authors, year=year, keywords=keywords, keywords_source=kw_source,
            abstract_found=abstract_found, references_found=references_found, text_preview=raw_text[:300],
        )

        # 3) cleaning -------------------------------------------------------------------------------
        ctx.start_stage("cleaning")
        cleaned = clean_document(ex.pages)
        st = cleaned.stats
        if not cleaned.full_text.strip():
            raise IngestionError("No usable text remained after cleaning.", code="no_extractable_text")
        ctx.complete_stage(
            "cleaning", chars_before=st.chars_before, chars_after=st.chars_after,
            headers_footers_removed=st.headers_footers_removed, hyphenations_fixed=st.hyphenations_fixed,
            sample_before=st.sample_before, sample_after=st.sample_after,
        )

        # 4) tokenization ---------------------------------------------------------------------------
        ctx.start_stage("tokenization")
        embedder = c.embedder
        paragraphs, spans = segment(cleaned)
        counts = []
        batch = [p.text for p in paragraphs]
        for i in range(0, len(batch), 256):
            ctx.check_cancelled()
            counts.extend(embedder.count_tokens(batch[i : i + 256]))
        total_tokens = int(sum(counts))
        body_start = next((p.text for p in paragraphs if p.section not in ("Unknown",) and not p.is_heading), paragraphs[0].text)
        ctx.complete_stage(
            "tokenization", tokenizer=f"{type(embedder.tokenizer).__name__} ({embedder.model_name})",
            total_tokens=total_tokens, sample_tokens=embedder.tokenize_sample(body_start),
        )

        # 5) chunking -------------------------------------------------------------------------------
        ctx.start_stage("chunking")
        drafts = chunk_paragraphs(paragraphs, cleaned.full_text, embedder.count_tokens, s.chunk_size, s.chunk_overlap)
        if not drafts:
            raise IngestionError("The document yielded no text chunks.", code="no_extractable_text")
        refs = split_references(paragraphs)
        abstract = md.extract_abstract(paragraphs) or None
        avg = sum(d.token_count for d in drafts) / len(drafts)
        ctx.complete_stage(
            "chunking", num_chunks=len(drafts), chunk_size=s.chunk_size, chunk_overlap=s.chunk_overlap,
            avg_tokens=round(avg, 1), num_references=len(refs),
            preview=[{"index": d.index, "page": d.page_start, "section": d.section, "tokens": d.token_count, "text": d.text[:160]}
                     for d in drafts[:5]],
        )

        # 6) embedding ------------------------------------------------------------------------------
        ctx.start_stage("embedding")
        texts = [d.text for d in drafts]
        embedder.load()
        t0 = time.perf_counter()
        vectors = embedder.encode_documents(
            texts, on_batch=lambda done, total: ctx.progress("embedding", done, total, label="chunks"))
        enc_s = max(time.perf_counter() - t0, 1e-6)
        ctx.complete_stage(
            "embedding", model=embedder.model_name, dimension=int(vectors.shape[1]), num_vectors=int(vectors.shape[0]),
            device=embedder.device, vectors_per_sec=round(len(texts) / enc_s, 1),
            sample_vector=[round(float(x), 4) for x in vectors[0][:8]],
        )

        # 7) indexing: atomic swap of old chunks/vectors for the new ones --------------------------
        ctx.start_stage("indexing")
        ctx.check_cancelled()
        chunk_rows = [d.__dict__ for d in drafts]
        old_ids, new_ids = c.docs.replace_chunks(document_id, chunk_rows, vectors)
        c.store.swap(old_ids, new_ids, vectors)
        try:
            c.store.save()
        except Exception:  # noqa: BLE001 - index file is rebuilt from SQLite vectors on next start
            log.exception("could not persist FAISS index file")
        per_section: dict[str, int] = {}
        for d in drafts:
            per_section[d.section] = per_section.get(d.section, 0) + 1
        sections = [{"name": sp.name, "page_start": sp.page_start, "page_end": sp.page_end, "num_chunks": per_section.get(sp.name, 0)}
                    for sp in spans]
        processing_ms = int((time.perf_counter() - t_start) * 1000)
        c.docs.update(
            document_id, status="ready", error=None, abstract=abstract, keywords=keywords, keywords_source=kw_source,
            num_chunks=len(drafts), num_tokens=total_tokens, num_references=len(refs), references=refs, sections=sections,
            processed_at=utcnow_iso(), processing_ms=processing_ms,
            ingest_stats={"headers_footers_removed": st.headers_footers_removed, "hyphenations_fixed": st.hyphenations_fixed,
                          "avg_chunk_tokens": round(avg, 1), "embedding_model": embedder.model_name},
        )
        ctx.complete_stage("indexing", index_type="IndexIDMap2(IndexFlatIP) cosine", added=len(new_ids), total_vectors=c.store.size)
        ctx.completed_meta = {"num_chunks": len(drafts), "processing_ms": processing_ms}
        return document_from_row(c.docs.get(document_id)).model_dump()

    except Exception as exc:  # noqa: BLE001 - recorded on the document, then re-raised for the job
        _record_failure(c, document_id, exc, previous_ready)
        raise


def _record_failure(c: Container, document_id: str, exc: BaseException, previous_ready: bool) -> None:
    """Mark the document failed — unless a re-process of a ready document failed, in which case the old data stays."""
    if isinstance(exc, JobCancelled):
        err = {"code": "cancelled", "message": "Processing was cancelled."}
    elif isinstance(exc, AppError):
        err = exc.to_dict()
    else:
        log.exception("ingestion of %s crashed", document_id)
        err = {"code": "internal_error", "message": f"Unexpected error during processing: {type(exc).__name__}"}
    try:
        if previous_ready and c.docs.chunk_ids(document_id):
            c.docs.update(document_id, status="ready")
        else:
            c.docs.update(document_id, status="failed", error=err, processed_at=utcnow_iso())
    except Exception:  # noqa: BLE001
        log.exception("could not record ingestion failure")


