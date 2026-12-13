from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ApiErrorModel(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None
