from __future__ import annotations

import os
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings, apply_runtime_env  # noqa: E402
from app.core.deps import Container  # noqa: E402
from app.main import create_app  # noqa: E402
from app.rag.embedder import Embedder  # noqa: E402
from tests import pdfgen, samples  # noqa: E402
from tests.fake_llm import FakeLLMForTests  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
TERMINAL = {"completed", "failed", "cancelled"}


def make_settings(storage: Path, **over) -> Settings:
    s = Settings(_env_file=None, storage_dir=storage, models_dir=REPO / "models", offline_mode=True,
                 ocr_enabled=False, ingest_workers=2, query_workers=2, **over)
    apply_runtime_env(s)
    return s


@pytest.fixture(scope="session")
def pdfs(tmp_path_factory) -> dict[str, Path]:
    d = tmp_path_factory.mktemp("pdfs")
    out = {
        "plant": pdfgen.build_paper_pdf(d / "plant.pdf", **samples.PLANT),
        "legal": pdfgen.build_paper_pdf(d / "legal.pdf", **samples.LEGAL, columns=2, footer="Proc. LegalNLP 2023 - {n}"),
        "injection": pdfgen.build_paper_pdf(d / "injection.pdf", **samples.INJECTION),
        "scanned": pdfgen.build_scanned_pdf(d / "scanned.pdf"),
        "encrypted": pdfgen.build_encrypted_pdf(d / "encrypted.pdf"),
        "empty": pdfgen.build_empty_pdf(d / "empty.pdf"),
    }
    out["corrupted"] = pdfgen.build_corrupted_pdf(d / "corrupted.pdf", out["plant"])
    (d / "notes.txt").write_text("just a text file")
    out["txt"] = d / "notes.txt"
    (d / "fake.pdf").write_bytes(b"This is not a PDF at all, only named .pdf")
    out["fake_pdf"] = d / "fake.pdf"
    (d / "zero.pdf").write_bytes(b"")
    out["zero"] = d / "zero.pdf"
    return out


@pytest.fixture(scope="session")
def embedder() -> Embedder:
    return Embedder(make_settings(Path("/tmp/unused-embedder-storage")))


@pytest.fixture
def settings(tmp_path) -> Settings:
    return make_settings(tmp_path / "storage")


@pytest.fixture
def fake_llm() -> FakeLLMForTests:
    return FakeLLMForTests()


@pytest.fixture
def container(settings, fake_llm, embedder):
    c = Container(settings, llm=fake_llm, embedder=embedder)
    return c


@pytest.fixture
def client(settings, container):
    app = create_app(settings, container)
    with TestClient(app) as tc:
        tc.container = container  # type: ignore[attr-defined]
        yield tc


def upload(client: TestClient, *paths: Path, name: str | None = None):
    files = [("files", (name or p.name, p.read_bytes(), "application/pdf")) for p in paths]
    return client.post("/api/documents/upload", files=files)


def wait_job(client: TestClient, aid: str, timeout: float = 120) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        a = client.get(f"/api/analysis/{aid}").json()
        if a["status"] in TERMINAL:
            return a
        time.sleep(0.1)
    raise AssertionError(f"job {aid} did not finish in {timeout}s")


def wait_doc(client: TestClient, doc_id: str, timeout: float = 120) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        d = client.get(f"/api/documents/{doc_id}").json()
        if d["status"] in ("ready", "failed"):
            return d
        time.sleep(0.1)
    raise AssertionError(f"document {doc_id} did not finish")


def upload_and_wait(client: TestClient, path: Path) -> dict:
    r = upload(client, path)
    assert r.status_code == 202, r.text
    item = r.json()["results"][0]
    assert item["outcome"] in ("accepted", "duplicate"), item
    return wait_doc(client, item["document"]["id"])


@pytest.fixture(scope="module")
def corpus(tmp_path_factory, pdfs, embedder):
    """A module-scoped app with the plant + legal (two-column) papers ingested for real. Read-only tests only."""
    storage = tmp_path_factory.mktemp("corpus") / "storage"
    s = make_settings(storage)
    llm = FakeLLMForTests()
    c = Container(s, llm=llm, embedder=embedder)
    app = create_app(s, c)
    with TestClient(app) as tc:
        tc.container = c  # type: ignore[attr-defined]
        tc.llm = llm  # type: ignore[attr-defined]
        tc.docs = {k: upload_and_wait(tc, pdfs[k]) for k in ("plant", "legal")}
        yield tc
