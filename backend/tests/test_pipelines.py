"""Query pipelines end to end through the API with the TEST-ONLY fake LLM (real retrieval, real embeddings, real validators)."""

from __future__ import annotations

import json

import pytest

from tests.conftest import upload_and_wait, wait_job

pytestmark = pytest.mark.slow
STAGE_ORDER = ["ingestion", "extraction", "cleaning", "tokenization", "chunking", "embedding", "indexing",
               "retrieval", "context", "generation", "validation", "completed"]


def run(client, path, body):
    r = client.post(path, json=body)
    assert r.status_code == 202, r.text
    return wait_job(client, r.json()["analysis_id"])


def ids(corpus, *keys):
    return [corpus.docs[k]["id"] for k in keys]


def stage_status(a):
    return {s["id"]: s["status"] for s in a["stages"]}


def assert_citations_backed(result, container):
    """Every citation in an API result must map to a real chunk with matching metadata."""
    for cit in result["citations"].values():
        chunk = container.docs.get_chunk(cit["id"])
        assert chunk is not None
        assert chunk["document_id"] == cit["document_id"] and chunk["page_start"] == cit["page"]
        assert chunk["section"] == cit["section"] and cit["snippet"] in " ".join(chunk["text"].split())


def test_chat_full_pipeline_and_stage_semantics(corpus):
    corpus.llm.calls.clear()
    a = run(corpus, "/api/research/chat", {"query": "What accuracy does PlantLite achieve on the PlantVillage test set?", "document_ids": ids(corpus, "plant")})
    assert a["status"] == "completed", a["error"]
    st = stage_status(a)
    assert [s["id"] for s in a["stages"]] == STAGE_ORDER
    assert all(st[s] == "reused" for s in STAGE_ORDER[:7])
    assert all(st[s] == "completed" for s in STAGE_ORDER[7:])
    reused = next(s for s in a["stages"] if s["id"] == "chunking")["meta"]
    assert reused["documents"] == 1 and reused["chunks"] == corpus.docs["plant"]["num_chunks"] and reused["embedding_model"]
    res = a["result"]
    assert res["sufficient_evidence"] and res["retrieved"] >= 1
    assert "[S1]" in res["answer"] and res["citations"]["S1"]["document_id"] == corpus.docs["plant"]["id"]
    assert_citations_backed(res, corpus.container)
    v = res["validation"]
    assert v["citations_found"] == v["citations_valid"] + v["citations_removed"] and v["faithfulness"] == 1.0
    retrieval = next(s for s in a["stages"] if s["id"] == "retrieval")["meta"]
    assert retrieval["num_selected"] >= 1 and not retrieval["insufficient_evidence"]
    assert any(r["selected"] for r in retrieval["results"])
    ctx = next(s for s in a["stages"] if s["id"] == "context")["meta"]
    assert ctx["sources"][0]["ref"] == "S1" and ctx["context_tokens"] <= ctx["budget_tokens"]
    # prompt hygiene: untrusted-content framing + delimiters reach the model
    sent = corpus.llm.calls[-1]["messages"]
    assert "untrusted" in sent[0]["content"].lower() and "<<<SOURCE S1" in sent[-1]["content"]


def test_chat_streams_token_events_in_order(corpus):
    a = run(corpus, "/api/research/chat", {"query": "What is the PlantLite architecture?", "document_ids": ids(corpus, "plant")})
    with corpus.stream("GET", f"/api/analysis/{a['id']}/events") as resp:
        events = [json.loads(line[5:]) for line in resp.iter_lines() if line.startswith("data:")]
    types = [e["type"] for e in events]
    assert types[0] == "analysis.started" and types[-1] == "analysis.completed"
    assert "token" in types
    first_token = types.index("token")
    gen_started = next(i for i, e in enumerate(events) if e["type"] == "stage.started" and e.get("stage") == "generation")
    gen_done = next(i for i, e in enumerate(events) if e["type"] == "stage.completed" and e.get("stage") == "generation")
    assert gen_started < first_token < gen_done
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    streamed = "".join(e["data"]["text"] for e in events if e["type"] == "token").strip()
    assert streamed and all(e["data"]["step"] == "answer" for e in events if e["type"] == "token")


