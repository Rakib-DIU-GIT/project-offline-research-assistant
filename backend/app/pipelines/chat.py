"""Chat: standalone rewrite -> retrieval -> context -> streamed answer -> citation validation + grounding."""

from __future__ import annotations

from typing import Any

from app.pipelines.query_env import QueryEnv
from app.rag import prompts
from app.rag.retriever import RetrievalRequest

ZERO_REPORT = {"citations_found": 0, "citations_valid": 0, "citations_removed": 0,
               "sentences_checked": 0, "unsupported_sentences": 0, "faithfulness": None}


def run_chat(env: QueryEnv, query: str) -> dict[str, Any]:
    ctx, s = env.ctx, env.s
    env.reuse_ingestion_stages()
    top_k = int(env.options.get("top_k") or s.top_k)
    history = env.options.get("history") or []
    state: dict[str, str] = {"standalone": query}

    def make_requests() -> list[RetrievalRequest]:
        if history:
            state["standalone"] = env.rewrite_question(history, query)
        return [RetrievalRequest("question", state["standalone"], env.doc_ids, top_k, s.min_score,
                                 ensure_doc_coverage=len(env.doc_ids) > 1)]

    results = env.retrieval_stage(make_requests, top_k=top_k)
    selected = results[0].selected
    standalone = state["standalone"]
    if not selected:
        env.skip_all()
        return {"answer": prompts.INSUFFICIENT, "sufficient_evidence": False, "citations": {}, "retrieved": 0,
                "validation": dict(ZERO_REPORT), "standalone_question": standalone}

    bundle = env.context_stage(lambda: env.make_context(selected))
    messages = [{"role": "system", "content": prompts.CHAT_SYSTEM},
                {"role": "user", "content": prompts.chat_user(bundle.text, standalone)}]
    env.start_generation()
    answer = env.llm(messages, "answer", stream=True)
    env.finish_generation()

    ctx.start_stage("validation")
    clean, used = env.validate_prose(answer, bundle.refs)
    sufficient = prompts.INSUFFICIENT.lower().rstrip(".") not in clean.lower()
    ctx.complete_stage("validation", **env.acc.stage_meta())
    return {
        "answer": clean, "sufficient_evidence": sufficient, "citations": env.registry.citation_map(used),
        "retrieved": len(selected), "validation": env.acc.report(), "standalone_question": standalone,
    }
