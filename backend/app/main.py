"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import Settings, get_settings
from app.core.errors import AppError, error_payload
from app.core.logging import setup_logging


def create_app(settings: Settings | None = None, container=None) -> FastAPI:
    settings = settings or get_settings()  # also applies the OFFLINE env vars before any HF import
    setup_logging(settings.log_level)

    from app.api import analysis, citations, documents, evaluation, system, workspace
    from app.core.deps import Container

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        c = container or Container(settings)
        app.state.container = c
        c.startup()
        try:
            yield
        finally:
            c.shutdown()

    app = FastAPI(title="Offline Research Assistant API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origin_list, allow_methods=["*"], allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @app.middleware("http")
    async def limit_upload_size(request: Request, call_next):
        if request.method == "POST" and request.url.path.endswith("/documents/upload"):
            declared = request.headers.get("content-length")
            cap = settings.max_upload_bytes * settings.max_files_per_upload + 1024 * 1024
            if declared and declared.isdigit() and int(declared) > cap:
                return JSONResponse(error_payload("file_too_large", f"The upload exceeds the {settings.max_upload_mb} MB per-file limit."),
                                    status_code=413)
        return await call_next(request)

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return JSONResponse(error_payload(exc.code, exc.message, exc.details), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        errors = [{"loc": [str(x) for x in e.get("loc", ())], "message": e.get("msg", "")} for e in exc.errors()]
        return JSONResponse(error_payload("validation_error", "The request is invalid.", {"errors": errors}), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        code = {404: "not_found", 405: "method_not_allowed", 400: "bad_request", 413: "file_too_large"}.get(exc.status_code, "http_error")
        message = "Resource not found." if exc.status_code == 404 else str(exc.detail)
        return JSONResponse(error_payload(code, message), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        import logging

        logging.getLogger(__name__).exception("unhandled error")
        return JSONResponse(error_payload("internal_error", "An unexpected error occurred."), status_code=500)

    for router in (system.router, documents.router, analysis.router, citations.router, evaluation.router, workspace.router):
        app.include_router(router, prefix="/api")
    return app


def _default_app() -> FastAPI:
    return create_app()


app = _default_app()
