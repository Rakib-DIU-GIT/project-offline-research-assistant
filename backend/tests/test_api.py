"""HTTP API: upload validation, document lifecycle, errors, files, reprocess/delete consistency, restart recovery."""

from __future__ import annotations

import json
import time

import pytest
from fastapi.testclient import TestClient

from app.core.deps import Container
from app.main import create_app
from tests.conftest import make_settings, upload, upload_and_wait, wait_doc, wait_job
from tests.fake_llm import FakeLLMForTests

pytestmark = pytest.mark.slow


def test_health_and_system_status(client, tmp_path):
    assert client.get("/api/health").json() == {"status": "ok"}
    st = client.get("/api/system/status").json()
    assert st["offline_mode"] is True
    assert st["embedding"]["available"] and st["embedding"]["model"] == "BAAI/bge-small-en-v1.5"
    assert st["llm"]["provider"] == "ollama" and st["llm"]["reachable"] is True
    assert st["ocr"] == {"enabled": False, "available": False, "engine": "tesseract", "languages": "eng"}
    assert st["index"] == {"vectors": 0, "documents_ready": 0, "documents_total": 0}
    assert set(st["config"]) == {"chunk_size", "chunk_overlap", "top_k", "min_score", "max_upload_mb", "max_context_tokens"}
    assert str(tmp_path) not in json.dumps(st)  # no filesystem paths in responses


def test_upload_valid_pdf_full_lifecycle(client, pdfs):
    r = upload(client, pdfs["plant"])
    assert r.status_code == 202
    item = r.json()["results"][0]
    assert item["outcome"] == "accepted" and item["error"] is None
    doc = item["document"]
    assert doc["status"] == "queued" and doc["filename"] == "plant.pdf" and len(doc["content_hash"]) == 64 and doc["ingest_job_id"]
    done = wait_doc(client, doc["id"])
    assert done["status"] == "ready" and done["error"] is None
    assert done["title"].startswith("Lightweight") and done["authors"][0] == "Anika Rahman" and done["year"] == 2023
    assert done["page_count"] == 3 and done["num_chunks"] > 5 and done["num_tokens"] > 500 and done["num_references"] == 4
    assert done["abstract"].startswith("Early detection") and done["keywords"][0] == "plant disease detection"
    assert done["keywords_source"] == "explicit" and done["used_ocr"] is False
    assert done["processing_ms"] > 0 and done["processed_at"]
    detail = client.get(f"/api/documents/{doc['id']}").json()
    assert [s["name"] for s in detail["sections"]][:3] == ["Unknown", "Abstract", "Introduction"]
    assert sum(s["num_chunks"] for s in detail["sections"]) == detail["num_chunks"]
    assert len(detail["references"]) == 4
    assert client.get("/api/system/status").json()["index"]["vectors"] == done["num_chunks"]
    # ingest job: all 8 stages completed, events persisted
    job = client.get(f"/api/analysis/{doc['ingest_job_id']}").json()
    assert job["kind"] == "ingest" and job["status"] == "completed" and job["result"]["id"] == doc["id"]
    assert [s["id"] for s in job["stages"]] == ["ingestion", "extraction", "cleaning", "tokenization", "chunking", "embedding", "indexing", "completed"]
    assert all(s["status"] == "completed" for s in job["stages"])
    meta = {s["id"]: s["meta"] for s in job["stages"]}
    assert set(meta["extraction"]) >= {"pages", "characters", "words", "used_ocr", "ocr_pages", "title", "authors", "year", "keywords", "abstract_found", "references_found", "text_preview"}
    assert set(meta["cleaning"]) >= {"chars_before", "chars_after", "headers_footers_removed", "hyphenations_fixed", "sample_before", "sample_after"}
    assert meta["tokenization"]["total_tokens"] == done["num_tokens"] and 0 < len(meta["tokenization"]["sample_tokens"]) <= 48
    assert set(meta["chunking"]) >= {"num_chunks", "chunk_size", "chunk_overlap", "avg_tokens", "preview"} and len(meta["chunking"]["preview"]) <= 5
    assert meta["embedding"]["dimension"] == 384 and len(meta["embedding"]["sample_vector"]) == 8 and meta["embedding"]["num_vectors"] == done["num_chunks"]
    assert meta["indexing"]["added"] == done["num_chunks"] and meta["indexing"]["total_vectors"] == done["num_chunks"]
    assert meta["completed"]["num_chunks"] == done["num_chunks"]
    lst = client.get("/api/documents").json()
    assert [d["id"] for d in lst] == [doc["id"]]
    assert client.get("/api/documents?status=failed").json() == []


