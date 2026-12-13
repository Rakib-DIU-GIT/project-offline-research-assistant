"""Document-related schemas (docs/API.md: Document, DocumentDetail, UploadResponse)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.common import ApiErrorModel


class Document(BaseModel):
    id: str
    filename: str
    title: str
    authors: list[str]
    year: int | None
    abstract: str | None
    keywords: list[str]
    keywords_source: Literal["explicit", "tfidf"] | None = None  # additive: whether keywords were found in the paper or TF-IDF-extracted
    page_count: int
    num_chunks: int
    num_tokens: int
    num_references: int
    size_bytes: int
    content_hash: str
    status: Literal["queued", "processing", "ready", "failed"]
    error: ApiErrorModel | None
    used_ocr: bool
    uploaded_at: str
    processed_at: str | None
    ingest_job_id: str | None
    processing_ms: int | None


class SectionInfo(BaseModel):
    name: str
    page_start: int
    page_end: int
    num_chunks: int


class DocumentDetail(Document):
    sections: list[SectionInfo]
    references: list[str]


class UploadItem(BaseModel):
    filename: str
    outcome: Literal["accepted", "duplicate", "rejected"]
    document: Document | None = None
    error: ApiErrorModel | None = None


class UploadResponse(BaseModel):
    results: list[UploadItem]


def document_from_row(row: dict[str, Any]) -> Document:
    return Document(**{k: row.get(k) for k in Document.model_fields if k in row})


def detail_from_row(row: dict[str, Any]) -> DocumentDetail:
    base = {k: row.get(k) for k in Document.model_fields if k in row}
    return DocumentDetail(**base, sections=row.get("sections") or [], references=row.get("references") or [])
