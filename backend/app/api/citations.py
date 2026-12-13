from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import Container, get_container
from app.core.errors import NotFoundError

router = APIRouter(tags=["citations"])


@router.get("/citations/{chunk_id}")
def get_citation(chunk_id: int, c: Container = Depends(get_container)) -> dict:
    chunk = c.docs.get_chunk(chunk_id)
    doc = c.docs.get(chunk["document_id"]) if chunk else None
    if not chunk or not doc:
        raise NotFoundError("Citation not found.")
    return {
        "id": chunk["id"], "document_id": doc["id"], "document_title": doc["title"], "authors": doc["authors"], "year": doc["year"],
        "page": chunk["page_start"], "page_end": chunk["page_end"], "section": chunk["section"], "text": chunk["text"],
        "file_url": f"/api/documents/{doc['id']}/file",
    }
