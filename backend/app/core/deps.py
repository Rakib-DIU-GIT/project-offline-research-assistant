"""Dependency container: constructed once in the app lifespan, exposed through FastAPI dependencies."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import Request

from app.core.config import Settings
from app.nlp.ocr import OcrEngine
from app.rag.embedder import Embedder
from app.rag.llm import LLMClient, OllamaClient
from app.rag.vector_store import VectorStore
from app.repositories.analyses import AnalysisRepo
from app.repositories.db import Database
from app.repositories.documents import DocumentRepo
from app.repositories.evaluation import EvaluationRepo
from app.services.analysis import AnalysisService
from app.services.documents import DocumentService
from app.services.events import EventHub
from app.services.jobs import JobManager
from app.services.workspace import WorkspaceService
from app.utils.files import safe_join

log = logging.getLogger(__name__)


class Container:
    def __init__(self, settings: Settings, llm: LLMClient | None = None, embedder: Embedder | None = None):
        settings.ensure_dirs()
        self.settings = settings
        self.db = Database(settings.db_path)
        self.db.init()
        self.docs = DocumentRepo(self.db)
        self.analyses = AnalysisRepo(self.db)
        self.evals = EvaluationRepo(self.db)
        self.hub = EventHub(self.analyses)
        self.jobs = JobManager(self.analyses, self.hub, settings.ingest_workers, settings.query_workers)
        self.embedder = embedder or Embedder(settings)
        self.store = VectorStore(path=settings.index_dir / "faiss.index")
        self.ocr = OcrEngine(settings.ocr_enabled, settings.ocr_languages, settings.tesseract_cmd)
        self.llm: LLMClient = llm or OllamaClient(settings)  # replaceable (tests inject a clearly-named fake)
        self.document_service = DocumentService(self)
        self.analysis_service = AnalysisService(self)
        self.workspace = WorkspaceService(self)

    def pdf_path(self, stored_name: str) -> Path:
        return safe_join(self.settings.pdf_dir, stored_name)

    def startup(self) -> None:
        """Restore the vector index (rebuild from SQLite if inconsistent) and recover interrupted jobs."""
        ids, mat = self.docs.iter_all_vectors()
        state = self.store.restore(ids, mat)
        log.info("vector index %s (%d vectors)", state, self.store.size)
        self.jobs.recover_interrupted()
        self.document_service.recover()

    def shutdown(self) -> None:
        self.jobs.shutdown()
        close = getattr(self.llm, "close", None)
        if close:
            close()


def get_container(request: Request) -> Container:
    return request.app.state.container
