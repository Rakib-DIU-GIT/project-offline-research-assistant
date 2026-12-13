"""Bulk delete, analysis history clearing and the 'start a new research' reset."""

from __future__ import annotations

import time

from tests.conftest import upload_and_wait, wait_job


def _chat(client, doc_id: str) -> str:
    aid = client.post("/api/research/chat", json={"query": "What accuracy does PlantLite achieve?", "document_ids": [doc_id]}).json()["analysis_id"]
    wait_job(client, aid)
    return aid


def test_summary_counts_real_state(client, pdfs):
    empty = client.get("/api/workspace/summary").json()
    assert empty == {"documents": 0, "analyses": 0, "evaluation_runs": 0, "storage_bytes": 0, "vectors": 0}
    a = upload_and_wait(client, pdfs["plant"])
    _chat(client, a["id"])
    s = client.get("/api/workspace/summary").json()
    assert s["documents"] == 1 and s["analyses"] == 1  # ingestion runs are not counted as analyses
    assert s["vectors"] == a["num_chunks"] > 0 and s["storage_bytes"] > 0


def test_bulk_delete_removes_selected_and_reports_unknown(client, pdfs):
    a = upload_and_wait(client, pdfs["plant"])
    b = upload_and_wait(client, pdfs["legal"])
    c = client.container
    b_ids = set(c.docs.chunk_ids(b["id"]))
    r = client.post("/api/documents/bulk-delete", json={"document_ids": [a["id"], "nope", a["id"]]})
    assert r.status_code == 200
    body = r.json()
    assert body["deleted"] == [a["id"]]  # duplicates collapsed
    assert [f["id"] for f in body["failed"]] == ["nope"] and body["failed"][0]["error"]["code"] == "not_found"
    assert client.get(f"/api/documents/{a['id']}").status_code == 404
    assert client.get(f"/api/documents/{b['id']}").status_code == 200
    assert set(c.store.ids().tolist()) == b_ids  # only the other paper's vectors remain


def test_bulk_delete_validation(client):
    assert client.post("/api/documents/bulk-delete", json={"document_ids": []}).status_code == 422
    assert client.post("/api/documents/bulk-delete", json={}).status_code == 422


def test_clear_history_keeps_documents_and_their_ingestion_runs(client, pdfs):
    doc = upload_and_wait(client, pdfs["plant"])
    chat_id = _chat(client, doc["id"])
    r = client.delete("/api/analysis")
    assert r.status_code == 200 and r.json() == {"deleted": 1}
    assert client.get(f"/api/analysis/{chat_id}").status_code == 404
    assert client.get(f"/api/analysis/{doc['ingest_job_id']}").status_code == 200  # belongs to the paper
    assert client.get(f"/api/documents/{doc['id']}").json()["status"] == "ready"


def test_clear_history_by_kind_and_rejects_ingest(client, pdfs):
    doc = upload_and_wait(client, pdfs["plant"])
    chat_id = _chat(client, doc["id"])
    assert client.delete("/api/analysis?kind=comparison").json() == {"deleted": 0}
    assert client.get(f"/api/analysis/{chat_id}").status_code == 200
    assert client.delete("/api/analysis?kind=ingest").status_code == 422
    assert client.delete("/api/analysis?kind=chat").json() == {"deleted": 1}


def test_reset_clears_papers_vectors_files_history_and_ratings(client, pdfs, tmp_path):
    a = upload_and_wait(client, pdfs["plant"])
    b = upload_and_wait(client, pdfs["legal"])
    chat_id = _chat(client, a["id"])
    client.container.evals.upsert_rating(chat_id, "literature_review", 3, None, "2024-01-01T00:00:00Z")
    assert len(client.get("/api/evaluation/ratings").json()) == 1
    r = client.post("/api/workspace/reset", json={})
    assert r.status_code == 200
    out = r.json()
    assert out["documents_deleted"] == 2 and out["analyses_deleted"] == 1 and out["evaluation_runs_deleted"] == 0
    c = client.container
    assert client.get("/api/documents").json() == []
    assert client.get("/api/analysis").json() == []
    assert c.store.size == 0 and c.docs.chunk_ids(a["id"]) == [] and c.docs.chunk_ids(b["id"]) == []
    assert list((tmp_path / "storage" / "pdfs").glob("*.pdf")) == []
    assert client.get("/api/evaluation/ratings").json() == []
    assert client.get("/api/workspace/summary").json()["vectors"] == 0
    # the workspace is immediately reusable for the next topic, and duplicates are no longer "known"
    again = upload_and_wait(client, pdfs["plant"])
    assert again["status"] == "ready"


def test_reset_options_and_evaluation_runs(client, pdfs):
    doc = upload_and_wait(client, pdfs["plant"])
    chat_id = _chat(client, doc["id"])
    c = client.container
    c.evals.save_run({"id": "run1", "dataset_name": "d", "created_at": "2024-01-01T00:00:00Z"})
    # analyses only: papers stay, history goes (including their ingestion run)
    out = client.post("/api/workspace/reset", json={"documents": False, "analyses": True}).json()
    assert out["documents_deleted"] == 0 and out["analyses_deleted"] == 1
    assert client.get(f"/api/analysis/{chat_id}").status_code == 404
    assert client.get(f"/api/documents/{doc['id']}").status_code == 200
    assert len(c.evals.list_runs()) == 1  # evaluation data is kept unless asked for
    out = client.post("/api/workspace/reset", json={"documents": False, "analyses": False, "evaluation": True}).json()
    assert out == {"documents_deleted": 0, "analyses_deleted": 0, "evaluation_runs_deleted": 1}
    assert c.evals.list_runs() == []


def test_reset_stops_running_jobs_first(client, pdfs, fake_llm):
    doc = upload_and_wait(client, pdfs["plant"])
    aid = client.post("/api/research/chat", json={"query": "What accuracy does PlantLite achieve?", "document_ids": [doc["id"]]}).json()["analysis_id"]
    t0 = time.time()
    out = client.post("/api/workspace/reset", json={}).json()
    assert out["documents_deleted"] == 1 and time.time() - t0 < 20
    assert client.get(f"/api/analysis/{aid}").status_code == 404
    assert not client.container.jobs.is_active(aid)
