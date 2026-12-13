"""Shared machinery of the query pipeline (stages 8-12): retrieval, context, generation helpers, validation accounting."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.core.errors import AppError, JobCancelled
from app.rag import prompts
from app.rag.citations import CitationCheck, validate_citations
from app.rag.context import ContextBundle, Source, SourceRegistry, build_context
from app.rag.grounding import GroundingChecker, GroundingResult
from app.rag.json_utils import parse_json_loose
from app.rag.retriever import Hit, RetrievalRequest, RetrievalResult, Retriever
from app.services.jobs import JobContext

if TYPE_CHECKING:
    from app.core.deps import Container

log = logging.getLogger(__name__)


@dataclass
class ValidationAccumulator:
    found: int = 0
    valid: int = 0
    removed: int = 0
    grounding: GroundingResult = field(default_factory=GroundingResult)
    quotes_verified: int | None = None
    quotes_rejected: int | None = None

    def add_citations(self, check: CitationCheck) -> None:
        self.found += check.found
        self.valid += check.valid
        self.removed += check.removed

    def add_quotes(self, verified: int, rejected: int) -> None:
        self.quotes_verified = (self.quotes_verified or 0) + verified
        self.quotes_rejected = (self.quotes_rejected or 0) + rejected

    def report(self) -> dict[str, Any]:
        g = self.grounding
        return {
            "citations_found": self.found, "citations_valid": self.valid, "citations_removed": self.removed,
            "sentences_checked": g.checked, "unsupported_sentences": g.unsupported, "faithfulness": g.faithfulness,
        }

    def stage_meta(self) -> dict[str, Any]:
        meta = self.report()
        if self.quotes_verified is not None:
            meta["evidence_quotes_verified"] = self.quotes_verified
            meta["evidence_quotes_rejected"] = self.quotes_rejected
        return meta


def merge_hits(results: list[RetrievalResult], limit: int | None = None) -> list[Hit]:
    """Union of the selected hits of several sub-queries; each chunk once with its best score, best first."""
    best: dict[int, Hit] = {}
    for r in results:
        for h in r.selected:
            if h.chunk_id not in best or h.score > best[h.chunk_id].score:
                best[h.chunk_id] = h
    merged = sorted(best.values(), key=lambda h: h.score, reverse=True)
    return merged[:limit] if limit else merged


class QueryEnv:
    def __init__(self, ctx: JobContext, c: Container, document_ids: list[str], options: dict[str, Any] | None = None):
        self.ctx, self.c, self.s = ctx, c, c.settings
        self.options = options or {}
        self.docs = c.docs.get_many(document_ids)
        self.doc_by_id = {d["id"]: d for d in self.docs}
        self.doc_ids = [d["id"] for d in self.docs]
        self.registry = SourceRegistry()
        self.retriever = Retriever(c.embedder, c.store, c.docs)
        self.grounding = GroundingChecker(c.embedder, c.docs, self.s.grounding_sim_threshold, self.s.grounding_lex_threshold)
        self.acc = ValidationAccumulator()
        self.retrieval_ms = 0
        self.gen_tokens = 0
        self.gen_seconds = 0.0  # wall-clock time of LLM calls (latency)
        self.gen_eval_seconds = 0.0  # server-reported token generation time (for tokens/sec)
        self.gen_eval_tokens = 0
        self.gen_steps = 0
        self.warnings: list[str] = []
        self._llm_checked = False
        self._bundles: list[ContextBundle] = []
        self.all_results: list[RetrievalResult] = []

    # ------------------------------------------------------------ stages 1-7 (reused)
    def reuse_ingestion_stages(self) -> None:
        stats = self.c.docs.stats(self.doc_ids)
        meta = {
            "documents": stats["documents"], "chunks": stats["chunks"], "tokens": stats["tokens"],
            "index_vectors": self.c.store.size, "embedding_model": self.s.embedding_model,
        }
        for stage in ("ingestion", "extraction", "cleaning", "tokenization", "chunking", "embedding", "indexing"):
            self.ctx.reuse_stage(stage, **meta)

    # ------------------------------------------------------------ stage 8: retrieval
    def retrieval_stage(self, make_requests: Callable[[], list[RetrievalRequest]], top_k: int | None = None) -> list[RetrievalResult]:
        import time

        ctx = self.ctx
        ctx.start_stage("retrieval")
        t0 = time.perf_counter()
        requests = make_requests()
        ctx.check_cancelled()
        qvecs = self.retriever.embed_queries([r.query for r in requests]) if requests else []
        results: list[RetrievalResult] = []
        for i, (req, qv) in enumerate(zip(requests, qvecs, strict=True), start=1):
            ctx.check_cancelled()
            res = self.retriever.search(req, qv)
            results.append(res)
            ctx.progress("retrieval", i, len(requests), req.label, query=req.query[:200], hits=len(res.selected))
        self.retrieval_ms = int((time.perf_counter() - t0) * 1000)
        self.all_results = results

        candidates: dict[int, dict[str, Any]] = {}
        for r in results:
            for h in r.hits:
                cur = candidates.get(h.chunk_id)
                if cur is None or h.score > cur["score"]:
                    candidates[h.chunk_id] = {"hit": h, "score": h.score}
                if h.selected:
                    candidates[h.chunk_id]["selected"] = True
        ordered = sorted(candidates.values(), key=lambda d: d["score"], reverse=True)
        top = max((d["score"] for d in ordered), default=None)
        n_selected = sum(1 for d in ordered if d.get("selected"))
        ctx.complete_stage(
            "retrieval", num_queries=len(requests), top_k=top_k or (requests[0].top_k if requests else self.s.top_k),
            threshold=requests[0].min_score if requests else self.s.min_score, num_candidates=len(ordered), num_selected=n_selected,
            top_score=round(top, 4) if top is not None else None, insufficient_evidence=n_selected == 0,
            results=[
                {"chunk_id": d["hit"].chunk_id, "document_id": d["hit"].document_id,
                 "document_title": self.doc_by_id.get(d["hit"].document_id, {}).get("title", ""),
                 "page": d["hit"].chunk["page_start"], "section": d["hit"].chunk["section"], "score": round(d["score"], 4),
                 "selected": bool(d.get("selected")), "snippet": " ".join(d["hit"].chunk["text"].split())[:200]}
                for d in ordered[:40]
            ],
        )
        return results

    # ------------------------------------------------------------ stage 9: context
    def to_sources(self, hits: list[Hit]) -> list[Source]:
        return [self.registry.register(h.chunk, self.doc_by_id[h.document_id], h.score) for h in hits]

    def make_context(self, hits: list[Hit], budget: int | None = None) -> ContextBundle:
        bundle = build_context(self.to_sources(hits), budget or self.s.max_context_tokens, self.c.embedder.count_tokens)
        self._bundles.append(bundle)
        return bundle

    def context_stage(self, builder: Callable[[], Any]) -> Any:
        """Run `builder` (which calls make_context) inside the context stage and report real numbers."""
        ctx = self.ctx
        ctx.start_stage("context")
        self._bundles = []
        out = builder()
        seen: dict[str, Source] = {}
        for b in self._bundles:
            for src in b.sources:
                seen.setdefault(src.ref, src)
        ctx.complete_stage(
            "context", num_chunks=len(seen), context_tokens=sum(b.tokens for b in self._bundles),
            budget_tokens=max((b.budget for b in self._bundles), default=self.s.max_context_tokens),
            truncated=any(b.truncated for b in self._bundles),
            sources=[{"ref": s.ref, "chunk_id": s.chunk_id, "document_id": s.document_id, "document_title": s.document_title,
                      "page": s.page} for s in seen.values()],
        )
        return out

    def skip_all(self, reason: str = "insufficient_evidence") -> None:
        for stage in ("context", "generation", "validation"):
            self.ctx.skip_stage(stage, reason)

    # ------------------------------------------------------------ stage 10: generation
    def start_generation(self) -> None:
        self.ctx.start_stage("generation")

    def finish_generation(self) -> None:
        tps = round(self.gen_eval_tokens / self.gen_eval_seconds, 1) if self.gen_eval_seconds > 0 else None
        self.ctx.complete_stage("generation", model=self.c.llm.model, tokens=self.gen_tokens, tokens_per_sec=tps, steps=self.gen_steps)

    def _ensure_llm(self) -> None:
        if not self._llm_checked:
            self.c.llm.ensure_ready()
            self._llm_checked = True

    def llm(self, messages: list[dict[str, str]], step: str, *, fmt: Any = None, stream: bool = False,
            num_predict: int | None = None) -> str:
        self.ctx.check_cancelled()
        self._ensure_llm()
        on_token = (lambda t: self.ctx.token(t, step)) if stream else None
        res = self.c.llm.chat(messages, format=fmt, num_predict=num_predict, on_token=on_token, check_cancel=self.ctx.check_cancelled)
        self.gen_steps += 1
        self.gen_seconds += res.duration_s
        self.gen_tokens += res.eval_count if res.eval_count is not None else max(1, len(res.text) // 4)
        if res.eval_s and res.eval_count:
            self.gen_eval_seconds += res.eval_s
            self.gen_eval_tokens += res.eval_count
        return res.text

    def llm_json(self, messages: list[dict[str, str]], step: str, schema: dict[str, Any], num_predict: int = 700) -> dict[str, Any] | None:
        """Structured call: schema-constrained JSON, robust parse, ONE repair retry. None when still unusable."""
        text = self.llm(messages, step, fmt=schema, num_predict=num_predict)
        log.debug("step %s raw output: %s", step, text[:600])
        try:
            obj = parse_json_loose(text)
            if isinstance(obj, dict):
                return obj
            raise ValueError("JSON root is not an object")
        except ValueError as exc:
            log.info("step %s: invalid JSON (%s); retrying once", step, exc)
            repair = [*messages, {"role": "assistant", "content": text[:2000]},
                      {"role": "user", "content": prompts.REPAIR_USER.format(error=str(exc)[:80])}]
            text2 = self.llm(repair, step + ":repair", fmt=schema, num_predict=num_predict)
            try:
                obj = parse_json_loose(text2)
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                pass
            self.warnings.append(f"step '{step}' returned unusable output")
            return None

    # ------------------------------------------------------------ stage 11: validation
    def validate_prose(self, text: str, allowed: set[str], *, ground: bool = True) -> tuple[str, list[str]]:
        """Citation validation (deterministic) + grounding proxy. Returns (clean text, valid refs used)."""
        check = validate_citations(text, allowed)
        self.acc.add_citations(check)
        if ground and check.text:
            self.acc.grounding.merge(self.grounding.check(check.text, self.registry.all(), sorted(allowed)))
        return check.text, check.used

    def cite_uncited(self, text: str, allowed: set[str]) -> str:
        """Attach code-verified citations to sentences the model left uncited (structured steps only)."""
        return self.grounding.attribute(text, self.registry.all(), sorted(allowed))

    def rewrite_question(self, history: list[dict[str, str]], question: str) -> str:
        """Standalone-question rewrite for follow-ups. Falls back to the original question if the LLM cannot do it."""
        turns = history[-6:]
        convo = "\n".join(f"{t['role']}: {t['content'][:600]}" for t in turns)
        msgs = [{"role": "system", "content": prompts.REWRITE_SYSTEM},
                {"role": "user", "content": f"Conversation:\n{convo}\n\nLast message: {question}\n\nStandalone question:"}]
        try:
            out = self.llm(msgs, "rewrite", num_predict=120).strip().strip('"')
        except JobCancelled:
            raise
        except AppError as exc:
            log.info("question rewrite skipped: %s", exc.code)
            return question
        return out.splitlines()[0].strip() if out else question
