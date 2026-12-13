"""Background jobs: ThreadPoolExecutor workers, stage tracking, event emission, cooperative cancellation."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from app.core.errors import AppError, JobCancelled
from app.repositories.analyses import TERMINAL, AnalysisRepo
from app.services.events import EventHub
from app.utils.files import new_id, utcnow_iso

log = logging.getLogger(__name__)

INGEST_STAGES = ["ingestion", "extraction", "cleaning", "tokenization", "chunking", "embedding", "indexing", "completed"]
QUERY_STAGES = INGEST_STAGES[:7] + ["retrieval", "context", "generation", "validation", "completed"]
EVAL_STAGES = ["retrieval", "generation", "validation", "completed"]
STAGES_BY_KIND = {"ingest": INGEST_STAGES, "evaluation": EVAL_STAGES}


def stages_for(kind: str) -> list[str]:
    return STAGES_BY_KIND.get(kind, QUERY_STAGES)


class JobContext:
    """Handed to the code doing the work; every event is emitted from where the work happens."""

    def __init__(self, analysis_id: str, kind: str, hub: EventHub, repo: AnalysisRepo, cancel_event: threading.Event):
        self.analysis_id, self.kind, self.hub, self.repo = analysis_id, kind, hub, repo
        self.cancel_event = cancel_event
        self.stages: dict[str, dict[str, Any]] = {
            s: {"id": s, "status": "pending", "started_at": None, "elapsed_ms": None, "meta": {}} for s in stages_for(kind)
        }
        self._t0: dict[str, float] = {}
        self._last_persist = 0.0
        self._lock = threading.Lock()
        self.started = time.perf_counter()
        self._t0["completed"] = self.started
        self.completed_meta: dict[str, Any] | None = None  # runner may set the metadata of the final stage

    # ---- cancellation ----
    def check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            raise JobCancelled()

    @property
    def cancelled(self) -> bool:
        return self.cancel_event.is_set()

    # ---- stages ----
    def _persist(self, force: bool = True) -> None:
        now = time.perf_counter()
        if not force and now - self._last_persist < 0.5:
            return
        self._last_persist = now
        with self._lock:
            snapshot = [dict(v) for v in self.stages.values()]
        self.repo.update(self.analysis_id, stages=snapshot)

    def _stage(self, stage: str) -> dict[str, Any]:
        return self.stages.setdefault(stage, {"id": stage, "status": "pending", "started_at": None, "elapsed_ms": None, "meta": {}})

    def start_stage(self, stage: str, **data: Any) -> None:
        self.check_cancelled()
        st = self._stage(stage)
        st.update(status="running", started_at=utcnow_iso(), meta=dict(data))
        self._t0[stage] = time.perf_counter()
        self.hub.emit(self.analysis_id, "stage.started", stage=stage, data=data)
        self._persist()

    def progress(self, stage: str, current: int, total: int, label: str | None = None, **extra: Any) -> None:
        self.check_cancelled()
        data: dict[str, Any] = {"current": current, "total": total, **extra}
        if label is not None:
            data["label"] = label
        self._stage(stage)["meta"] = data
        self.hub.emit(self.analysis_id, "stage.progress", stage=stage, data=data)
        self._persist(force=False)

    def _elapsed(self, stage: str) -> int:
        t0 = self._t0.get(stage)
        return int((time.perf_counter() - t0) * 1000) if t0 else 0

    def complete_stage(self, stage: str, **meta: Any) -> None:
        st = self._stage(stage)
        elapsed = self._elapsed(stage)
        st.update(status="completed", elapsed_ms=elapsed, meta=meta)
        if st["started_at"] is None:
            st["started_at"] = utcnow_iso()
        self.hub.emit(self.analysis_id, "stage.completed", stage=stage, elapsed_ms=elapsed, data=meta)
        self._persist()

    def reuse_stage(self, stage: str, **meta: Any) -> None:
        st = self._stage(stage)
        st.update(status="reused", started_at=utcnow_iso(), elapsed_ms=0, meta=meta)
        self.hub.emit(self.analysis_id, "stage.reused", stage=stage, data=meta)
        self._persist()

    def skip_stage(self, stage: str, reason: str, **meta: Any) -> None:
        st = self._stage(stage)
        data = {"reason": reason, **meta}
        st.update(status="skipped", elapsed_ms=0, meta=data)
        self.hub.emit(self.analysis_id, "stage.skipped", stage=stage, data=data)
        self._persist()

    def fail_stage(self, stage: str, error: dict[str, Any]) -> None:
        st = self._stage(stage)
        elapsed = self._elapsed(stage)
        st.update(status="failed", elapsed_ms=elapsed, meta={**st.get("meta", {}), "error": error})
        self.hub.emit(self.analysis_id, "stage.failed", stage=stage, elapsed_ms=elapsed, data={"error": error})
        self._persist()

    def running_stage(self) -> str | None:
        return next((s for s, v in self.stages.items() if v["status"] == "running"), None)

    def token(self, text: str, step: str | None = None) -> None:
        self.check_cancelled()
        data: dict[str, Any] = {"text": text}
        if step:
            data["step"] = step
        self.hub.emit(self.analysis_id, "token", stage="generation", data=data)


Runner = Callable[[JobContext], Any]


class JobManager:
    def __init__(self, repo: AnalysisRepo, hub: EventHub, ingest_workers: int = 2, query_workers: int = 2):
        self.repo, self.hub = repo, hub
        self._pools = {
            "ingest": ThreadPoolExecutor(max_workers=ingest_workers, thread_name_prefix="ingest"),
            "query": ThreadPoolExecutor(max_workers=query_workers, thread_name_prefix="query"),
        }
        self._cancel: dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    def create(self, kind: str, document_ids: list[str], query: str | None = None, options: dict | None = None) -> str:
        aid = new_id()
        self.repo.create({
            "id": aid, "kind": kind, "status": "queued", "document_ids": document_ids, "query": query,
            "options": options or {}, "created_at": utcnow_iso(),
            "stages": [{"id": s, "status": "pending", "started_at": None, "elapsed_ms": None, "meta": {}} for s in stages_for(kind)],
        })
        return aid

    def submit(self, aid: str, runner: Runner, pool: str = "query") -> str:
        analysis = self.repo.get(aid)
        assert analysis is not None
        cancel = threading.Event()
        with self._lock:
            self._cancel[aid] = cancel
        self._pools[pool].submit(self._run, aid, analysis["kind"], analysis["document_ids"], runner, cancel)
        return aid

    def _run(self, aid: str, kind: str, document_ids: list[str], runner: Runner, cancel: threading.Event) -> None:
        ctx = JobContext(aid, kind, self.hub, self.repo, cancel)
        try:
            if cancel.is_set():
                raise JobCancelled()
            self.repo.update(aid, status="running", started_at=utcnow_iso())
            self.hub.emit(aid, "analysis.started", data={"kind": kind, "document_ids": document_ids})
            result = runner(ctx)
            elapsed = int((time.perf_counter() - ctx.started) * 1000)
            self._finish(ctx, "completed", elapsed, result=result)
        except JobCancelled:
            self._finish(ctx, "cancelled", int((time.perf_counter() - ctx.started) * 1000))
        except AppError as exc:
            self._finish(ctx, "failed", int((time.perf_counter() - ctx.started) * 1000), error=exc.to_dict())
        except Exception as exc:  # noqa: BLE001
            log.exception("job %s (%s) crashed", aid, kind)
            err = {"code": "internal_error", "message": f"Unexpected error: {type(exc).__name__}"}
            self._finish(ctx, "failed", int((time.perf_counter() - ctx.started) * 1000), error=err)
        finally:
            with self._lock:
                self._cancel.pop(aid, None)

    def _finish(self, ctx: JobContext, status: str, elapsed: int, result: Any = None, error: dict | None = None) -> None:
        aid = ctx.analysis_id
        running = ctx.running_stage()
        if status != "completed" and running:
            if status == "failed" and error:
                ctx.fail_stage(running, error)
            else:
                ctx.stages[running].update(status="failed", elapsed_ms=ctx._elapsed(running))
        if status == "completed":
            ctx.complete_stage("completed", **(ctx.completed_meta or {"elapsed_ms": elapsed}))
        ctx._persist()
        self.repo.update(
            aid, status=status, finished_at=utcnow_iso(), elapsed_ms=elapsed,
            error=error, result=result if status == "completed" else None,
        )
        if status == "completed":
            self.hub.emit(aid, "analysis.completed", elapsed_ms=elapsed, data={"elapsed_ms": elapsed})
        elif status == "failed":
            self.hub.emit(aid, "analysis.failed", elapsed_ms=elapsed, data={"error": error})
        else:
            self.hub.emit(aid, "analysis.cancelled", elapsed_ms=elapsed, data={})

    def cancel(self, aid: str) -> bool:
        with self._lock:
            ev = self._cancel.get(aid)
        if ev is None:
            return False
        ev.set()
        return True

    def is_active(self, aid: str) -> bool:
        with self._lock:
            return aid in self._cancel

    def recover_interrupted(self) -> list[dict[str, Any]]:
        """Mark jobs left queued/running by a previous process as failed(interrupted). Returns their rows."""
        rows = self.repo.mark_interrupted()
        for a in rows:
            if a["status"] in TERMINAL:
                continue
            stages = a.get("stages") or []
            for st in stages:
                if st.get("status") == "running":
                    st["status"] = "failed"
            err = {"code": "interrupted", "message": "The server stopped while this job was running; start it again."}
            self.repo.update(a["id"], status="failed", finished_at=utcnow_iso(), error=err, stages=stages)
            self.hub.emit(a["id"], "analysis.failed", data={"error": err})
        return rows

    def shutdown(self) -> None:
        with self._lock:
            for ev in self._cancel.values():
                ev.set()
        for p in self._pools.values():
            p.shutdown(wait=False, cancel_futures=True)
