"""Evaluation runs and manual ratings."""

from __future__ import annotations

from typing import Any

from app.repositories.db import Database, dumps, loads


class EvaluationRepo:
    def __init__(self, db: Database):
        self.db = db

    def save_run(self, run: dict[str, Any]) -> None:
        with self.db.connect() as c:
            c.execute(
                "INSERT OR REPLACE INTO evaluation_runs (id, dataset_name, created_at, run) VALUES (?,?,?,?)",
                (run["id"], run["dataset_name"], run["created_at"], dumps(run)),
            )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self.db.connect() as c:
            row = c.execute("SELECT run FROM evaluation_runs WHERE id = ?", (run_id,)).fetchone()
        return loads(row["run"]) if row else None

    def list_runs(self) -> list[dict[str, Any]]:
        with self.db.connect() as c:
            rows = c.execute("SELECT run FROM evaluation_runs ORDER BY created_at DESC, rowid DESC").fetchall()
        return [loads(r["run"]) for r in rows]

    def delete_all_runs(self) -> int:
        with self.db.connect() as c:
            return c.execute("DELETE FROM evaluation_runs").rowcount

    def upsert_rating(self, analysis_id: str, kind: str, score: int, notes: str | None, created_at: str) -> dict[str, Any]:
        with self.db.connect() as c:
            c.execute(
                "INSERT INTO ratings (analysis_id, kind, score, notes, created_at) VALUES (?,?,?,?,?)"
                " ON CONFLICT(analysis_id) DO UPDATE SET score=excluded.score, notes=excluded.notes, created_at=excluded.created_at",
                (analysis_id, kind, score, notes, created_at),
            )
            row = c.execute("SELECT * FROM ratings WHERE analysis_id = ?", (analysis_id,)).fetchone()
        return dict(row)

    def list_ratings(self) -> list[dict[str, Any]]:
        with self.db.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM ratings ORDER BY id DESC")]

    def aggregate(self) -> dict[str, Any]:
        with self.db.connect() as c:
            rate = {
                r["kind"]: {"n": r["n"], "mean": r["m"]}
                for r in c.execute("SELECT kind, COUNT(*) n, AVG(score) m FROM ratings GROUP BY kind")
            }
            ing = c.execute("SELECT COUNT(*) n, AVG(processing_ms) m FROM documents WHERE processing_ms IS NOT NULL AND status='ready'").fetchone()
            q = c.execute(
                "SELECT COUNT(*) n, AVG(elapsed_ms) m FROM analyses WHERE status='completed' AND kind IN"
                " ('chat','summary','literature_review','research_gaps','comparison') AND elapsed_ms IS NOT NULL"
            ).fetchone()
        return {
            "literature_review": rate.get("literature_review"),
            "research_gaps": rate.get("research_gaps"),
            "ingestion": {"n": ing["n"], "mean_ms": ing["m"]} if ing["n"] else None,
            "query_latency": {"n": q["n"], "mean_ms": q["m"]} if q["n"] else None,
        }
