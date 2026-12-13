"""Analyses (jobs) and their persisted event log."""

from __future__ import annotations

from typing import Any

from app.repositories.db import Database, dumps, loads

TERMINAL = ("completed", "failed", "cancelled")


def _analysis(row) -> dict[str, Any]:
    d = dict(row)
    for k, default in (("document_ids", []), ("options", {}), ("error", None), ("stages", []), ("result", None)):
        d[k] = loads(d.get(k), default)
    return d


class AnalysisRepo:
    def __init__(self, db: Database):
        self.db = db

    def create(self, a: dict[str, Any]) -> None:
        with self.db.connect() as c:
            c.execute(
                "INSERT INTO analyses (id, kind, status, document_ids, query, options, created_at, stages)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (a["id"], a["kind"], a["status"], dumps(a["document_ids"]), a.get("query"),
                 dumps(a.get("options") or {}), a["created_at"], dumps(a.get("stages") or [])),
            )

    def update(self, analysis_id: str, **fields: Any) -> None:
        for k in ("document_ids", "options", "error", "stages", "result"):
            if k in fields:
                fields[k] = None if fields[k] is None else dumps(fields[k])
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self.db.connect() as c:
            c.execute(f"UPDATE analyses SET {sets} WHERE id = ?", [*fields.values(), analysis_id])

    def get(self, analysis_id: str) -> dict[str, Any] | None:
        with self.db.connect() as c:
            row = c.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
        return _analysis(row) if row else None

    def list(self, kind: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        sql, args = "SELECT * FROM analyses", []
        if kind:
            sql += " WHERE kind = ?"
            args.append(kind)
        sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        args.append(limit)
        with self.db.connect() as c:
            return [_analysis(r) for r in c.execute(sql, args)]

    def delete(self, analysis_id: str) -> None:
        with self.db.connect() as c:
            c.execute("DELETE FROM analysis_events WHERE analysis_id = ?", (analysis_id,))
            c.execute("DELETE FROM ratings WHERE analysis_id = ?", (analysis_id,))
            c.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))

    def delete_for_document(self, doc_id: str) -> list[str]:
        """Remove ingest analyses that belong exclusively to this document. Returns removed ids."""
        removed = []
        for a in self.list(kind="ingest", limit=10_000):
            if a["document_ids"] == [doc_id]:
                self.delete(a["id"])
                removed.append(a["id"])
        return removed

    def mark_interrupted(self) -> list[dict[str, Any]]:
        """Jobs left queued/running by a previous process. Returns their rows (pre-update)."""
        with self.db.connect() as c:
            rows = [_analysis(r) for r in c.execute("SELECT * FROM analyses WHERE status IN ('queued','running')")]
        return rows

    # ---- events ----
    def add_event(self, analysis_id: str, ev: dict[str, Any]) -> None:
        with self.db.connect() as c:
            c.execute(
                "INSERT INTO analysis_events (analysis_id, seq, ts, type, stage, elapsed_ms, data) VALUES (?,?,?,?,?,?,?)",
                (analysis_id, ev["seq"], ev["ts"], ev["type"], ev.get("stage"), ev.get("elapsed_ms"), dumps(ev.get("data") or {})),
            )

    def events_after(self, analysis_id: str, after_seq: int = 0) -> list[dict[str, Any]]:
        with self.db.connect() as c:
            rows = c.execute(
                "SELECT * FROM analysis_events WHERE analysis_id = ? AND seq > ? ORDER BY seq", (analysis_id, after_seq)
            ).fetchall()
        out = []
        for r in rows:
            ev = {"seq": r["seq"], "analysis_id": r["analysis_id"], "ts": r["ts"], "type": r["type"], "data": loads(r["data"], {})}
            if r["stage"]:
                ev["stage"] = r["stage"]
            if r["elapsed_ms"] is not None:
                ev["elapsed_ms"] = r["elapsed_ms"]
            out.append(ev)
        return out

    def max_seq(self, analysis_id: str) -> int:
        with self.db.connect() as c:
            r = c.execute("SELECT COALESCE(MAX(seq),0) m FROM analysis_events WHERE analysis_id = ?", (analysis_id,)).fetchone()
        return int(r["m"])

    def last_event(self, analysis_id: str) -> tuple[int, str] | None:
        with self.db.connect() as c:
            r = c.execute("SELECT seq, type FROM analysis_events WHERE analysis_id = ? ORDER BY seq DESC LIMIT 1", (analysis_id,)).fetchone()
        return (r["seq"], r["type"]) if r else None
