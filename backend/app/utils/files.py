"""Safe file naming and path handling."""

from __future__ import annotations

import hashlib
import re
import unicodedata
import uuid
from datetime import UTC, datetime
from pathlib import Path

from app.core.errors import AppError

_BAD = re.compile(r"[^\w.\- ()\[\]]+", re.UNICODE)


def new_id() -> str:
    return uuid.uuid4().hex


def utcnow_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sanitize_display_filename(name: str | None, default: str = "document.pdf") -> str:
    """Display-only name: no directories, no control chars, bounded length. Never used as a path."""
    if not name:
        return default
    name = name.replace("\\", "/").split("/")[-1]
    name = unicodedata.normalize("NFKC", name)
    name = "".join(ch for ch in name if ch.isprintable())
    name = _BAD.sub("_", name).strip(" .")
    if not name:
        return default
    if len(name) > 150:
        stem, dot, ext = name.rpartition(".")
        name = (stem[:140] + dot + ext) if dot and len(ext) <= 8 else name[:150]
    return name


def filename_stem(name: str) -> str:
    return Path(name).stem or name


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def safe_join(base: Path, *parts: str) -> Path:
    """Resolve a path and make sure it stays inside `base` (path traversal / symlink protection)."""
    base_r = base.resolve()
    target = base_r.joinpath(*parts).resolve()
    if base_r != target and base_r not in target.parents:
        raise AppError("Invalid file path.", code="invalid_path", status_code=400)
    return target
