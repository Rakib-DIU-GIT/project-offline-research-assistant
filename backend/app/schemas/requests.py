"""Request bodies (docs/API.md). Limits are enforced here so oversized input never reaches the pipelines."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DocId = str
MAX_QUERY = 2000


class HistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=6000)


class StartAnalysisRequest(BaseModel):
    kind: Literal["chat", "summary", "literature_review", "research_gaps", "comparison"]
    document_ids: list[DocId] = Field(max_length=50)
    query: str | None = Field(default=None, max_length=MAX_QUERY)
    options: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=MAX_QUERY)
    document_ids: list[DocId] | None = Field(default=None, max_length=50)
    top_k: int | None = Field(default=None, ge=1, le=30)
    history: list[HistoryItem] = Field(default_factory=list, max_length=40)


class FocusRequest(BaseModel):
    document_ids: list[DocId] = Field(min_length=1, max_length=20)
    focus: str | None = Field(default=None, max_length=300)


class CompareRequest(BaseModel):
    document_ids: list[DocId] = Field(min_length=2, max_length=8)


class EmptyBody(BaseModel):
    pass


class RatingRequest(BaseModel):
    analysis_id: str
    score: int = Field(ge=1, le=5)
    notes: str | None = Field(default=None, max_length=2000)


class RelevantItem(BaseModel):
    document: str = Field(min_length=1, max_length=300)
    pages: list[int] | None = Field(default=None, max_length=200)
    contains: list[str] | None = Field(default=None, max_length=20)


class EvalQuestion(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=MAX_QUERY)
    relevant: list[RelevantItem] = Field(default_factory=list, max_length=50)
    reference_answer: str | None = Field(default=None, max_length=5000)
    expected_topics: list[str] | None = Field(default=None, max_length=50)


class EvaluationDataset(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    questions: list[EvalQuestion] = Field(min_length=1, max_length=500)


class EvaluationRunRequest(BaseModel):
    dataset: EvaluationDataset
    k_values: list[int] = Field(default_factory=lambda: [1, 3, 5], min_length=1, max_length=10)
    run_generation: bool = False
