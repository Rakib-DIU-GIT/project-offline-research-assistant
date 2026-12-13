"""Application settings. Every value is overridable through environment variables / .env."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


def _env_files() -> tuple[str, ...]:
    # later files win: backend/.env overrides repo-root .env
    return (str(REPO_ROOT / ".env"), str(BACKEND_DIR / ".env"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_env_files(), env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000"

    storage_dir: Path = Path("../storage")
    models_dir: Path = Path("../models")

    offline_mode: bool = True
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_model_path: Path | None = None
    embedding_query_prefix: str = "Represent this sentence for searching relevant passages: "
    embedding_batch_size: int = Field(32, ge=1, le=512)
    embedding_device: str = "auto"

    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "llama3.2:3b"
    llm_temperature: float = Field(0.1, ge=0, le=2)
    llm_num_ctx: int = Field(8192, ge=512)
    llm_timeout_s: float = Field(300.0, gt=0)

    chunk_size: int = Field(256, ge=32, le=480)
    chunk_overlap: int = Field(48, ge=0)
    top_k: int = Field(6, ge=1, le=50)
    # Cosine similarity threshold on L2-normalised bge-small-en-v1.5 vectors (query prefix applied). Measured on the test
    # corpus: best passage for on-topic questions 0.70-0.80; everyday off-topic questions 0.35-0.46; technical-sounding but
    # off-domain questions (e.g. "quantum chromodynamics") up to ~0.55 because every chunk is technical prose. 0.58 sits in
    # the gap. Re-calibrate when changing EMBEDDING_MODEL (docs/EVALUATION.md).
    min_score: float = Field(0.58, ge=0, le=1)
    # Threshold for per-paper structured retrieval (summary / literature review / gaps / comparison): the search is already
    # restricted to one selected paper and the LLM + evidence verification decide "reported", so it can be lower.
    structured_min_score: float = Field(0.45, ge=0, le=1)
    max_context_tokens: int = Field(3500, ge=256)
    grounding_sim_threshold: float = Field(0.60, ge=0, le=1)
    grounding_lex_threshold: float = Field(0.25, ge=0, le=1)

    max_upload_mb: int = Field(50, ge=1)
    max_files_per_upload: int = Field(10, ge=1)
    ocr_enabled: bool = False
    ocr_languages: str = "eng"
    tesseract_cmd: str | None = None
    ingest_workers: int = Field(2, ge=1, le=16)
    query_workers: int = Field(2, ge=1, le=16)
    log_level: str = "INFO"

    @field_validator("tesseract_cmd", "embedding_model_path", mode="before")
    @classmethod
    def _empty_is_none(cls, v):
        return None if v in ("", None) else v

    def model_post_init(self, __context) -> None:
        for name in ("storage_dir", "models_dir"):
            p = Path(getattr(self, name))
            if not p.is_absolute():
                p = (BACKEND_DIR / p).resolve()
            setattr(self, name, p)
        if self.embedding_model_path is None:
            self.embedding_model_path = self.models_dir / "embedding" / self.embedding_model.replace("/", "__")
        elif not Path(self.embedding_model_path).is_absolute():
            self.embedding_model_path = (BACKEND_DIR / self.embedding_model_path).resolve()
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")

    # ----- derived -----
    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def pdf_dir(self) -> Path:
        return self.storage_dir / "pdfs"

    @property
    def index_dir(self) -> Path:
        return self.storage_dir / "index"

    @property
    def tmp_dir(self) -> Path:
        return self.storage_dir / "tmp"

    @property
    def db_path(self) -> Path:
        return self.storage_dir / "app.db"

    def ensure_dirs(self) -> None:
        for d in (self.storage_dir, self.pdf_dir, self.index_dir, self.tmp_dir):
            d.mkdir(parents=True, exist_ok=True)


def apply_runtime_env(settings: Settings) -> None:
    """Must run BEFORE transformers / sentence_transformers are imported."""
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
    os.environ.setdefault("DO_NOT_TRACK", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    if settings.offline_mode:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    apply_runtime_env(s)
    return s
