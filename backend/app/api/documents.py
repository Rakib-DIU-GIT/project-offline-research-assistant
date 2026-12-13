from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.core.deps import Container, get_container
from app.schemas.documents import Document, DocumentDetail, UploadResponse, detail_from_row, document_from_row

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", status_code=202, response_model=UploadResponse)
async def upload(files: list[UploadFile] = File(...), c: Container = Depends(get_container)) -> UploadResponse:
    return await c.document_service.upload(files)


@router.get("", response_model=list[Document])
def list_documents(status: str | None = Query(None, pattern="^(queued|processing|ready|failed)$"), c: Container = Depends(get_container)):
    return [document_from_row(r) for r in c.docs.list(status)]


@router.get("/{doc_id}", response_model=DocumentDetail)
def get_document(doc_id: str, c: Container = Depends(get_container)):
    return detail_from_row(c.document_service.get(doc_id))


@router.get("/{doc_id}/file")
def get_file(doc_id: str, c: Container = Depends(get_container)):
    row = c.document_service.get(doc_id)
    path = c.document_service.file_path(doc_id)
    return FileResponse(
        path, media_type="application/pdf", filename=row["filename"], content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"},
    )


@router.post("/{doc_id}/reprocess", status_code=202, response_model=Document)
async def reprocess(doc_id: str, c: Container = Depends(get_container)):
    row = await run_in_threadpool(c.document_service.reprocess, doc_id)
    return document_from_row(row)


@router.delete("/{doc_id}", status_code=204)
async def delete_document(doc_id: str, c: Container = Depends(get_container)) -> Response:
    await run_in_threadpool(c.document_service.delete, doc_id)
    return Response(status_code=204)
