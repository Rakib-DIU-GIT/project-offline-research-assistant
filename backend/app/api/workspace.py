"""Workspace cleanup endpoints: bulk delete papers, clear analysis history, start a new research."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from starlette.concurrency import run_in_threadpool

from app.core.deps import Container, get_container
from app.schemas.workspace import (
    BulkDeleteRequest,
    BulkDeleteResponse,
    ClearAnalysesResponse,
    ResetRequest,
    ResetResponse,
    WorkspaceSummary,
)

router = APIRouter(tags=["workspace"])


@router.get("/workspace/summary", response_model=WorkspaceSummary)
async def workspace_summary(c: Container = Depends(get_container)):
    return await run_in_threadpool(c.workspace.summary)


@router.post("/documents/bulk-delete", response_model=BulkDeleteResponse)
async def bulk_delete_documents(body: BulkDeleteRequest, c: Container = Depends(get_container)):
    return await run_in_threadpool(c.workspace.bulk_delete_documents, body.document_ids)


@router.delete("/analysis", response_model=ClearAnalysesResponse)
async def clear_analyses(
    kind: str | None = Query(None, pattern="^(chat|summary|literature_review|research_gaps|comparison|evaluation)$"),
    c: Container = Depends(get_container),
):
    return ClearAnalysesResponse(deleted=await run_in_threadpool(c.workspace.clear_analyses, kind))


@router.post("/workspace/reset", response_model=ResetResponse)
async def reset_workspace(body: ResetRequest | None = None, c: Container = Depends(get_container)):
    return await run_in_threadpool(c.workspace.reset, body or ResetRequest())
