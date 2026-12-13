"""Error hierarchy. Every AppError maps to the contract shape {"error": {code, message, details?}}."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.details:
            d["details"] = self.details
        return d


class NotFoundError(AppError):
    status_code, code = 404, "not_found"


class ConflictError(AppError):
    status_code, code = 409, "conflict"


class DocumentsNotReadyError(AppError):
    status_code, code = 409, "documents_not_ready"


class ValidationFailure(AppError):
    status_code, code = 422, "validation_error"


class FileTooLargeError(AppError):
    status_code, code = 413, "file_too_large"


class InvalidFileTypeError(AppError):
    status_code, code = 415, "invalid_file_type"


class EmbeddingModelUnavailable(AppError):
    status_code, code = 503, "embedding_model_unavailable"


class LLMUnavailable(AppError):
    status_code, code = 503, "llm_unavailable"


class LLMModelMissing(AppError):
    status_code, code = 503, "llm_model_missing"


class LLMOutputError(AppError):
    status_code, code = 502, "llm_invalid_output"


class IngestionError(AppError):
    """Deep ingestion failure -> document.status == failed with this code."""

    status_code = 422


class JobCancelled(Exception):
    """Raised inside a worker when cooperative cancellation is observed."""


def error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    d: dict[str, Any] = {"code": code, "message": message}
    if details:
        d["details"] = details
    return {"error": d}
