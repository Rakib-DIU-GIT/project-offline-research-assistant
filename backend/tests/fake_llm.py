"""TEST-ONLY fake LLM client. Product code never imports this; tests inject it through the LLMClient interface
(Container(llm=...)). It produces deterministic, context-derived output so the pipeline logic can be verified
without a running Ollama."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from app.core.errors import LLMModelMissing, LLMUnavailable
from app.rag.llm import LLMResult

SRC_RE = re.compile(r"<<<SOURCE (S\d+) \|.*?>>>\n(.*?)\n<<<END \1>>>", re.S)


def sources_in(messages: list[dict[str, str]]) -> list[tuple[str, str]]:
    user = messages[-1]["content"]
    return [(m.group(1), m.group(2)) for m in SRC_RE.finditer(user)]


def first_sentence(text: str, min_words: int = 8) -> str:
    for s in re.split(r"(?<=[.!?])\s+", " ".join(text.split())):
        if len(s.split()) >= min_words:
            return s.strip()
    return " ".join(text.split())[:200]


def default_handler(messages: list[dict[str, str]], fmt: Any) -> str:
    system, user = messages[0]["content"], messages[-1]["content"]
    srcs = sources_in(messages)
    ref, text = srcs[0] if srcs else ("S1", "")
    sent = first_sentence(text)
    if system.startswith("Rewrite the user's last message"):
        return "Standalone: " + user.split("Last message:")[-1].split("\n")[0].strip()
    if "Return JSON: {\"reported\"" in system:  # summary section
        return json.dumps({"reported": True, "text": f"{sent} [{ref}]"})
    if system.startswith("You extract structured notes"):
        return json.dumps({"problem": f"{sent} [{ref}]", "approach": "", "data_and_evaluation": "", "findings": "", "limitations": ""})
    if system.startswith("You write one section of a literature review"):
        notes = re.findall(r"- \w[^:]*: (.+)", user)
        body = notes[0] if notes else "No notes."
        return f"{body} This is also supported elsewhere [S99]."
    if system.startswith("You identify research gaps"):
        quote = " ".join(sent.split()[:12])
        return json.dumps({"gaps": [
            {"title": "Evidence backed gap", "description": f"The authors describe a limitation [{ref}].",
             "category": "author_stated_limitation", "evidence": [{"quote": quote, "source": ref}],
             "why_it_matters": "It limits generalisation.", "future_direction": "Collect more data."},
            {"title": "Invented hypothesis gap", "description": "The method may not scale to other domains.",
             "category": "other", "evidence": [{"quote": "this sentence does not appear anywhere in the paper at all", "source": ref}],
             "why_it_matters": "Unknown.", "future_direction": "Test more domains."},
        ]})
    if system.startswith("You extract one fact"):
        task = user.split("Task: state ")[-1].split(" of this paper")[0]
        if any(k in task for k in ("dataset", "objective")):
            return json.dumps({"reported": True, "value": sent, "evidence_quote": " ".join(sent.split()[:10]), "source": ref})
        return json.dumps({"reported": False, "value": "", "evidence_quote": "", "source": ""})
    # chat
    return f"{sent} [{ref}]"


class FakeLLMForTests:
    model = "fake-llm-for-tests"

    def __init__(self, handler: Callable[[list[dict[str, str]], Any], str] | None = None):
        self.handler = handler or default_handler
        self.calls: list[dict[str, Any]] = []
        self.healthy = True
        self.model_installed = True
        self.token_delay = 0.0

    def health(self) -> dict[str, Any]:
        return {"provider": "ollama", "base_url": "fake://", "model": self.model, "reachable": self.healthy,
                "model_available": self.healthy and self.model_installed, "error": None if self.healthy else "fake down"}

    def ensure_ready(self) -> None:
        if not self.healthy:
            raise LLMUnavailable("fake LLM not reachable: run `ollama serve` and `ollama pull fake`")
        if not self.model_installed:
            raise LLMModelMissing("fake model missing: run `ollama pull fake-llm-for-tests`")

    def chat(self, messages, *, format=None, num_predict=None, temperature=None, on_token=None, check_cancel=None) -> LLMResult:  # noqa: A002
        import time

        self.ensure_ready()
        self.calls.append({"messages": messages, "format": format})
        text = self.handler(messages, format)
        pieces = re.findall(r"\S+\s*", text) or [text]
        for p in pieces:
            if check_cancel:
                check_cancel()
            if self.token_delay:
                time.sleep(self.token_delay)
            if on_token:
                on_token(p)
        return LLMResult(text, len(pieces), 0.01, self.model)
