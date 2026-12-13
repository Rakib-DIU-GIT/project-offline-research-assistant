"""Ollama client (HTTP, streaming + non-streaming + JSON/schema mode). No canned output, ever."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import Settings
from app.core.errors import AppError, LLMModelMissing, LLMUnavailable

log = logging.getLogger(__name__)

Message = dict[str, str]


@dataclass
class LLMResult:
    text: str
    eval_count: int | None
    duration_s: float
    model: str
    eval_s: float | None = None  # pure token-generation time reported by the server (excludes model load / prompt eval)


class LLMClient(Protocol):
    """Interface used by all pipelines. Tests inject a clearly-named fake implementing it."""

    model: str

    def health(self) -> dict[str, Any]: ...

    def ensure_ready(self) -> None: ...

    def chat(
        self,
        messages: list[Message],
        *,
        format: Any = None,  # noqa: A002 - mirrors the Ollama field name
        num_predict: int | None = None,
        temperature: float | None = None,
        on_token: Callable[[str], None] | None = None,
        check_cancel: Callable[[], None] | None = None,
    ) -> LLMResult: ...


class OllamaClient:
    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.llm_model
        self.temperature = settings.llm_temperature
        self.num_ctx = settings.llm_num_ctx
        self.timeout = settings.llm_timeout_s
        self._http = httpx.Client(base_url=self.base_url, timeout=httpx.Timeout(self.timeout, connect=5.0))

    # ---- errors with the exact commands the user needs ----
    def _unavailable(self, detail: str = "") -> LLMUnavailable:
        return LLMUnavailable(
            f"The local LLM (Ollama at {self.base_url}) is not reachable. Start it with `ollama serve` and make sure the model "
            f"is installed with `ollama pull {self.model}`." + (f" ({detail})" if detail else "")
        )

    def _missing(self) -> LLMModelMissing:
        return LLMModelMissing(
            f"The Ollama model '{self.model}' is not installed. Install it once with `ollama pull {self.model}` "
            "(requires internet), then retry."
        )

    def _name_matches(self, available: str) -> bool:
        want = self.model
        return available == want or (":" not in want and available == f"{want}:latest")

    def health(self) -> dict[str, Any]:
        out = {"provider": "ollama", "base_url": self.base_url, "model": self.model,
               "reachable": False, "model_available": False, "error": None}
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=2.5)
            r.raise_for_status()
            out["reachable"] = True
            names = [m.get("name") or m.get("model") or "" for m in r.json().get("models", [])]
            out["model_available"] = any(self._name_matches(n) for n in names)
            if not out["model_available"]:
                out["error"] = f"model not installed: run `ollama pull {self.model}`"
        except Exception as exc:  # noqa: BLE001
            out["error"] = f"{type(exc).__name__}: run `ollama serve`"
        return out

    def ensure_ready(self) -> None:
        h = self.health()
        if not h["reachable"]:
            raise self._unavailable()
        if not h["model_available"]:
            raise self._missing()

    def chat(self, messages, *, format=None, num_predict=None, temperature=None, on_token=None, check_cancel=None) -> LLMResult:  # noqa: A002
        payload: dict[str, Any] = {
            "model": self.model, "messages": messages, "stream": True,
            "options": {"temperature": self.temperature if temperature is None else temperature, "num_ctx": self.num_ctx},
        }
        if num_predict:
            payload["options"]["num_predict"] = num_predict
        if format is not None:
            payload["format"] = format
        parts: list[str] = []
        eval_count: int | None = None
        eval_s: float | None = None
        t0 = time.perf_counter()
        try:
            with self._http.stream("POST", "/api/chat", json=payload) as resp:
                if resp.status_code == 404:
                    raise self._missing()
                if resp.status_code >= 400:
                    body = resp.read().decode("utf-8", "replace")[:300]
                    raise AppError(f"The LLM returned an error: {body}", code="llm_error", status_code=502)
                for line in resp.iter_lines():
                    if check_cancel:
                        check_cancel()
                    if not line:
                        continue
                    obj = json.loads(line)
                    if "error" in obj:
                        if "not found" in str(obj["error"]).lower():
                            raise self._missing()
                        raise AppError(f"The LLM returned an error: {str(obj['error'])[:300]}", code="llm_error", status_code=502)
                    piece = (obj.get("message") or {}).get("content", "")
                    if piece:
                        parts.append(piece)
                        if on_token:
                            on_token(piece)
                    if obj.get("done"):
                        eval_count = obj.get("eval_count")
                        if obj.get("eval_duration"):
                            eval_s = obj["eval_duration"] / 1e9
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError) as exc:
            raise self._unavailable(type(exc).__name__) from exc
        except httpx.ReadTimeout as exc:
            raise AppError(f"The LLM did not answer within {self.timeout:.0f}s (LLM_TIMEOUT_S).", code="llm_timeout", status_code=504) from exc
        return LLMResult("".join(parts), eval_count, time.perf_counter() - t0, self.model, eval_s)

    def close(self) -> None:
        self._http.close()
