"""Dispatcher for query-style jobs (chat, summary, literature_review, research_gaps, comparison)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.pipelines.chat import run_chat
from app.pipelines.comparison import run_comparison
from app.pipelines.literature_review import run_literature_review
from app.pipelines.query_env import QueryEnv
from app.pipelines.research_gaps import run_research_gaps
from app.pipelines.summary import run_summary
from app.services.jobs import JobContext

if TYPE_CHECKING:
    from app.core.deps import Container


def run_query_job(ctx: JobContext, c: Container, kind: str, document_ids: list[str], query: str | None, options: dict[str, Any]) -> Any:
    env = QueryEnv(ctx, c, document_ids, options)
    if kind == "chat":
        return run_chat(env, query or "")
    if kind == "summary":
        return run_summary(env)
    if kind == "literature_review":
        return run_literature_review(env, options.get("focus"))
    if kind == "research_gaps":
        return run_research_gaps(env, options.get("focus"))
    if kind == "comparison":
        return run_comparison(env)
    raise ValueError(f"unsupported analysis kind: {kind}")
