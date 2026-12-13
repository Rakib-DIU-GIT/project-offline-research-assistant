"""Evaluation: hand-computed metrics, relevance rules, runner, aggregation, export, ratings."""

from __future__ import annotations

import csv
import io
import json

import pytest

from app.evaluation import metrics as M
from app.evaluation.export import run_to_csv
from tests.conftest import wait_job

# ------------------------------------------------------------------ pure metrics (hand-computed expected values)


def test_precision_at_k_hand_computed():
    rel = [False, True, False, True, False]
    assert M.precision_at_k(rel, 1) == 0.0
    assert M.precision_at_k(rel, 3) == pytest.approx(1 / 3)
    assert M.precision_at_k(rel, 5) == pytest.approx(2 / 5)
    assert M.precision_at_k([True, True], 4) == 0.5  # fewer results than k: k is still the denominator


def test_recall_at_k_hand_computed():
    # two gold entries: first found at rank 2, second at rank 4
    entries = [[False, True, False, False, False], [False, False, False, True, False]]
    assert M.recall_at_k(entries, 1) == 0.0
    assert M.recall_at_k(entries, 3) == 0.5
    assert M.recall_at_k(entries, 5) == 1.0
    with pytest.raises(ValueError):
        M.recall_at_k([], 3)


def test_reciprocal_rank_hand_computed():
    assert M.reciprocal_rank([False, True, False]) == 0.5
    assert M.reciprocal_rank([True]) == 1.0
    assert M.reciprocal_rank([False, False, False, True]) == 0.25
    assert M.reciprocal_rank([False, False]) == 0.0
    assert M.reciprocal_rank([]) == 0.0
    assert M.mean([1.0, 0.5, 0.0]) == 0.5 and M.mean([]) is None  # no data -> None, never a default number


def test_topic_coverage():
    assert M.topic_coverage(["accuracy", "Latency", "ROUGE"], "The accuracy and latency were measured") == pytest.approx(2 / 3)


def test_relevance_rules_pages_and_contains():
    chunk = {"document_id": "d1", "page_start": 2, "page_end": 3, "text": "The Dataset contains 54,000 images."}
    docs = {"d1"}
    assert M.chunk_matches_entry(chunk, docs, None, None)
    assert M.chunk_matches_entry(chunk, docs, [3, 9], None)  # overlaps page range
    assert not M.chunk_matches_entry(chunk, docs, [1, 4], None)
    assert M.chunk_matches_entry(chunk, docs, None, ["54,000", "nothing"])  # any phrase
    assert M.chunk_matches_entry(chunk, docs, None, ["dataset CONTAINS"])  # case-insensitive
    assert not M.chunk_matches_entry(chunk, docs, None, ["absent"])
    assert not M.chunk_matches_entry(chunk, {"other"}, None, None)
    assert not M.chunk_matches_entry(chunk, docs, [3], ["absent"])  # pages AND contains


def test_document_resolution_by_filename_title_or_sha():
    docs = [{"id": "a", "filename": "Plant.pdf", "title": "Lightweight Networks", "content_hash": "ab" * 32},
            {"id": "b", "filename": "legal.pdf", "title": "Legal Summaries", "content_hash": "cd" * 32}]
    assert M.resolve_documents("plant.PDF", docs) == ["a"]
    assert M.resolve_documents("legal summaries", docs) == ["b"]
    assert M.resolve_documents("cd" * 32, docs) == ["b"] and M.resolve_documents("cdcdcdcdcdcd", docs) == ["b"]
    assert M.resolve_documents("unknown.pdf", docs) == []


# ------------------------------------------------------------------ runner / API

pytestmark_slow = pytest.mark.slow

DATASET = {
    "name": "unit-test-set",
    "questions": [
        {"id": "q1", "question": "What dataset was used to train and evaluate PlantLite?",
         "relevant": [{"document": "plant.pdf", "contains": ["PlantVillage"]}], "expected_topics": ["PlantVillage", "38 disease classes"]},
        {"id": "q2", "question": "Which dataset of United States Congressional bills was used for summarization?",
         "relevant": [{"document": "legal.pdf", "contains": ["BillSum"]}]},
        {"id": "q3", "question": "Question about a paper that is not uploaded",
         "relevant": [{"document": "missing-paper.pdf"}]},
        {"id": "q4", "question": "What are the limitations of the plant disease model?",
         "relevant": [{"document": "plant.pdf", "contains": ["laboratory"]}, {"document": "plant.pdf", "contains": ["cluttered backgrounds"]}]},
    ],
}


