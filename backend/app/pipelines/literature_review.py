"""Literature review: per-paper structured notes (map) -> per-section synthesis (reduce)."""

from __future__ import annotations

from typing import Any

from app.pipelines.query_env import QueryEnv, merge_hits
from app.rag import prompts
from app.rag.retriever import RetrievalRequest

PAPER_CONTEXT_TOKENS = 1800
NOTE_LABELS = {"problem": "Problem", "approach": "Approach", "data_and_evaluation": "Data & evaluation",
               "findings": "Findings", "limitations": "Limitations"}


def _paper_header(doc: dict[str, Any]) -> str:
    who = doc["authors"][0] + (" et al." if len(doc["authors"]) > 1 else "") if doc["authors"] else "unknown authors"
    return f'"{doc["title"]}" ({who}, {doc["year"] or "n.d."})'


def run_literature_review(env: QueryEnv, focus: str | None) -> dict[str, Any]:
    ctx, s = env.ctx, env.s
    env.reuse_ingestion_stages()
    queries = list(prompts.MAP_QUERIES) + ([focus] if focus else [])

    def make_requests() -> list[RetrievalRequest]:
        return [RetrievalRequest(d["id"], q, [d["id"]], 2, s.structured_min_score) for d in env.docs for q in queries]

    results = env.retrieval_stage(make_requests, top_k=2)
    hits_by_doc = {d["id"]: merge_hits([r for r in results if r.request.label == d["id"]], limit=6) for d in env.docs}
    usable = [d for d in env.docs if hits_by_doc[d["id"]]]
    title = f"Literature review: {focus}" if focus else f"Literature review of {len(env.docs)} paper{'s' if len(env.docs) != 1 else ''}"
    documents = [{"id": d["id"], "title": d["title"], "authors": d["authors"], "year": d["year"]} for d in env.docs]
    if not usable:
        env.skip_all()
        sections = [{"key": k, "heading": h, "body": prompts.INSUFFICIENT} for k, h, _ in prompts.REDUCE_SECTIONS]
        return {"title": title, "sections": sections, "citations": {}, "documents": documents, "validation": env.acc.report()}

    bundles = env.context_stage(lambda: {d["id"]: env.make_context(hits_by_doc[d["id"]], PAPER_CONTEXT_TOKENS) for d in usable})

    # ---- map: structured notes per paper ----
    env.start_generation()
    total = len(usable) + len(prompts.REDUCE_SECTIONS)
    notes_text: list[str] = []
    allowed: set[str] = set()
    step = 0
    for d in usable:
        step += 1
        ctx.progress("generation", step, total, f"notes: {d['title'][:60]}")
        b = bundles[d["id"]]
        msgs = [{"role": "system", "content": prompts.MAP_SYSTEM},
                {"role": "user", "content": f"{b.text}\n\nTask: extract the notes for this paper. Return the JSON object."}]
        obj = env.llm_json(msgs, f"map:{d['id'][:8]}", prompts.MAP_SCHEMA, num_predict=450)
        if not obj:
            continue
        lines = []
        for key, label in NOTE_LABELS.items():
            val = str(obj.get(key, "")).strip()
            if not val:
                continue
            clean, used = env.validate_prose(env.cite_uncited(val, b.refs), b.refs, ground=False)
            if used:  # keep only notes that carry at least one valid citation
                lines.append(f"- {label}: {clean}")
                allowed.update(used)
        if lines:
            notes_text.append(f"Paper {len(notes_text) + 1} {_paper_header(d)}:\n" + "\n".join(lines))

    # ---- reduce: one synthesis per section ----
    raw_sections: list[tuple[str, str, str]] = []
    papers_notes = "\n\n".join(notes_text)
    for key, heading, instruction in prompts.REDUCE_SECTIONS:
        step += 1
        ctx.progress("generation", step, total, heading)
        if not notes_text:
            body = prompts.INSUFFICIENT
        elif key == "comparison" and len(notes_text) < 2:
            body = "Only one paper has usable evidence, so no cross-paper comparison is possible."
        else:
            msgs = [{"role": "system", "content": prompts.REDUCE_SYSTEM},
                    {"role": "user", "content": prompts.reduce_user(instruction, papers_notes, focus)}]
            body = env.llm(msgs, key, stream=True, num_predict=500).strip()
        raw_sections.append((key, heading, body))
    env.finish_generation()

    ctx.start_stage("validation")
    sections = []
    used_all: set[str] = set()
    for key, heading, body in raw_sections:
        clean, used = env.validate_prose(body, allowed)
        used_all.update(used)
        sections.append({"key": key, "heading": heading, "body": clean})
    ctx.complete_stage("validation", **env.acc.stage_meta())
    return {"title": title, "sections": sections, "citations": env.registry.citation_map(used_all), "documents": documents,
            "validation": env.acc.report(), "warnings": env.warnings}
