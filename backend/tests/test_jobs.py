"""Job manager + SSE: event order, persistence/replay, Last-Event-ID, ping, cancellation, failure shape."""

from __future__ import annotations

import json
import threading
import time

import pytest

from app.api import analysis as analysis_api
from app.core.errors import AppError
from tests.conftest import wait_job


def sse(client, aid, headers=None, limit=None):
    out, ids = [], []
    with client.stream("GET", f"/api/analysis/{aid}/events", headers=headers or {}) as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        for line in resp.iter_lines():
            if line.startswith("data:"):
                out.append(json.loads(line[5:]))
            elif line.startswith("id:"):
                ids.append(int(line[3:]))
            if limit and len(out) >= limit:
                break
    assert ids == [e["seq"] for e in out]  # SSE `id:` field == seq
    return out


def submit(client, runner, kind="chat", pool="query"):
    c = client.container
    aid = c.jobs.create(kind, [], "q", {})
    c.jobs.submit(aid, runner, pool=pool)
    return aid


def test_event_order_sequence_and_persistence(client):
    def runner(ctx):
        ctx.start_stage("retrieval")
        ctx.progress("retrieval", 1, 2, "a")
        ctx.progress("retrieval", 2, 2, "b")
        ctx.complete_stage("retrieval", num_selected=3)
        ctx.start_stage("generation")
        ctx.token("Hello ", "answer")
        ctx.token("world", "answer")
        ctx.complete_stage("generation", tokens=2)
        return {"answer": "Hello world"}

    aid = submit(client, runner)
    a = wait_job(client, aid)
    assert a["status"] == "completed" and a["result"] == {"answer": "Hello world"} and a["elapsed_ms"] >= 0
    evs = sse(client, aid)  # replay after completion
    assert [e["seq"] for e in evs] == list(range(1, len(evs) + 1))
    assert [e["type"] for e in evs] == [
        "analysis.started", "stage.started", "stage.progress", "stage.progress", "stage.completed", "stage.started",
        "token", "token", "stage.completed", "stage.completed", "analysis.completed"]
    assert evs[0]["data"] == {"kind": "chat", "document_ids": []}
    assert evs[2]["data"] == {"current": 1, "total": 2, "label": "a"}
    assert evs[6]["data"] == {"text": "Hello ", "step": "answer"} and evs[6]["stage"] == "generation"
    assert evs[4]["elapsed_ms"] >= 0 and evs[-1]["data"]["elapsed_ms"] == evs[-1]["elapsed_ms"]
    assert all(e["analysis_id"] == aid and e["ts"].endswith("Z") for e in evs)
    # stage states reflect the events
    st = {s["id"]: s for s in a["stages"]}
    assert st["retrieval"]["status"] == "completed" and st["retrieval"]["meta"] == {"num_selected": 3}
    assert st["context"]["status"] == "pending" and st["completed"]["status"] == "completed"


def test_last_event_id_resumes(client):
    aid = submit(client, lambda ctx: ctx.complete_stage("retrieval") or {"ok": 1})
    wait_job(client, aid)
    all_ev = sse(client, aid)
    tail = sse(client, aid, headers={"Last-Event-ID": "2"})
    assert [e["seq"] for e in tail] == [e["seq"] for e in all_ev if e["seq"] > 2]
    assert sse(client, aid, headers={"Last-Event-ID": str(all_ev[-1]["seq"])}) == []  # stream closes at once, nothing replayed


def test_live_stream_then_close_after_terminal(client):
    gate = threading.Event()

    def runner(ctx):
        ctx.start_stage("retrieval")
        gate.wait(10)
        ctx.complete_stage("retrieval")
        return {}

    aid = submit(client, runner)
    got: list[dict] = []

    def reader():
        got.extend(sse(client, aid))

    t = threading.Thread(target=reader)
    t.start()
    time.sleep(0.5)
    gate.set()
    t.join(15)
    assert not t.is_alive()
    assert got[0]["type"] == "analysis.started" and got[-1]["type"] == "analysis.completed"


def test_ping_comment_lines_on_idle_stream(client, monkeypatch):
    monkeypatch.setattr(analysis_api, "PING_INTERVAL_S", 0.2)
    gate = threading.Event()
    aid = submit(client, lambda ctx: (ctx.start_stage("retrieval"), gate.wait(10), ctx.complete_stage("retrieval"))[0:0] or {})
    lines = []
    with client.stream("GET", f"/api/analysis/{aid}/events") as resp:
        for line in resp.iter_lines():
            lines.append(line)
            if line.startswith(": ping"):
                gate.set()
            if line.startswith("data:") and "analysis.completed" in line:
                break
    assert any(x == ": ping" for x in lines)


def test_failure_shape_and_event(client):
    def runner(ctx):
        ctx.start_stage("generation")
        raise AppError("boom detail", code="llm_unavailable", status_code=503)

    aid = submit(client, runner)
    a = wait_job(client, aid)
    assert a["status"] == "failed" and a["error"] == {"code": "llm_unavailable", "message": "boom detail"} and a["result"] is None
    evs = sse(client, aid)
    assert [e["type"] for e in evs][-2:] == ["stage.failed", "analysis.failed"]
    assert evs[-1]["data"]["error"]["code"] == "llm_unavailable" and evs[-2]["stage"] == "generation"
    assert next(s for s in a["stages"] if s["id"] == "generation")["status"] == "failed"


def test_unexpected_exception_is_internal_error_without_leaking(client):
    def runner(ctx):
        raise ValueError("secret internals /Users/someone/file.txt")

    a = wait_job(client, submit(client, runner))
    assert a["status"] == "failed" and a["error"]["code"] == "internal_error" and "secret" not in a["error"]["message"]


def test_cooperative_cancellation_between_steps(client):
    started = threading.Event()

    def runner(ctx):
        ctx.start_stage("retrieval")
        started.set()
        for i in range(200):
            time.sleep(0.02)
            ctx.progress("retrieval", i, 200)  # checks the cancel flag
        return {"never": True}

    aid = submit(client, runner)
    assert started.wait(5)
    assert client.post(f"/api/analysis/{aid}/cancel").status_code == 200
    a = wait_job(client, aid, 10)
    assert a["status"] == "cancelled" and a["result"] is None
    assert sse(client, aid)[-1]["type"] == "analysis.cancelled"
    assert next(s for s in a["stages"] if s["id"] == "retrieval")["status"] == "failed"


def test_workers_run_concurrently(client):
    barrier = threading.Barrier(2, timeout=5)

    def runner(ctx):
        barrier.wait()  # only passes when two jobs run at the same time
        return {}

    ids = [submit(client, runner) for _ in range(2)]
    assert all(wait_job(client, i, 15)["status"] == "completed" for i in ids)


@pytest.mark.parametrize("kind", ["ingest", "evaluation", "comparison"])
def test_stage_lists_per_kind(client, kind):
    aid = client.container.jobs.create(kind, [], None, {})
    a = client.get(f"/api/analysis/{aid}").json()
    ids = [s["id"] for s in a["stages"]]
    expected = {"ingest": 8, "comparison": 12, "evaluation": 4}[kind]
    assert len(ids) == expected and ids[-1] == "completed" and all(s["status"] == "pending" for s in a["stages"])
