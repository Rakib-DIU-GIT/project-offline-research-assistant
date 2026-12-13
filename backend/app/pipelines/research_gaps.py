"""Research gaps: structured extraction with code-verified evidence quotes."""

from __future__ import annotations

import re
from typing import Any

from app.pipelines.query_env import QueryEnv, merge_hits
from app.rag import prompts
from app.rag.evidence import verify_quote
from app.rag.retriever import RetrievalRequest

CATEGORIES = {"author_stated_limitation", "future_work", "missing_evaluation", "methodological_weakness", "contradiction", "other"}
SCOPE_CONTEXT_TOKENS = 2200
MAX_GAPS = 12


def _title_key(title: str) -> set[str]:
    return set(re.findall(r"[a-z]{4,}", title.lower()))


def verify_gap_evidence(raw_evidence: Any, sources: dict[str, Any], allowed: set[str]) -> list[dict[str, Any]]:
    """Each quote is checked against the text of the chunk it cites (and only that chunk)."""
    out: list[dict[str, Any]] = []
    for ev in raw_evidence if isinstance(raw_evidence, list) else []:
        if not isinstance(ev, dict):
            continue
        quote = str(ev.get("quote", "")).strip()
        ref = str(ev.get("source", "")).strip().strip("[]")
        if not quote:
            continue
        ok = ref in allowed and ref in sources and verify_quote(quote, sources[ref].text)
        out.append({"quote": quote[:600], "citation": ref if ref in allowed else "", "verified": bool(ok)})
    return out


def run_research_gaps(env: QueryEnv, focus: str | None) -> dict[str, Any]:
    ctx, s = env.ctx, env.s
    env.reuse_ingestion_stages()
    queries = list(prompts.GAPS_QUERIES) + ([focus] if focus else [])
    scopes: list[tuple[str, list[str], str]] = [(d["id"], [d["id"]], f'for the paper "{d["title"][:80]}"') for d in env.docs]
    if len(env.docs) > 1:
        scopes.append(("cross", env.doc_ids, "that appear when comparing ALL the papers (contradictions, missing evaluations)"))

    def make_requests() -> list[RetrievalRequest]:
        return [RetrievalRequest(label, q, ids, 3 if label != "cross" else 4, s.structured_min_score, ensure_doc_coverage=label == "cross")
                for label, ids, _ in scopes for q in queries]

    results = env.retrieval_stage(make_requests, top_k=3)
    hits_by_scope = {label: merge_hits([r for r in results if r.request.label == label], limit=6 if label != "cross" else 8)
                     for label, _, _ in scopes}
    active = [sc for sc in scopes if hits_by_scope[sc[0]]]
    if not active:
        env.skip_all()
        return {"gaps": [], "citations": {}, "validation": env.acc.report()}

    bundles = env.context_stage(lambda: {sc[0]: env.make_context(hits_by_scope[sc[0]], SCOPE_CONTEXT_TOKENS) for sc in active})

    env.start_generation()
    raw: list[tuple[str, dict[str, Any]]] = []
    for i, (label, _ids, scope) in enumerate(active, start=1):
        ctx.progress("generation", i, len(active), "cross-paper" if label == "cross" else env.doc_by_id[label]["title"][:60])
        msgs = [{"role": "system", "content": prompts.GAPS_SYSTEM},
                {"role": "user", "content": prompts.gaps_user(bundles[label].text, scope, focus)}]
        obj = env.llm_json(msgs, f"gaps:{label[:8]}", prompts.GAPS_SCHEMA, num_predict=900)
        for g in (obj or {}).get("gaps", []) if obj else []:
            if isinstance(g, dict):
                raw.append((label, g))
    env.finish_generation()

    ctx.start_stage("validation")
    sources = env.registry.all()
    gaps: list[dict[str, Any]] = []
    seen_titles: list[set[str]] = []
    used_all: set[str] = set()
    verified_n = rejected_n = 0
    for label, g in raw:
        title = str(g.get("title", "")).strip()
        desc = str(g.get("description", "")).strip()
        if not title or not desc:
            continue
        key = _title_key(title)
        if any(key and k and len(key & k) / len(key | k) > 0.6 for k in seen_titles):
            continue
        seen_titles.append(key)
        allowed = bundles[label].refs
        evidence = verify_gap_evidence(g.get("evidence"), sources, allowed)
        verified_n += sum(e["verified"] for e in evidence)
        rejected_n += sum(not e["verified"] for e in evidence)
        supported = any(e["verified"] for e in evidence)
        desc_clean, desc_used = env.validate_prose(desc, allowed)
        why, why_used = env.validate_prose(str(g.get("why_it_matters", "")).strip(), allowed, ground=False)
        fut, fut_used = env.validate_prose(str(g.get("future_direction", "")).strip(), allowed, ground=False)
        refs = list(dict.fromkeys([*desc_used, *why_used, *fut_used, *[e["citation"] for e in evidence if e["verified"]]]))
        category = g.get("category") if g.get("category") in CATEGORIES else "other"
        gaps.append({
            "id": f"gap-{len(gaps) + 1}", "title": title[:200], "description": desc_clean, "category": category,
            "evidence_type": "evidence_supported" if supported else "model_hypothesis", "evidence": evidence,
            "why_it_matters": why, "future_direction": fut, "citations": refs,
        })
        used_all.update(refs)
        if len(gaps) >= MAX_GAPS:
            break
    env.acc.add_quotes(verified_n, rejected_n)
    ctx.complete_stage("validation", **env.acc.stage_meta())
    return {"gaps": gaps, "citations": env.registry.citation_map(used_all), "validation": env.acc.report(), "warnings": env.warnings}