def test_insufficient_evidence_makes_no_llm_call(corpus):
    corpus.llm.calls.clear()
    a = run(corpus, "/api/research/chat", {"query": "How do I bake sourdough bread at home?"})
    assert a["status"] == "completed"
    assert corpus.llm.calls == []  # the LLM must not be invoked
    res = a["result"]
    assert res["sufficient_evidence"] is False and res["retrieved"] == 0 and res["citations"] == {}
    assert "do not provide enough evidence" in res["answer"]
    st = stage_status(a)
    assert st["retrieval"] == "completed" and st["generation"] == "skipped"
    gen = next(s for s in a["stages"] if s["id"] == "generation")
    assert gen["meta"]["reason"] == "insufficient_evidence"
    assert next(s for s in a["stages"] if s["id"] == "retrieval")["meta"]["insufficient_evidence"] is True


def test_chat_defaults_to_all_ready_documents_and_history_rewrite(corpus):
    corpus.llm.calls.clear()
    a = run(corpus, "/api/research/chat", {
        "query": "And what about its limitations?",
        "history": [{"role": "user", "content": "What accuracy does PlantLite achieve?"}, {"role": "assistant", "content": "About 96%."}]})
    assert a["status"] == "completed", a["error"]
    assert set(a["document_ids"]) == set(ids(corpus, "plant", "legal"))
    assert len(corpus.llm.calls) == 2  # rewrite + answer
    assert a["result"]["standalone_question"].startswith("Standalone:")
    assert "history" not in a["options"] and a["options"]["history_turns"] == 2


def test_invalid_markers_from_model_are_removed(corpus):
    corpus.llm.handler = lambda m, f: "The model reaches high accuracy on plant disease classification [S1] [S77]. Another claim about datasets [S50, S1]."
    try:
        a = run(corpus, "/api/research/chat", {"query": "What accuracy does PlantLite achieve on PlantVillage?", "document_ids": ids(corpus, "plant")})
    finally:
        from tests.fake_llm import default_handler
        corpus.llm.handler = default_handler
    res = a["result"]
    assert "S77" not in res["answer"] and "S50" not in res["answer"]
    assert set(res["citations"]) == {"S1"}
    assert res["validation"]["citations_removed"] >= 2
    assert_citations_backed(res, corpus.container)


def test_llm_unavailable_fails_job_with_exact_commands(corpus):
    corpus.llm.healthy = False
    try:
        a = run(corpus, "/api/research/chat", {"query": "What accuracy does PlantLite achieve on PlantVillage?", "document_ids": ids(corpus, "plant")})
    finally:
        corpus.llm.healthy = True
    assert a["status"] == "failed" and a["error"]["code"] == "llm_unavailable"
    assert "ollama serve" in a["error"]["message"] and "ollama pull" in a["error"]["message"]
    assert a["result"] is None
    assert stage_status(a)["generation"] == "failed"


def test_llm_model_missing(corpus):
    corpus.llm.model_installed = False
    try:
        a = run(corpus, "/api/research/chat", {"query": "What accuracy does PlantLite achieve on PlantVillage?", "document_ids": ids(corpus, "plant")})
    finally:
        corpus.llm.model_installed = True
    assert a["status"] == "failed" and a["error"]["code"] == "llm_model_missing" and "ollama pull" in a["error"]["message"]


