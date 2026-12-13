"""Ollama client behaviour against a mocked HTTP transport (real client code), config/offline env, file utils."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import httpx
import pytest

from app.core.errors import AppError, LLMModelMissing, LLMUnavailable
from app.rag.json_utils import parse_json_loose
from app.rag.llm import OllamaClient
from app.utils.files import safe_join, sanitize_display_filename
from tests.conftest import make_settings


def make_client(tmp_path, handler) -> OllamaClient:
    c = OllamaClient(make_settings(tmp_path, llm_model="llama3.2:3b"))
    c._http = httpx.Client(transport=httpx.MockTransport(handler), base_url=c.base_url)
    return c


def ndjson(*objs) -> bytes:
    return ("\n".join(json.dumps(o) for o in objs) + "\n").encode()


def test_streaming_chat_collects_tokens_and_stats(tmp_path):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, content=ndjson(
            {"message": {"content": "Hel"}, "done": False}, {"message": {"content": "lo"}, "done": False},
            {"message": {"content": ""}, "done": True, "eval_count": 2, "eval_duration": 1_000_000_000}))

    c = make_client(tmp_path, handler)
    tokens = []
    res = c.chat([{"role": "user", "content": "hi"}], format={"type": "object"}, num_predict=50, on_token=tokens.append)
    assert res.text == "Hello" and tokens == ["Hel", "lo"] and res.eval_count == 2 and res.eval_s == 1.0
    body = seen["body"]
    assert body["stream"] is True and body["model"] == "llama3.2:3b" and body["format"] == {"type": "object"}
    assert body["options"]["num_predict"] == 50 and body["options"]["num_ctx"] == 8192


def test_cancel_check_aborts_stream(tmp_path):
    c = make_client(tmp_path, lambda r: httpx.Response(200, content=ndjson(*[{"message": {"content": "x"}, "done": False}] * 5)))
    calls = []

    def check():
        calls.append(1)
        if len(calls) == 3:
            raise RuntimeError("cancelled")

    with pytest.raises(RuntimeError):
        c.chat([{"role": "user", "content": "hi"}], check_cancel=check)
    assert len(calls) == 3


def test_connection_refused_is_llm_unavailable_with_commands(tmp_path):
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMUnavailable) as e:
        make_client(tmp_path, handler).chat([{"role": "user", "content": "hi"}])
    assert e.value.status_code == 503 and e.value.code == "llm_unavailable"
    assert "ollama serve" in e.value.message and "ollama pull llama3.2:3b" in e.value.message


def test_missing_model_is_llm_model_missing(tmp_path):
    c = make_client(tmp_path, lambda r: httpx.Response(404, json={"error": "model 'llama3.2:3b' not found"}))
    with pytest.raises(LLMModelMissing) as e:
        c.chat([{"role": "user", "content": "hi"}])
    assert "ollama pull llama3.2:3b" in e.value.message
    c2 = make_client(tmp_path, lambda r: httpx.Response(200, content=ndjson({"error": "model 'x' not found"})))
    with pytest.raises(LLMModelMissing):
        c2.chat([{"role": "user", "content": "hi"}])


def test_server_error_and_timeout(tmp_path):
    with pytest.raises(AppError) as e:
        make_client(tmp_path, lambda r: httpx.Response(500, text="boom")).chat([{"role": "user", "content": "hi"}])
    assert e.value.code == "llm_error"

    def slow(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(AppError) as e2:
        make_client(tmp_path, slow).chat([{"role": "user", "content": "hi"}])
    assert e2.value.code == "llm_timeout" and e2.value.status_code == 504


def test_health_reports_reachability_and_model(tmp_path, monkeypatch):
    c = make_client(tmp_path, lambda r: httpx.Response(200))
    monkeypatch.setattr(httpx, "get", lambda url, timeout=None: httpx.Response(200, json={"models": [{"name": "llama3.2:3b"}]}, request=httpx.Request("GET", url)))
    assert c.health()["reachable"] and c.health()["model_available"]
    monkeypatch.setattr(httpx, "get", lambda url, timeout=None: httpx.Response(200, json={"models": [{"name": "other:1b"}]}, request=httpx.Request("GET", url)))
    h = c.health()
    assert h["reachable"] and not h["model_available"] and "ollama pull" in h["error"]
    with pytest.raises(LLMModelMissing):
        c.ensure_ready()

    def down(url, timeout=None):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", down)
    assert c.health()["reachable"] is False
    with pytest.raises(LLMUnavailable):
        c.ensure_ready()


@pytest.mark.parametrize("raw,expected", [
    ('{"a": 1}', {"a": 1}),
    ('```json\n{"a": 1}\n```', {"a": 1}),
    ('Sure! Here you go: {"a": [1, 2,]} hope it helps', {"a": [1, 2]}),
    ('{"a": "truncated', None),
])
def test_parse_json_loose(raw, expected):
    if expected is None:
        with pytest.raises(ValueError):
            parse_json_loose(raw)
    else:
        assert parse_json_loose(raw) == expected


# ------------------------------------------------------------------ files / config


def test_safe_join_blocks_traversal_and_symlinks(tmp_path):
    base = tmp_path / "pdfs"
    base.mkdir()
    assert safe_join(base, "abc.pdf") == (base / "abc.pdf").resolve()
    for bad in ("../secret.txt", "../../etc/passwd", "/etc/passwd", "a/../../b"):
        with pytest.raises(AppError):
            safe_join(base, bad)
    outside = tmp_path / "outside.txt"
    outside.write_text("x")
    (base / "link.pdf").symlink_to(outside)
    with pytest.raises(AppError):
        safe_join(base, "link.pdf")


@pytest.mark.parametrize("raw,expected", [
    ("../../etc/passwd.pdf", "passwd.pdf"), ("C:\\Users\\me\\paper.pdf", "paper.pdf"), ("my paper (v2).pdf", "my paper (v2).pdf"),
    ("bad\x00name\n.pdf", "badname.pdf"), (None, "document.pdf"), ("...", "document.pdf"), ("<script>.pdf", "_script_.pdf"),
])
def test_sanitize_display_filename(raw, expected):
    assert sanitize_display_filename(raw) == expected


def test_offline_env_is_set_before_transformers_import():
    code = (
        "import os,sys;"
        "from app.core.config import Settings, apply_runtime_env;"
        "s=Settings(_env_file=None, offline_mode=True);apply_runtime_env(s);"
        "assert 'transformers' not in sys.modules and 'sentence_transformers' not in sys.modules;"
        "print(os.environ['HF_HUB_OFFLINE'], os.environ['TRANSFORMERS_OFFLINE'], os.environ['HF_HUB_DISABLE_TELEMETRY'])"
    )
    env = {k: v for k, v in os.environ.items() if k not in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")}
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=os.path.dirname(os.path.dirname(__file__)))
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["1", "1", "1"]


def test_settings_defaults_and_validation(tmp_path):
    s = make_settings(tmp_path)
    assert s.embedding_model_path.name == "BAAI__bge-small-en-v1.5" and s.chunk_size == 256 and s.chunk_overlap == 48
    assert s.storage_dir.is_absolute() and s.cors_origin_list == ["http://localhost:3000"] and s.max_upload_bytes == 50 * 1024 * 1024
    with pytest.raises(ValueError):
        make_settings(tmp_path, chunk_size=64, chunk_overlap=64)
