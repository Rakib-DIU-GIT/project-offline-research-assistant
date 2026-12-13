"""Workspace cleanup bodies and responses (docs/API.md -> Workspace cleanup)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BulkDeleteRequest(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=500)


class ResetRequest(BaseModel):
    documents: bool = True
    analyses: bool = True
    evaluation: bool = False


class WorkspaceSummary(BaseModel):
    documents: int
    analyses: int
    evaluation_runs: int
    storage_bytes: int
    vectors: int


class BulkDeleteFailure(BaseModel):
    id: str
    error: dict


class BulkDeleteResponse(BaseModel):
    deleted: list[str]
    failed: list[BulkDeleteFailure]


class ClearAnalysesResponse(BaseModel):
    deleted: int


class ResetResponse(BaseModel):
    documents_deleted: int
    analyses_deleted: int
    evaluation_runs_deleted: int