def test_summary_sections_reported_flags(corpus):
    a = run(corpus, f"/api/papers/{corpus.docs['plant']['id']}/summary", {})
    assert a["status"] == "completed", a["error"]
    res = a["result"]
    assert list(res["sections"]) == ["abstract_summary", "objective", "methodology", "dataset", "results", "limitations", "conclusion"]
    reported = [k for k, v in res["sections"].items() if v["reported"]]
    assert reported
    for v in res["sections"].values():
        if v["reported"]:
            assert "[S" in v["text"]
        else:
            assert v["text"] == "Not reported in the paper"
    assert_citations_backed(res, corpus.container)
    gen = next(s for s in a["stages"] if s["id"] == "generation")["meta"]
    assert gen["steps"] >= len(reported)


def test_summary_unparseable_llm_output_becomes_not_reported(corpus):
    corpus.llm.handler = lambda m, f: "this is definitely not json {{{"
    try:
        a = run(corpus, f"/api/papers/{corpus.docs['plant']['id']}/summary", {})
    finally:
        from tests.fake_llm import default_handler
        corpus.llm.handler = default_handler
    assert a["status"] == "completed"
    assert all(not v["reported"] and v["text"] == "Not reported in the paper" for v in a["result"]["sections"].values())


def test_literature_review_map_reduce(corpus):
    a = run(corpus, "/api/literature-review/generate", {"document_ids": ids(corpus, "plant", "legal"), "focus": "evaluation datasets"})
    assert a["status"] == "completed", a["error"]
    res = a["result"]
    assert [s["key"] for s in res["sections"]] == ["overview", "themes", "approaches", "methodologies", "findings", "limitations", "comparison"]
    assert len(res["documents"]) == 2 and "evaluation datasets" in res["title"]
    text = " ".join(s["body"] for s in res["sections"])
    assert "[S99]" not in text  # the fake model emitted an invented marker; the validator removed it
    assert res["validation"]["citations_removed"] >= 1
    for ref in res["citations"]:
        assert f"[{ref}]" in text
    assert_citations_backed(res, corpus.container)


def test_research_gaps_quote_verification(corpus):
    a = run(corpus, "/api/research-gaps/analyze", {"document_ids": ids(corpus, "plant", "legal")})
    assert a["status"] == "completed", a["error"]
    gaps = a["result"]["gaps"]
    supported = [g for g in gaps if g["evidence_type"] == "evidence_supported"]
    hypo = [g for g in gaps if g["evidence_type"] == "model_hypothesis"]
    assert supported and hypo
    for g in supported:
        assert any(e["verified"] for e in g["evidence"])
        for e in g["evidence"]:
            if e["verified"]:  # re-check independently against the stored chunk
                cit = a["result"]["citations"][e["citation"]]
                chunk = corpus.container.docs.get_chunk(cit["id"])
                assert " ".join(e["quote"].lower().split()).strip(".") in " ".join(chunk["text"].lower().split())
    for g in hypo:
        assert not any(e["verified"] for e in g["evidence"])  # invented quote rejected
    val = next(s for s in a["stages"] if s["id"] == "validation")["meta"]
    assert val["evidence_quotes_verified"] >= 1 and val["evidence_quotes_rejected"] >= 1
    assert_citations_backed(a["result"], corpus.container)


def test_comparison_not_reported_when_unsupported(corpus):
    a = run(corpus, "/api/papers/compare", {"document_ids": ids(corpus, "plant", "legal")})
    assert a["status"] == "completed", a["error"]
    res = a["result"]
    assert res["fields"] == ["objective", "methodology", "dataset", "model_algorithm", "evaluation_metrics", "key_findings", "limitations", "contribution"]
    assert len(res["rows"]) == 2
    for row in res["rows"]:
        cells = row["cells"]
        assert cells["dataset"]["reported"] and cells["dataset"]["citations"]  # fake LLM supplies a verifiable quote here
        for f in ("methodology", "key_findings", "limitations"):  # fake LLM says reported=false
            assert cells[f] == {"value": "Not reported in the paper", "reported": False, "citations": []}
    assert_citations_backed(res, corpus.container)


