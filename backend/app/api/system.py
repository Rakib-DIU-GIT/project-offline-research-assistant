from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import Container, get_container

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/system/status")
def system_status(c: Container = Depends(get_container)) -> dict:
    s = c.settings
    ocr = c.ocr.status()
    counts = c.docs.counts()
    llm = c.llm.health()
    return {
        "offline_mode": s.offline_mode,
        "embedding": c.embedder.status(),
        "llm": {k: llm[k] for k in ("provider", "base_url", "model", "reachable", "model_available", "error")},
        "ocr": {"enabled": s.ocr_enabled, "available": ocr.available, "engine": ocr.engine, "languages": ocr.languages},
        "index": {"vectors": c.store.size, "documents_ready": counts.get("ready", 0), "documents_total": counts.get("total", 0)},
        "config": {
            "chunk_size": s.chunk_size, "chunk_overlap": s.chunk_overlap, "top_k": s.top_k, "min_score": s.min_score,
            "max_upload_mb": s.max_upload_mb, "max_context_tokens": s.max_context_tokens,
        },
    }
