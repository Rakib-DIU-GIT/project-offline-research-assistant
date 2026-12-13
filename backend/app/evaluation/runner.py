"""Evaluation runner: retrieval metrics (P@K, R@K, MRR) and optional generation metrics on a user-supplied dataset."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from app.evaluation import metrics as M
from app.pipelines.chat import run_chat
from app.pipelines.query_env import QueryEnv
from app.rag.retriever import RetrievalRequest, Retriever
from app.schemas.requests import EvaluationRunRequest
from app.services.jobs import JobContext
from app.utils.files import utcnow_iso

if TYPE_CHECKING:
    from app.core.deps import Container


class _ProxyContext:
    """Lets run_chat execute per question without re-emitting job-level stage events:
    only progress events are forwarded, labelled with the question id."""

    def __init__(self, real: JobContext, stage_map: dict[str, str], label: str):
        self.real, self.label, self.stage_map = real, label, stage_map

    def check_cancelled(self) -> None:
        self.real.check_cancelled()

    def start_stage(self, *a, **k) -> None:
        self.real.check_cancelled()

    def complete_stage(self, *a, **k) -> None: ...

    def reuse_stage(self, *a, **k) -> None: ...

    def skip_stage(self, *a, **k) -> None: ...

    def token(self, *a, **k) -> None:
        self.real.check_cancelled()

    def progress(self, stage: str, current: int, total: int, label: str | None = None, **extra: Any) -> None:
        self.real.check_cancelled()


def run_evaluation(ctx: JobContext, c: Container, req: EvaluationRunRequest) -> dict[str, Any]:
    s = c.settings
    ks = sorted({k for k in req.k_values if k > 0})
    if not ks:
        ks = [1, 3, 5]
    max_k = max(ks)
    docs = c.docs.list("ready")
    retriever = Retriever(c.embedder, c.store, c.docs)
    doc_ids = [d["id"] for d in docs]
    warnings: list[str] = []
    per_question: list[dict[str, Any]] = []
    questions = req.dataset.questions
    total = len(questions)

    ctx.start_stage("retrieval")
    if not docs:
        warnings.append("No ready documents are uploaded; nothing could be evaluated.")

    p_acc: dict[int, list[float]] = {k: [] for k in ks}
    r_acc: dict[int, list[float]] = {k: [] for k in ks}
    rr_acc: list[float] = []
    ret_ms: list[float] = []
    gen_ms: list[float] = []
    faith: list[float] = []
    cit_acc: list[float] = []
    coverage: list[float] = []
    topics: list[float] = []

    gen_questions: list[tuple[dict[str, Any], Any, list[str] | None]] = []
    for i, q in enumerate(questions, start=1):
        ctx.check_cancelled()
        entry = {"id": q.id, "question": q.question, "status": "evaluated"}
        # resolve gold documents
        entries_docs: list[set[str]] = []
        missing = []
        for rel in q.relevant:
            ids = M.resolve_documents(rel.document, docs)
            if not ids:
                missing.append(rel.document)
            entries_docs.append(set(ids))
        if missing:
            entry.update(status="skipped", reason=f"document(s) not uploaded: {', '.join(missing)}")
            warnings.append(f"Question '{q.id}' skipped: document(s) not uploaded: {', '.join(missing)}")
            per_question.append(entry)
            ctx.progress("retrieval", i, total, q.id)
            continue

        t0 = time.perf_counter()
        res = retriever.search(RetrievalRequest(q.id, q.question, doc_ids, max_k, 0.0, mmr=False))
        ms = (time.perf_counter() - t0) * 1000
        ranked = res.hits[:max_k]  # raw ranking; no threshold / dedupe so the metrics measure retrieval quality only
        ret_ms.append(ms)
        entry["retrieval_ms"] = round(ms, 1)
        entry["retrieved"] = [
            {"rank": r, "chunk_id": h.chunk_id, "document_id": h.document_id, "page": h.chunk["page_start"],
             "section": h.chunk["section"], "score": round(h.score, 4)}
            for r, h in enumerate(ranked, start=1)
        ]
        gold_docs: set[str] = set().union(*entries_docs) if entries_docs else set()
        if q.relevant:
            per_entry = [[M.chunk_matches_entry(h.chunk, ed, rel.pages, rel.contains) for h in ranked]
                         for ed, rel in zip(entries_docs, q.relevant, strict=True)]
            relevance = [any(col) for col in zip(*per_entry, strict=True)] if ranked else []
            for r_item, rel_flag in zip(entry["retrieved"], relevance, strict=True):
                r_item["relevant"] = rel_flag
            entry["precision_at_k"] = {str(k): M.precision_at_k(relevance, k) for k in ks}
            entry["recall_at_k"] = {str(k): M.recall_at_k(per_entry, k) for k in ks}
            entry["reciprocal_rank"] = M.reciprocal_rank(relevance)
            for k in ks:
                p_acc[k].append(entry["precision_at_k"][str(k)])
                r_acc[k].append(entry["recall_at_k"][str(k)])
            rr_acc.append(entry["reciprocal_rank"])
        else:
            warnings.append(f"Question '{q.id}' has no gold 'relevant' entries: only latency/generation metrics are computed.")
        if gold_docs:
            entry["_gold_docs"] = sorted(gold_docs)
            if not req.run_generation:
                cov = len({h.document_id for h in ranked} & gold_docs) / len(gold_docs)
                entry["source_coverage"] = cov
                coverage.append(cov)
        if q.expected_topics and not req.run_generation:
            tc = M.topic_coverage(q.expected_topics, " ".join(h.chunk["text"] for h in ranked))
            entry["topic_coverage"], entry["topic_coverage_basis"] = tc, "retrieved_context"
            topics.append(tc)
        per_question.append(entry)
        if req.run_generation:
            gen_questions.append((entry, q, sorted(gold_docs) or None))
        ctx.progress("retrieval", i, total, q.id)
    ctx.complete_stage("retrieval", num_queries=total, evaluated=sum(1 for p in per_question if p["status"] == "evaluated"),
                       k_values=ks, mean_retrieval_ms=M.mean(ret_ms))

    # ---- generation-based metrics (real pipeline, real LLM) ----
    if req.run_generation:
        ctx.start_stage("generation")
        for j, (entry, q, gold) in enumerate(gen_questions, start=1):
            ctx.check_cancelled()
            proxy = _ProxyContext(ctx, {}, q.id)
            env = QueryEnv(proxy, c, doc_ids, {})  # type: ignore[arg-type]
            result = run_chat(env, q.question)
            entry["generation_ms"] = round(env.gen_seconds * 1000, 1)
            entry["answer"] = result["answer"]
            entry["sufficient_evidence"] = result["sufficient_evidence"]
            v = result["validation"]
            entry["faithfulness"] = v["faithfulness"]
            if v["faithfulness"] is not None:
                faith.append(v["faithfulness"])
            if env.gen_steps:
                gen_ms.append(entry["generation_ms"])
            # citation accuracy: valid marker AND cited chunk supports the sentence AND (gold) cited doc in gold set
            good = total_cits = 0
            for verdict in env.acc.grounding.verdicts:
                for ref in verdict.refs:
                    src = env.registry.get(ref)
                    if src is None or ref not in verdict.per_ref:
                        continue
                    total_cits += 1
                    in_gold = gold is None or src.document_id in gold
                    good += int(verdict.per_ref[ref] and in_gold)
            total_cits += v["citations_removed"]
            if total_cits:
                entry["citation_accuracy"] = good / total_cits
                cit_acc.append(entry["citation_accuracy"])
            cited_docs = {cm["document_id"] for cm in result["citations"].values()}
            if gold:
                cov = len(cited_docs & set(gold)) / len(gold)
                entry["source_coverage"] = cov
                coverage.append(cov)
            if q.expected_topics:
                tc = M.topic_coverage(q.expected_topics, result["answer"])
                entry["topic_coverage"], entry["topic_coverage_basis"] = tc, "answer"
                topics.append(tc)
            ctx.progress("generation", j, len(gen_questions), q.id)
        ctx.complete_stage("generation", questions=len(gen_questions), model=c.llm.model)
    else:
        ctx.skip_stage("generation", "run_generation_disabled")

    ctx.start_stage("validation")
    for e in per_question:
        e.pop("_gold_docs", None)
    metrics = {
        "precision_at_k": {str(k): M.mean(p_acc[k]) for k in ks if p_acc[k]},
        "recall_at_k": {str(k): M.mean(r_acc[k]) for k in ks if r_acc[k]},
        "mrr": M.mean(rr_acc),
        "answer_faithfulness": M.mean(faith),
        "citation_accuracy": M.mean(cit_acc),
        "source_coverage": M.mean(coverage),
        "mean_retrieval_ms": M.mean(ret_ms),
        "mean_generation_ms": M.mean(gen_ms),
        "topic_coverage": M.mean(topics),
    }
    ctx.complete_stage("validation", **{k: v for k, v in metrics.items() if not isinstance(v, dict)})
    run = {
        "id": ctx.analysis_id, "dataset_name": req.dataset.name, "created_at": utcnow_iso(), "k_values": ks,
        "run_generation": req.run_generation,
        "config": {
            "embedding_model": s.embedding_model, "chunk_size": s.chunk_size, "chunk_overlap": s.chunk_overlap, "top_k": s.top_k,
            "min_score": s.min_score, "llm_model": c.llm.model if req.run_generation else None,
            "num_documents": len(docs), "ir_retrieval": {"threshold": 0.0, "mmr": False, "near_duplicate_removal": False},
        },
        "metrics": metrics, "per_question": per_question, "warnings": warnings,
    }
    c.evals.save_run(run)
    return run