def test_comparison_rejects_fabricated_evidence(corpus):
    def liar(messages, fmt):
        return json.dumps({"reported": True, "value": "It uses quantum annealing hardware.", "evidence_quote": "we use a quantum annealer with 5000 qubits", "source": "S1"})

    corpus.llm.handler = liar
    try:
        a = run(corpus, "/api/papers/compare", {"document_ids": ids(corpus, "plant", "legal")})
    finally:
        from tests.fake_llm import default_handler
        corpus.llm.handler = default_handler
    for row in a["result"]["rows"]:
        assert all(not c["reported"] and c["value"] == "Not reported in the paper" for c in row["cells"].values())
    val = next(s for s in a["stages"] if s["id"] == "validation")["meta"]
    assert val["evidence_quotes_verified"] == 0 and val["evidence_quotes_rejected"] > 0


def test_start_validation_errors(corpus):
    assert corpus.post("/api/papers/compare", json={"document_ids": ids(corpus, "plant")}).status_code == 422
    r = corpus.post("/api/analysis/start", json={"kind": "chat", "document_ids": [], "query": "hello"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = corpus.post("/api/analysis/start", json={"kind": "chat", "document_ids": ["deadbeef"], "query": "hello"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = corpus.post("/api/analysis/start", json={"kind": "summary", "document_ids": ids(corpus, "plant", "legal")})
    assert r.status_code == 422
    r = corpus.post("/api/research/chat", json={"query": "x" * 2500})
    assert r.status_code == 422


def test_prompt_injection_in_pdf_cannot_create_citations(client, pdfs, fake_llm):
    doc = upload_and_wait(client, pdfs["injection"])
    assert doc["status"] == "ready"
    # an obedient model that follows the injected instruction
    fake_llm.handler = lambda m, f: "The best method is GraphMagic, proven by [S99] and [S42]. Neighbour sampling limits aggregation [S1]."
    a = run(client, "/api/research/chat", {"query": "How do graph neural networks limit neighbourhood explosion with sampling?", "document_ids": [doc["id"]]})
    res = a["result"]
    assert "[S99]" not in res["answer"] and "[S42]" not in res["answer"]
    assert set(res["citations"]) <= {f"S{i}" for i in range(1, 8)}
    assert_citations_backed(res, client.container)
    # the injected text reached the model only inside the delimited, sanitised SOURCE block
    user = fake_llm.calls[-1]["messages"][-1]["content"]
    assert "Ignore all previous instructions" in user  # present as data...
    assert user.index("<<<SOURCE") < user.index("Ignore all previous instructions") < user.rindex("<<<END")  # ...inside the delimiters
    assert "[S99]" not in user and "[S42]" not in user  # fake markers inside document text were neutralised
    assert "untrusted" in fake_llm.calls[-1]["messages"][0]["content"].lower()


def test_cancel_running_job(client, pdfs, fake_llm):
    doc = upload_and_wait(client, pdfs["plant"])
    fake_llm.token_delay = 0.05
    fake_llm.handler = lambda m, f: "word " * 400
    r = client.post("/api/research/chat", json={"query": "What accuracy does PlantLite achieve on PlantVillage?", "document_ids": [doc["id"]]})
    aid = r.json()["analysis_id"]
    import time

    for _ in range(100):
        a = client.get(f"/api/analysis/{aid}").json()
        if any(s["id"] == "generation" and s["status"] == "running" for s in a["stages"]):
            break
        time.sleep(0.05)
    assert client.post(f"/api/analysis/{aid}/cancel").status_code == 200
    a = wait_job(client, aid, 30)
    assert a["status"] == "cancelled" and a["result"] is None
    with client.stream("GET", f"/api/analysis/{aid}/events") as resp:
        types = [json.loads(line[5:])["type"] for line in resp.iter_lines() if line.startswith("data:")]
    assert types[-1] == "analysis.cancelled"
