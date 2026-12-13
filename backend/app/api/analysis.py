"""Analysis jobs: start, list, get, SSE events, cancel, delete; plus the research/literature/gaps/compare/summary shortcuts."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, Header, Query, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.core.deps import Container, get_container
from app.core.errors import NotFoundError
from app.schemas.requests import ChatRequest, CompareRequest, EmptyBody, FocusRequest, StartAnalysisRequest
from app.services.events import TERMINAL_EVENTS

router = APIRouter(tags=["analysis"])

PING_INTERVAL_S = 15.0  # module-level so tests can shorten it


def _created(aid: str) -> dict[str, str]:
    return {"analysis_id": aid}


@router.post("/analysis/start", status_code=202)
async def start_analysis(body: StartAnalysisRequest, c: Container = Depends(get_container)) -> dict[str, str]:
    aid = await run_in_threadpool(c.analysis_service.start, body.kind, body.document_ids, body.query, body.options)
    return _created(aid)


@router.post("/research/chat", status_code=202)
async def research_chat(body: ChatRequest, c: Container = Depends(get_container)) -> dict[str, str]:
    options: dict[str, Any] = {"history": [h.model_dump() for h in body.history]}
    if body.top_k:
        options["top_k"] = body.top_k
    aid = await run_in_threadpool(c.analysis_service.start, "chat", body.document_ids, body.query, options)
    return _created(aid)


@router.post("/literature-review/generate", status_code=202)
async def literature_review(body: FocusRequest, c: Container = Depends(get_container)) -> dict[str, str]:
    aid = await run_in_threadpool(c.analysis_service.start, "literature_review", body.document_ids, body.focus, {"focus": body.focus})
    return _created(aid)


@router.post("/research-gaps/analyze", status_code=202)
async def research_gaps(body: FocusRequest, c: Container = Depends(get_container)) -> dict[str, str]:
    aid = await run_in_threadpool(c.analysis_service.start, "research_gaps", body.document_ids, body.focus, {"focus": body.focus})
    return _created(aid)


@router.post("/papers/compare", status_code=202)
async def compare_papers(body: CompareRequest, c: Container = Depends(get_container)) -> dict[str, str]:
    aid = await run_in_threadpool(c.analysis_service.start, "comparison", body.document_ids, None, {})
    return _created(aid)


@router.post("/papers/{doc_id}/summary", status_code=202)
async def paper_summary(doc_id: str, body: EmptyBody | None = None, c: Container = Depends(get_container)) -> dict[str, str]:
    aid = await run_in_threadpool(c.analysis_service.start, "summary", [doc_id], None, {})
    return _created(aid)


@router.get("/analysis")
def list_analyses(kind: str | None = Query(None, pattern="^(ingest|chat|summary|literature_review|research_gaps|comparison|evaluation)$"),
                  limit: int = Query(50, ge=1, le=500), c: Container = Depends(get_container)):
    return [c.analysis_service.public(a) for a in c.analyses.list(kind, limit)]


@router.get("/analysis/{analysis_id}")
def get_analysis(analysis_id: str, c: Container = Depends(get_container)):
    a = c.analyses.get(analysis_id)
    if not a:
        raise NotFoundError("Analysis not found.")
    return c.analysis_service.public(a)


@router.post("/analysis/{analysis_id}/cancel")
def cancel_analysis(analysis_id: str, c: Container = Depends(get_container)):
    a = c.analyses.get(analysis_id)
    if not a:
        raise NotFoundError("Analysis not found.")
    c.jobs.cancel(analysis_id)
    return c.analysis_service.public(c.analyses.get(analysis_id))


@router.delete("/analysis/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: str, c: Container = Depends(get_container)) -> Response:
    a = c.analyses.get(analysis_id)
    if not a:
        raise NotFoundError("Analysis not found.")
    if c.jobs.is_active(analysis_id):
        c.jobs.cancel(analysis_id)
    c.analyses.delete(analysis_id)
    return Response(status_code=204)


def _sse(ev: dict[str, Any]) -> str:
    return f"id: {ev['seq']}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"


@router.get("/analysis/{analysis_id}/events")
async def analysis_events(analysis_id: str, last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
                          c: Container = Depends(get_container)):
    if not c.analyses.get(analysis_id):
        raise NotFoundError("Analysis not found.")
    after = int(last_event_id) if last_event_id and last_event_id.strip().isdigit() else 0
    loop = asyncio.get_running_loop()

    async def stream():
        sub = c.hub.subscribe(analysis_id, loop)  # subscribe BEFORE reading history: no gap, dedupe by seq
        try:
            last = after
            for ev in await run_in_threadpool(c.analyses.events_after, analysis_id, last):
                yield _sse(ev)
                last = ev["seq"]
                if ev["type"] in TERMINAL_EVENTS:
                    return
            tail = await run_in_threadpool(c.analyses.last_event, analysis_id)
            if tail and tail[0] <= last and tail[1] in TERMINAL_EVENTS:
                return  # client resumed after the terminal event: nothing more will ever be sent
            while True:
                try:
                    ev = await asyncio.wait_for(sub.queue.get(), timeout=PING_INTERVAL_S)
                except TimeoutError:
                    yield ": ping\n\n"
                    continue
                if ev["seq"] <= last:
                    continue
                last = ev["seq"]
                yield _sse(ev)
                if ev["type"] in TERMINAL_EVENTS:
                    return
        finally:
            sub.close()

    return StreamingResponse(
        stream(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
