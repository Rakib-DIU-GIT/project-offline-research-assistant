"""Documents, chunks and stored vectors."""

from __future__ import annotations

from typing import Any

import numpy as np

from app.repositories.db import Database, dumps, loads

JSON_FIELDS = {"authors": [], "keywords": [], "error": None, "sections": [], "ingest_stats": {}}
DOC_COLUMNS = ["id", "filename", "stored_name", "title", "authors", "year", "abstract", "keywords", "keywords_source", "page_count", "num_chunks", "num_tokens", "num_references", "size_bytes", "content_hash", "status", "error", "used_ocr", "uploaded_at", "processed_at", "ingest_job_id", "processing_ms", "sections", "refs", "ingest_stats"]


def _doc(row) -> dict[str, Any]:
    d = dict(row)
    for k, default in JSON_FIELDS.items():
        d[k] = loads(d.get(k), default)
    d["references"] = loads(d.pop("refs"), [])
    d["used_ocr"] = bool(d["used_ocr"])
    return d


class DocumentRepo:
    def __init__(self, db: Database):
        self.db = db

    # ---- documents ----
    def insert(self, doc: dict[str, Any]) -> None:
        values = {c: doc.get(c) for c in DOC_COLUMNS if c in doc}
        self._encode(values)
        cols = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        with self.db.connect() as c:
            c.execute(f"INSERT INTO documents ({cols}) VALUES ({marks})", list(values.values()))

    def update(self, doc_id: str, **fields: Any) -> None:
        if not fields:
            return
        if "references" in fields:
            fields["refs"] = fields.pop("references")
        self._encode(fields)
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self.db.connect() as c:
            c.execute(f"UPDATE documents SET {sets} WHERE id = ?", [*fields.values(), doc_id])

    @staticmethod
    def _encode(values: dict[str, Any]) -> None:
        for k in list(values):
            if k in JSON_FIELDS or k == "refs":
                values[k] = None if (k == "error" and values[k] is None) else dumps(values[k])
            elif k == "used_ocr":
                values[k] = int(bool(values[k]))

    def get(self, doc_id: str) -> dict[str, Any] | None:
        with self.db.connect() as c:
            row = c.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return _doc(row) if row else None

    def get_by_hash(self, content_hash: str) -> dict[str, Any] | None:
        with self.db.connect() as c:
            row = c.execute("SELECT * FROM documents WHERE content_hash = ?", (content_hash,)).fetchone()
        return _doc(row) if row else None

    def list(self, status: str | None = None) -> list[dict[str, Any]]:
        sql, args = "SELECT * FROM documents", []
        if status:
            sql += " WHERE status = ?"
            args.append(status)
        sql += " ORDER BY uploaded_at DESC, rowid DESC"
        with self.db.connect() as c:
            return [_doc(r) for r in c.execute(sql, args).fetchall()]

    def get_many(self, ids: list[str]) -> list[dict[str, Any]]:
        if not ids:
            return []
        with self.db.connect() as c:
            rows = c.execute(f"SELECT * FROM documents WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()
        by_id = {r["id"]: _doc(r) for r in rows}
        return [by_id[i] for i in ids if i in by_id]

    def delete(self, doc_id: str) -> None:
        with self.db.connect() as c:
            c.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    def counts(self) -> dict[str, int]:
        with self.db.connect() as c:
            rows = c.execute("SELECT status, COUNT(*) n FROM documents GROUP BY status").fetchall()
        out = {r["status"]: r["n"] for r in rows}
        out["total"] = sum(out.values())
        return out

    # ---- chunks ----
    def replace_chunks(self, doc_id: str, chunks: list[dict[str, Any]], vectors: np.ndarray) -> tuple[list[int], list[int]]:
        """Atomically swap a document's chunks + vectors. Returns (old_ids, new_ids)."""
        new_ids: list[int] = []
        with self.db.connect() as c:
            old_ids = [r["id"] for r in c.execute("SELECT id FROM chunks WHERE document_id = ?", (doc_id,))]
            c.execute("DELETE FROM chunk_vectors WHERE chunk_id IN (SELECT id FROM chunks WHERE document_id = ?)", (doc_id,))
            c.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))
            for i, ch in enumerate(chunks):
                cur = c.execute(
                    "INSERT INTO chunks (document_id, chunk_index, text, page_start, page_end, section, token_count, char_start, char_end)"
                    " VALUES (?,?,?,?,?,?,?,?,?)",
                    (doc_id, ch["index"], ch["text"], ch["page_start"], ch["page_end"], ch["section"],
                     ch["token_count"], ch["char_start"], ch["char_end"]),
                )
                cid = int(cur.lastrowid)
                new_ids.append(cid)
                c.execute("INSERT INTO chunk_vectors (chunk_id, vector) VALUES (?, ?)",
                          (cid, np.asarray(vectors[i], dtype=np.float32).tobytes()))
        return old_ids, new_ids

    def chunk_ids(self, doc_id: str) -> list[int]:
        with self.db.connect() as c:
            return [r["id"] for r in c.execute("SELECT id FROM chunks WHERE document_id = ? ORDER BY chunk_index", (doc_id,))]

    def chunk_ids_for_docs(self, doc_ids: list[str]) -> list[int]:
        if not doc_ids:
            return []
        with self.db.connect() as c:
            rows = c.execute(f"SELECT id FROM chunks WHERE document_id IN ({','.join('?' * len(doc_ids))})", doc_ids)
            return [r["id"] for r in rows]

    def delete_chunks(self, doc_id: str) -> list[int]:
        with self.db.connect() as c:
            ids = [r["id"] for r in c.execute("SELECT id FROM chunks WHERE document_id = ?", (doc_id,))]
            c.execute("DELETE FROM chunk_vectors WHERE chunk_id IN (SELECT id FROM chunks WHERE document_id = ?)", (doc_id,))
            c.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))
        return ids

    def get_chunk(self, chunk_id: int) -> dict[str, Any] | None:
        with self.db.connect() as c:
            row = c.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
        return dict(row) if row else None

    def get_chunks(self, ids: list[int]) -> dict[int, dict[str, Any]]:
        if not ids:
            return {}
        out: dict[int, dict[str, Any]] = {}
        with self.db.connect() as c:
            for i in range(0, len(ids), 500):
                part = ids[i : i + 500]
                for r in c.execute(f"SELECT * FROM chunks WHERE id IN ({','.join('?' * len(part))})", part):
                    out[r["id"]] = dict(r)
        return out

    def chunks_for_doc(self, doc_id: str) -> list[dict[str, Any]]:
        with self.db.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM chunks WHERE document_id = ? ORDER BY chunk_index", (doc_id,))]

    def count_chunks(self) -> int:
        with self.db.connect() as c:
            return int(c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])

    def stats(self, doc_ids: list[str]) -> dict[str, int]:
        if not doc_ids:
            return {"documents": 0, "chunks": 0, "tokens": 0}
        with self.db.connect() as c:
            r = c.execute(
                f"SELECT COUNT(*) n, COALESCE(SUM(token_count),0) t FROM chunks WHERE document_id IN ({','.join('?' * len(doc_ids))})",
                doc_ids,
            ).fetchone()
        return {"documents": len(doc_ids), "chunks": int(r["n"]), "tokens": int(r["t"])}

    def get_vectors(self, ids: list[int]) -> dict[int, np.ndarray]:
        out: dict[int, np.ndarray] = {}
        if not ids:
            return out
        with self.db.connect() as c:
            for i in range(0, len(ids), 500):
                part = ids[i : i + 500]
                for r in c.execute(f"SELECT chunk_id, vector FROM chunk_vectors WHERE chunk_id IN ({','.join('?' * len(part))})", part):
                    out[r["chunk_id"]] = np.frombuffer(r["vector"], dtype=np.float32)
        return out

    def iter_all_vectors(self) -> tuple[np.ndarray, np.ndarray]:
        with self.db.connect() as c:
            rows = c.execute("SELECT chunk_id, vector FROM chunk_vectors ORDER BY chunk_id").fetchall()
        if not rows:
            return np.zeros(0, dtype=np.int64), np.zeros((0, 0), dtype=np.float32)
        ids = np.array([r["chunk_id"] for r in rows], dtype=np.int64)
        mat = np.vstack([np.frombuffer(r["vector"], dtype=np.float32) for r in rows])
        return ids, mat