def test_duplicate_upload_returns_existing_document(client, pdfs):
    first = upload_and_wait(client, pdfs["plant"])
    r = upload(client, pdfs["plant"], name="renamed copy.pdf")
    item = r.json()["results"][0]
    assert item["outcome"] == "duplicate" and item["document"]["id"] == first["id"]
    assert len(client.get("/api/documents").json()) == 1


def test_multi_file_upload_mixed_outcomes(client, pdfs):
    r = upload(client, pdfs["plant"], pdfs["txt"], pdfs["fake_pdf"], pdfs["zero"])
    out = [(i["filename"], i["outcome"], (i["error"] or {}).get("code")) for i in r.json()["results"]]
    assert out == [("plant.pdf", "accepted", None), ("notes.txt", "rejected", "invalid_file_type"),
                   ("fake.pdf", "rejected", "invalid_pdf_header"), ("zero.pdf", "rejected", "empty_file")]
    wait_doc(client, r.json()["results"][0]["document"]["id"])
    assert len(client.get("/api/documents").json()) == 1  # rejected files leave nothing behind


def test_oversize_upload_rejected_and_temp_cleaned(tmp_path, embedder):
    s = make_settings(tmp_path / "storage", max_upload_mb=1)
    c = Container(s, llm=FakeLLMForTests(), embedder=embedder)
    with TestClient(create_app(s, c)) as tc:
        big = tmp_path / "big.pdf"
        big.write_bytes(b"%PDF-1.4\n" + b"x" * (1024 * 1024 + 10))
        r = upload(tc, big)
        item = r.json()["results"][0]
        assert item["outcome"] == "rejected" and item["error"]["code"] == "file_too_large"
        assert list((tmp_path / "storage" / "tmp").iterdir()) == []
        assert list((tmp_path / "storage" / "pdfs").iterdir()) == []
        many = [("files", (f"a{i}.pdf", b"%PDF-1.4 x", "application/pdf")) for i in range(11)]
        r = tc.post("/api/documents/upload", files=many)
        assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
        assert tc.post("/api/documents/upload").json()["error"]["code"] == "validation_error"


def test_hostile_filename_is_sanitised_and_never_a_path(client, pdfs, tmp_path):
    r = upload(client, pdfs["plant"], name="../../../etc/pass\x00wd<script>.pdf")
    doc = r.json()["results"][0]["document"]
    assert "/" not in doc["filename"] and ".." not in doc["filename"] and "<" not in doc["filename"] and doc["filename"].endswith(".pdf")
    wait_doc(client, doc["id"])
    stored = list((tmp_path / "storage" / "pdfs").iterdir())
    assert [p.name for p in stored] == [f"{doc['id']}.pdf"]  # uuid name, inside storage/pdfs
    raw = json.dumps(client.get(f"/api/documents/{doc['id']}").json())
    assert str(tmp_path) not in raw and "stored_name" not in raw


