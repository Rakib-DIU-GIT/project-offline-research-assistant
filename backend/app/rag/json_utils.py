"""Robust JSON extraction from LLM output."""

from __future__ import annotations

import json
import re
from typing import Any


def parse_json_loose(text: str) -> Any:
    """Parse JSON that may be wrapped in code fences or surrounded by prose. Raises ValueError when impossible."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.IGNORECASE).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start = min([i for i in (t.find("{"), t.find("[")) if i != -1], default=-1)
    if start == -1:
        raise ValueError("no JSON object found")
    opener = t[start]
    closer = "}" if opener == "{" else "]"
    end = t.rfind(closer)
    if end <= start:
        # truncated output: try to close braces
        candidate = t[start:] + closer
    else:
        candidate = t[start : end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as exc:
        # last resort: remove trailing commas
        fixed = re.sub(r",\s*([}\]])", r"\1", candidate)
        try:
            return json.loads(fixed)
        except json.JSONDecodeError:
            raise ValueError(f"invalid JSON: {exc.msg}") from exc
