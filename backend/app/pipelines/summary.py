"""Per-paper summary: one retrieval-restricted structured call per section; unsupported -> reported=false."""

from __future__ import annotations

from typing import Any

from app.pipelines.query_env import QueryEnv, merge_hits
from app.rag import prompts
from app.rag.retriever import RetrievalRequest

SECTION_CONTEXT_TOKENS = 1500


def run_summary(env: QueryEnv) -> dict[str, Any]:
    ctx, s = env.ctx, env.s
    env.reuse_ingestion_stages()
    doc = env.docs[0]
    keys = list(prompts.SUMMARY_SECTIONS)

    def make_requests() -> list[RetrievalRequest]:
        return [RetrievalRequest(f"{k}", q, [doc["id"]], 3, s.structured_min_score, mmr=True)
                for k in keys for q in prompts.SUMMARY_SECTIONS[k][1]]

    results = env.retrieval_stage(make_requests, top_k=3)
    per_section = {k: [r for r in results if r.request.label == k] for k in keys}
    hits_by_key = {k: merge_hits(per_section[k], limit=4) for k in keys}
    if not any(hits_by_key.values()):
        env.skip_all()
        sections = {k: {"text": prompts.NOT_REPORTED, "reported": False} for k in keys}
        return {"document_id": doc["id"], "sections": sections, "citations": {}, "validation": env.acc.report()}

    bundles = env.context_stage(lambda: {k: env.make_context(h, SECTION_CONTEXT_TOKENS) if h else None for k, h in hits_by_key.items()})

    raw: dict[str, dict[str, Any] | None] = {}
    todo = [k for k in keys if bundles[k] is not None]
    env.start_generation()
    for i, k in enumerate(todo, start=1):
        ctx.progress("generation", i, len(todo), prompts.SUMMARY_SECTIONS[k][0])
        heading, _, instruction = prompts.SUMMARY_SECTIONS[k]
        msgs = [{"role": "system", "content": prompts.SUMMARY_SYSTEM},
                {"role": "user", "content": prompts.summary_user(heading, instruction, bundles[k].text)}]
        raw[k] = env.llm_json(msgs, k, prompts.SUMMARY_SCHEMA, num_predict=350)
    env.finish_generation()

    ctx.start_stage("validation")
    sections: dict[str, dict[str, Any]] = {}
    used_all: set[str] = set()
    for k in keys:
        obj = raw.get(k)
        text = str(obj.get("text", "")).strip() if obj else ""
        if bundles[k] is None or not obj or not obj.get("reported") or not text:
            sections[k] = {"text": prompts.NOT_REPORTED, "reported": False}
            continue
        clean, used = env.validate_prose(env.cite_uncited(text, bundles[k].refs), bundles[k].refs)
        if not used:  # a claim without any valid citation is not evidence-backed
            sections[k] = {"text": prompts.NOT_REPORTED, "reported": False}
            continue
        sections[k] = {"text": clean, "reported": True}
        used_all.update(used)
    ctx.complete_stage("validation", **env.acc.stage_meta())
    return {"document_id": doc["id"], "sections": sections, "citations": env.registry.citation_map(used_all),
            "validation": env.acc.report(), "warnings": env.warnings}