@pytest.mark.parametrize("key,code", [
    ("corrupted", "corrupted_pdf"), ("encrypted", "encrypted_pdf"), ("empty", "no_extractable_text"), ("scanned", "ocr_unavailable"),
])
def test_deep_ingestion_failures_never_ready(client, pdfs, key, code):
    doc = upload_and_wait(client, pdfs[key])
    assert doc["status"] == "failed" and doc["error"]["code"] == code and doc["error"]["message"]
    assert doc["num_chunks"] == 0
    assert client.get("/api/system/status").json()["index"] == {"vectors": 0, "documents_ready": 0, "documents_total": 1}
    job = client.get(f"/api/analysis/{doc['ingest_job_id']}").json()
    assert job["status"] == "failed" and job["error"]["code"] == code
    assert any(s["status"] == "failed" for s in job["stages"])
    # failed documents can not be analysed
    r = client.post("/api/research/chat", json={"query": "anything", "document_ids": [doc["id"]]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "documents_not_ready"


def test_scanned_failure_message_explains_ocr(client, pdfs):
    doc = upload_and_wait(client, pdfs["scanned"])
    assert "OCR_ENABLED" in doc["error"]["message"]


def test_file_endpoint_inline_pdf_and_range(client, pdfs):
    doc = upload_and_wait(client, pdfs["plant"])
    r = client.get(f"/api/documents/{doc['id']}/file")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("inline") and r.content == pdfs["plant"].read_bytes()
    assert r.headers["x-content-type-options"] == "nosniff"
    part = client.get(f"/api/documents/{doc['id']}/file", headers={"Range": "bytes=0-9"})
    assert part.status_code == 206 and len(part.content) == 10 and part.content.startswith(b"%PDF-")
    assert part.headers["content-range"].startswith("bytes 0-9/")


def test_error_shapes(client):
    for path, status, code in [("/api/documents/nope", 404, "not_found"), ("/api/documents/nope/file", 404, "not_found"),
                               ("/api/analysis/nope", 404, "not_found"), ("/api/citations/999999", 404, "not_found"),
                               ("/api/evaluation/results/nope", 404, "not_found"), ("/api/does-not-exist", 404, "not_found"),
                               ("/api/analysis/nope/events", 404, "not_found")]:
        r = client.get(path)
        assert r.status_code == status and set(r.json()) == {"error"} and r.json()["error"]["code"] == code and r.json()["error"]["message"]
    r = client.get("/api/documents?status=bogus")
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error" and "errors" in r.json()["error"]["details"]
    assert client.delete("/api/documents/nope").status_code == 404
    r = client.put("/api/health")
    assert r.status_code == 405 and r.json()["error"]["code"] == "method_not_allowed"
    r = client.post("/api/research/chat", content="not json", headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_cors_restricted_to_configured_origin(client):
    ok = client.options("/api/documents", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    bad = client.options("/api/documents", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers


def test_citation_detail_endpoint(client, pdfs):
    doc = upload_and_wait(client, pdfs["plant"])
    chunk = client.container.docs.chunks_for_doc(doc["id"])[3]
    r = client.get(f"/api/citations/{chunk['id']}")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == chunk["id"] and body["document_id"] == doc["id"] and body["text"] == chunk["text"]
    assert body["page"] == chunk["page_start"] and body["file_url"] == f"/api/documents/{doc['id']}/file"
    assert set(body) == {"id", "document_id", "document_title", "authors", "year", "page", "page_end", "section", "text", "file_url"}


def test_reprocess_swaps_chunks_atomically_and_keeps_index_consistent(client, pdfs):
    doc = upload_and_wait(client, pdfs["plant"])
    c = client.container
    old_ids = c.docs.chunk_ids(doc["id"])
    r = client.post(f"/api/documents/{doc['id']}/reprocess")
    assert r.status_code == 202 and r.json()["status"] == "queued"
    done = wait_doc(client, doc["id"])
    # wait for the job to be fully finished
    wait_job(client, done["ingest_job_id"])
    time.sleep(0.2)
    new_ids = c.docs.chunk_ids(doc["id"])
    assert done["status"] == "ready" and len(new_ids) == len(old_ids) and not set(new_ids) & set(old_ids)
    assert set(c.store.ids().tolist()) == set(new_ids) and c.store.size == len(new_ids)
    assert c.docs.count_chunks() == len(new_ids)
    assert client.get(f"/api/citations/{old_ids[0]}").status_code == 404


def test_reprocess_of_failed_missing_and_active_docs(client, pdfs):
    assert client.post("/api/documents/nope/reprocess").status_code == 404
    doc = upload_and_wait(client, pdfs["encrypted"])
    r = client.post(f"/api/documents/{doc['id']}/reprocess")
    assert r.status_code == 202
    again = wait_doc(client, doc["id"])
    assert again["status"] == "failed" and again["error"]["code"] == "encrypted_pdf"


def test_delete_removes_everything(client, pdfs, tmp_path):
    a = upload_and_wait(client, pdfs["plant"])
    b = upload_and_wait(client, pdfs["legal"])
    c = client.container
    a_ids = c.docs.chunk_ids(a["id"])
    b_ids = set(c.docs.chunk_ids(b["id"]))
    assert c.store.size == len(a_ids) + len(b_ids)
    r = client.delete(f"/api/documents/{a['id']}")
    assert r.status_code == 204 and r.content == b""
    assert client.get(f"/api/documents/{a['id']}").status_code == 404
    assert client.get(f"/api/documents/{a['id']}/file").status_code == 404
    assert not (tmp_path / "storage" / "pdfs" / f"{a['id']}.pdf").exists()
    assert (tmp_path / "storage" / "pdfs" / f"{b['id']}.pdf").exists()
    assert c.docs.chunk_ids(a["id"]) == [] and c.docs.get_vectors(a_ids) == {}
    assert set(c.store.ids().tolist()) == b_ids  # vectors of the deleted doc are gone, the other doc is untouched
    assert client.get(f"/api/analysis/{a['ingest_job_id']}").status_code == 404  # derived ingest data removed
    assert client.get(f"/api/analysis/{b['ingest_job_id']}").status_code == 200
    assert client.get(f"/api/citations/{a_ids[0]}").status_code == 404
    # persisted index file agrees with the DB
    from app.rag.vector_store import VectorStore

    reloaded = VectorStore(path=c.settings.index_dir / "faiss.index")
    assert reloaded.load_file() and set(reloaded.ids().tolist()) == b_ids
    # retrieval no longer finds the deleted paper
    chat = client.post("/api/research/chat", json={"query": "plant disease classification accuracy", "document_ids": [b["id"]]}).json()
    assert wait_job(client, chat["analysis_id"])["status"] == "completed"
    assert client.post("/api/research/chat", json={"query": "x", "document_ids": [a["id"]]}).status_code == 404


def test_delete_analysis_and_cancel_finished(client, pdfs):
    doc = upload_and_wait(client, pdfs["plant"])
    aid = client.post("/api/research/chat", json={"query": "What accuracy does PlantLite achieve?", "document_ids": [doc["id"]]}).json()["analysis_id"]
    wait_job(client, aid)
    assert client.post(f"/api/analysis/{aid}/cancel").json()["status"] == "completed"  # cancel of a finished job is a no-op
    assert client.delete(f"/api/analysis/{aid}").status_code == 204
    assert client.get(f"/api/analysis/{aid}").status_code == 404
    listing = client.get("/api/analysis?kind=chat&limit=5").json()
    assert all(a["kind"] == "chat" for a in listing)
    assert client.get("/api/analysis?kind=nonsense").status_code == 422


def test_restart_restores_index_and_recovers_interrupted_jobs(tmp_path, embedder, pdfs):
    s = make_settings(tmp_path / "storage")
    with TestClient(create_app(s, Container(s, llm=FakeLLMForTests(), embedder=embedder))) as tc:
        doc = upload_and_wait(tc, pdfs["plant"])
        n = doc["num_chunks"]
        # simulate a crash below: a job left "running" while the server dies
    from app.repositories.db import Database

    db = Database(s.db_path)
    with db.connect() as conn:
        conn.execute("INSERT INTO analyses (id, kind, status, document_ids, created_at, stages) VALUES ('deadjob','chat','running','[]','2024-01-01T00:00:00Z','[{\"id\":\"retrieval\",\"status\":\"running\"}]')")
    # (a) index file lost -> rebuilt from SQLite vectors
    (s.index_dir / "faiss.index").unlink()
    c2 = Container(s, llm=FakeLLMForTests(), embedder=embedder)
    with TestClient(create_app(s, c2)) as tc2:
        assert tc2.get("/api/system/status").json()["index"]["vectors"] == n
        a = tc2.get("/api/analysis/deadjob").json()
        assert a["status"] == "failed" and a["error"]["code"] == "interrupted"
        assert [st["status"] for st in a["stages"]] == ["failed"]
        with tc2.stream("GET", "/api/analysis/deadjob/events") as resp:  # SSE replay works for the recovered job
            evs = [json.loads(x[5:]) for x in resp.iter_lines() if x.startswith("data:")]
        assert evs[-1]["type"] == "analysis.failed" and evs[-1]["data"]["error"]["code"] == "interrupted"
        # search works against the restored index
        chat = tc2.post("/api/research/chat", json={"query": "What dataset was used for evaluation of plant disease classification?"}).json()
        res = wait_job(tc2, chat["analysis_id"])["result"]
        assert res["retrieved"] >= 1


def test_missing_embedding_model_fails_documents_with_instructions(tmp_path, pdfs):
    s = make_settings(tmp_path / "storage", embedding_model_path=tmp_path / "no-model-here")
    c = Container(s, llm=FakeLLMForTests())
    with TestClient(create_app(s, c)) as tc:
        doc = upload_and_wait(tc, pdfs["plant"])
        assert doc["status"] == "failed" and doc["error"]["code"] == "embedding_model_unavailable"
        assert "download_models.py" in doc["error"]["message"]
        st = tc.get("/api/system/status").json()
        assert st["embedding"]["available"] is False and st["embedding"]["error"]


def test_restart_requeues_document_interrupted_during_ingestion(tmp_path, embedder, pdfs):
    s = make_settings(tmp_path / "storage")
    with TestClient(create_app(s, Container(s, llm=FakeLLMForTests(), embedder=embedder))) as tc:
        doc = upload_and_wait(tc, pdfs["plant"])
        c = tc.app.state.container
        # simulate a crash in the middle of ingestion: document "processing", nothing indexed
        c.docs.delete_chunks(doc["id"])
        c.docs.update(doc["id"], status="processing", num_chunks=0)
    (s.index_dir / "faiss.index").unlink(missing_ok=True)
    with TestClient(create_app(s, Container(s, llm=FakeLLMForTests(), embedder=embedder))) as tc2:
        again = wait_doc(tc2, doc["id"])
        job = wait_job(tc2, again["ingest_job_id"])
        assert again["status"] == "ready" and again["num_chunks"] > 0 and job["status"] == "completed"
        assert tc2.get("/api/system/status").json()["index"]["vectors"] == again["num_chunks"]


def test_scanned_pdf_becomes_ready_when_ocr_engine_works(client, pdfs):
    from tests.test_nlp import StubOcrEngineForTests

    client.container.ocr = StubOcrEngineForTests()  # test-only stub; real Tesseract is covered by availability detection tests
    doc = upload_and_wait(client, pdfs["scanned"])
    assert doc["status"] == "ready" and doc["used_ocr"] is True and doc["num_chunks"] >= 1
    job = client.get(f"/api/analysis/{doc['ingest_job_id']}").json()
    ext = next(s for s in job["stages"] if s["id"] == "extraction")["meta"]
    assert ext["used_ocr"] is True and ext["ocr_pages"] == 1