@pytest.mark.slow
def test_retrieval_only_run(corpus):
    r = corpus.post("/api/evaluation/run", json={"dataset": DATASET, "k_values": [1, 3, 5]})
    assert r.status_code == 202
    a = wait_job(corpus, r.json()["analysis_id"])
    assert a["status"] == "completed", a["error"]
    assert [s["id"] for s in a["stages"]] == ["retrieval", "generation", "validation", "completed"]
    assert next(s for s in a["stages"] if s["id"] == "generation")["status"] == "skipped"
    run = a["result"]
    assert run["id"] == a["id"] and run["dataset_name"] == "unit-test-set" and run["k_values"] == [1, 3, 5] and run["run_generation"] is False
    m = run["metrics"]
    pq = {q["id"]: q for q in run["per_question"]}
    assert pq["q3"]["status"] == "skipped" and any("missing-paper.pdf" in w for w in run["warnings"])
    # metrics are macro means of the per-question values over evaluated questions (q1, q2, q4)
    for k in ("1", "3", "5"):
        vals = [pq[i]["precision_at_k"][k] for i in ("q1", "q2", "q4")]
        assert m["precision_at_k"][k] == pytest.approx(sum(vals) / 3)
        rvals = [pq[i]["recall_at_k"][k] for i in ("q1", "q2", "q4")]
        assert m["recall_at_k"][k] == pytest.approx(sum(rvals) / 3)
    assert m["mrr"] == pytest.approx(sum(pq[i]["reciprocal_rank"] for i in ("q1", "q2", "q4")) / 3)
    assert pq["q2"]["reciprocal_rank"] == 1.0 and pq["q1"]["reciprocal_rank"] >= 0.2  # BillSum passage ranks 1st; PlantVillage within top 5
    r4 = pq["q4"]["recall_at_k"]  # 2 gold entries -> multiples of 0.5, non-decreasing in k
    assert r4["1"] <= r4["3"] <= r4["5"] and all(v in (0.0, 0.5, 1.0) for v in r4.values()) and r4["5"] >= 0.5
    # per-question precision is recomputable from the ranked, flagged list
    for qid in ("q1", "q2", "q4"):
        flags = [x["relevant"] for x in pq[qid]["retrieved"]]
        assert pq[qid]["precision_at_k"]["3"] == pytest.approx(sum(flags[:3]) / 3)
    # no generation -> generation-based metrics are null, not zero
    assert m["answer_faithfulness"] is None and m["citation_accuracy"] is None and m["mean_generation_ms"] is None
    assert m["mean_retrieval_ms"] > 0
    assert m["source_coverage"] is not None  # retrieval-based coverage of gold docs
    assert m["topic_coverage"] is not None and pq["q1"]["topic_coverage_basis"] == "retrieved_context"
    assert run["config"]["embedding_model"] and run["config"]["llm_model"] is None


@pytest.mark.slow
def test_run_with_generation_uses_pipeline_and_fills_generation_metrics(corpus):
    corpus.llm.calls.clear()
    ds = {"name": "gen-set", "questions": [DATASET["questions"][0], DATASET["questions"][1]]}
    r = corpus.post("/api/evaluation/run", json={"dataset": ds, "k_values": [1, 3], "run_generation": True})
    a = wait_job(corpus, r.json()["analysis_id"])
    assert a["status"] == "completed", a["error"]
    m = a["result"]["metrics"]
    assert m["answer_faithfulness"] is not None and 0 <= m["answer_faithfulness"] <= 1
    assert m["citation_accuracy"] is not None and m["mean_generation_ms"] is not None
    assert m["source_coverage"] is not None and m["topic_coverage"] is not None
    pq = {q["id"]: q for q in a["result"]["per_question"]}
    assert pq["q1"]["answer"] and pq["q1"]["topic_coverage_basis"] == "answer"
    assert len(corpus.llm.calls) == 2
    assert a["result"]["config"]["llm_model"] == "fake-llm-for-tests"
    # events carry the question id as label
    with corpus.stream("GET", f"/api/analysis/{a['id']}/events") as resp:
        evs = [json.loads(x[5:]) for x in resp.iter_lines() if x.startswith("data:")]
    labels = [e["data"].get("label") for e in evs if e["type"] == "stage.progress"]
    assert "q1" in labels and "q2" in labels


