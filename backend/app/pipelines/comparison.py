"""Paper comparison: per paper x field, restricted retrieval + extraction + evidence verification."""

from __future__ import annotations

from typing import Any

from app.pipelines.query_env import QueryEnv, merge_hits
from app.rag import prompts
from app.rag.evidence import verify_quote
from app.rag.grounding import lexical_overlap
from app.rag.retriever import RetrievalRequest

CELL_CONTEXT_TOKENS = 1200


def run_comparison(env: QueryEnv) -> dict[str, Any]:
    ctx, s = env.ctx, env.s
    env.reuse_ingestion_stages()
    fields = list(prompts.COMPARE_FIELDS)

    def make_requests() -> list[RetrievalRequest]:
        return [RetrievalRequest(f"{d['id']}|{f}", q, [d["id"]], 3, s.structured_min_score)
                for d in env.docs for f in fields for q in prompts.COMPARE_FIELDS[f][1]]

    results = env.retrieval_stage(make_requests, top_k=3)
    cell_hits = {(d["id"], f): merge_hits([r for r in results if r.request.label == f"{d['id']}|{f}"], limit=3)
                 for d in env.docs for f in fields}
    work = [(d, f) for d in env.docs for f in fields if cell_hits[(d["id"], f)]]

    def empty_row(d: dict[str, Any]) -> dict[str, Any]:
        return {"document_id": d["id"], "title": d["title"],
                "cells": {f: {"value": prompts.NOT_REPORTED, "reported": False, "citations": []} for f in fields}}

    rows = {d["id"]: empty_row(d) for d in env.docs}
    if not work:
        env.skip_all()
        return {"fields": fields, "rows": list(rows.values()), "citations": {}}

    bundles = env.context_stage(lambda: {(d["id"], f): env.make_context(cell_hits[(d["id"], f)], CELL_CONTEXT_TOKENS) for d, f in work})

    env.start_generation()
    raw: dict[tuple[str, str], dict[str, Any] | None] = {}
    for i, (d, f) in enumerate(work, start=1):
        label, _, what = prompts.COMPARE_FIELDS[f]
        ctx.progress("generation", i, len(work), f"{d['title'][:40]} / {label}")
        msgs = [{"role": "system", "content": prompts.FIELD_SYSTEM},
                {"role": "user", "content": prompts.field_user(bundles[(d["id"], f)].text, what)}]
        raw[(d["id"], f)] = env.llm_json(msgs, f"{d['id'][:6]}:{f}", prompts.FIELD_SCHEMA, num_predict=260)
    env.finish_generation()

    ctx.start_stage("validation")
    sources = env.registry.all()
    used_all: set[str] = set()
    verified = rejected = 0
    for (doc_id, f), obj in raw.items():
        if not obj or not obj.get("reported"):
            continue
        value = str(obj.get("value", "")).strip()
        quote = str(obj.get("evidence_quote", "")).strip()
        ref = str(obj.get("source", "")).strip().strip("[]")
        allowed = bundles[(doc_id, f)].refs
        if not value or ref not in allowed or not verify_quote(quote, sources[ref].text):
            rejected += 1  # unsupported by verifiable evidence -> stays "Not reported in the paper"
            continue
        clean, _ = env.validate_prose(value, allowed, ground=False)
        if lexical_overlap(clean, [sources[ref].text]) < 0.2:  # the value itself must share content with the cited chunk
            rejected += 1
            continue
        verified += 1
        env.acc.grounding.merge(env.grounding.check(clean, sources, [ref]))
        rows[doc_id]["cells"][f] = {"value": clean, "reported": True, "citations": [ref]}
        used_all.add(ref)
    env.acc.add_quotes(verified, rejected)
    ctx.complete_stage("validation", **env.acc.stage_meta())
    return {"fields": fields, "rows": list(rows.values()), "citations": env.registry.citation_map(used_all), "warnings": env.warnings}
