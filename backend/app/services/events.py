"""Thread-safe event hub: worker threads emit (persist + fan out), asyncio SSE generators subscribe."""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any

from app.repositories.analyses import AnalysisRepo
from app.utils.files import utcnow_iso

log = logging.getLogger(__name__)

TERMINAL_EVENTS = {"analysis.completed", "analysis.failed", "analysis.cancelled"}


class Subscription:
    def __init__(self, hub: EventHub, analysis_id: str, loop: asyncio.AbstractEventLoop):
        self.hub, self.analysis_id, self.loop = hub, analysis_id, loop
        self.queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    def close(self) -> None:
        self.hub._unsubscribe(self)


class EventHub:
    def __init__(self, repo: AnalysisRepo):
        self.repo = repo
        self._lock = threading.Lock()
        self._seq: dict[str, int] = {}
        self._subs: dict[str, list[Subscription]] = {}

    def emit(
        self, analysis_id: str, type_: str, *, stage: str | None = None, elapsed_ms: int | None = None, data: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        with self._lock:
            seq = self._seq.get(analysis_id)
            if seq is None:
                seq = self.repo.max_seq(analysis_id)
            seq += 1
            self._seq[analysis_id] = seq
            ev: dict[str, Any] = {"seq": seq, "analysis_id": analysis_id, "ts": utcnow_iso(), "type": type_}
            if stage:
                ev["stage"] = stage
            if elapsed_ms is not None:
                ev["elapsed_ms"] = int(elapsed_ms)
            ev["data"] = data or {}
            self.repo.add_event(analysis_id, ev)
            subs = list(self._subs.get(analysis_id, ()))
        for s in subs:
            try:
                s.loop.call_soon_threadsafe(s.queue.put_nowait, ev)
            except RuntimeError:  # loop closed
                pass
        if type_ in TERMINAL_EVENTS:
            with self._lock:
                self._seq.pop(analysis_id, None)
        return ev

    def subscribe(self, analysis_id: str, loop: asyncio.AbstractEventLoop) -> Subscription:
        sub = Subscription(self, analysis_id, loop)
        with self._lock:
            self._subs.setdefault(analysis_id, []).append(sub)
        return sub

    def _unsubscribe(self, sub: Subscription) -> None:
        with self._lock:
            lst = self._subs.get(sub.analysis_id, [])
            if sub in lst:
                lst.remove(sub)
            if not lst:
                self._subs.pop(sub.analysis_id, None)