@pytest.mark.slow
def test_gold_less_question_yields_null_ir_metrics(corpus):
    ds = {"name": "no-gold", "questions": [{"id": "x", "question": "What is the architecture of PlantLite?"}]}
    a = wait_job(corpus, corpus.post("/api/evaluation/run", json={"dataset": ds}).json()["analysis_id"])
    m = a["result"]["metrics"]
    assert m["mrr"] is None and m["precision_at_k"] == {} and m["recall_at_k"] == {}
    assert m["mean_retrieval_ms"] is not None
    assert any("no gold" in w for w in a["result"]["warnings"])


@pytest.mark.slow
def test_results_list_get_export_and_aggregate(corpus):
    a = wait_job(corpus, corpus.post("/api/evaluation/run", json={"dataset": DATASET, "k_values": [1, 3]}).json()["analysis_id"])
    rid = a["id"]
    listing = corpus.get("/api/evaluation/results").json()
    assert any(x["id"] == rid and x["metrics"]["mrr"] is not None for x in listing)
    assert corpus.get(f"/api/evaluation/results/{rid}").json()["id"] == rid
    j = corpus.get(f"/api/evaluation/results/{rid}/export?format=json")
    assert j.headers["content-disposition"].startswith("attachment") and json.loads(j.text)["id"] == rid
    c = corpus.get(f"/api/evaluation/results/{rid}/export?format=csv")
    assert c.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(c.text)))
    assert rows[0][:3] == ["question_id", "status", "precision@1"] and rows[-1][0] == "MEAN"
    assert len(rows) == 1 + len(DATASET["questions"]) + 1
    assert corpus.get(f"/api/evaluation/results/{rid}/export?format=xml").status_code == 422
    assert run_to_csv(a["result"]).startswith("question_id")
    agg = corpus.get("/api/evaluation/results/aggregate").json()
    assert set(agg) == {"literature_review", "research_gaps", "ingestion", "query_latency"}
    assert agg["ingestion"]["n"] >= 2 and agg["ingestion"]["mean_ms"] > 0


@pytest.mark.slow
def test_ratings_validation_and_aggregation(corpus):
    ids = [d["id"] for d in corpus.docs.values()]
    lit = wait_job(corpus, corpus.post("/api/literature-review/generate", json={"document_ids": ids}).json()["analysis_id"])
    chat = wait_job(corpus, corpus.post("/api/research/chat", json={"query": "What dataset was used for PlantLite?", "document_ids": ids[:1]}).json()["analysis_id"])
    assert corpus.post("/api/evaluation/ratings", json={"analysis_id": chat["id"], "score": 4}).status_code == 422  # wrong kind
    assert corpus.post("/api/evaluation/ratings", json={"analysis_id": lit["id"], "score": 6}).status_code == 422
    assert corpus.post("/api/evaluation/ratings", json={"analysis_id": "nope", "score": 3}).status_code == 404
    r = corpus.post("/api/evaluation/ratings", json={"analysis_id": lit["id"], "score": 4, "notes": "decent"})
    assert r.status_code == 200 and r.json()["score"] == 4 and r.json()["kind"] == "literature_review"
    corpus.post("/api/evaluation/ratings", json={"analysis_id": lit["id"], "score": 2})  # re-rating replaces
    gaps = wait_job(corpus, corpus.post("/api/research-gaps/analyze", json={"document_ids": ids}).json()["analysis_id"])
    corpus.post("/api/evaluation/ratings", json={"analysis_id": gaps["id"], "score": 5})
    assert len([x for x in corpus.get("/api/evaluation/ratings").json() if x["analysis_id"] in (lit["id"], gaps["id"])]) == 2
    agg = corpus.get("/api/evaluation/results/aggregate").json()
    assert agg["research_gaps"]["n"] >= 1 and agg["literature_review"]["n"] >= 1
    assert agg["query_latency"]["n"] >= 3 and agg["query_latency"]["mean_ms"] > 0


def test_evaluation_without_documents_is_rejected(client):
    r = client.post("/api/evaluation/run", json={"dataset": DATASET})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert client.post("/api/evaluation/run", json={"dataset": {"name": "x", "questions": []}}).status_code == 422
    agg = client.get("/api/evaluation/results/aggregate").json()
    assert agg == {"literature_review": None, "research_gaps": None, "ingestion": None, "query_latency": None}
