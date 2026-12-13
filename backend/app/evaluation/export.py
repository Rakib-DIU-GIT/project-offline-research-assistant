"""CSV / JSON export of an evaluation run."""

from __future__ import annotations

import csv
import io
import json
from typing import Any


def run_to_json(run: dict[str, Any]) -> str:
    return json.dumps(run, ensure_ascii=False, indent=2)


def run_to_csv(run: dict[str, Any]) -> str:
    ks = [str(k) for k in run["k_values"]]
    cols = (["question_id", "status"] + [f"precision@{k}" for k in ks] + [f"recall@{k}" for k in ks]
            + ["reciprocal_rank", "retrieval_ms", "generation_ms", "faithfulness", "citation_accuracy", "source_coverage", "topic_coverage"])
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)

    def val(v: Any) -> Any:
        return "" if v is None else (round(v, 4) if isinstance(v, float) else v)

    for q in run["per_question"]:
        p, r = q.get("precision_at_k") or {}, q.get("recall_at_k") or {}
        w.writerow([q["id"], q["status"], *[val(p.get(k)) for k in ks], *[val(r.get(k)) for k in ks], val(q.get("reciprocal_rank")),
                    val(q.get("retrieval_ms")), val(q.get("generation_ms")), val(q.get("faithfulness")),
                    val(q.get("citation_accuracy")), val(q.get("source_coverage")), val(q.get("topic_coverage"))])
    m = run["metrics"]
    w.writerow(["MEAN", "", *[val(m["precision_at_k"].get(k)) for k in ks], *[val(m["recall_at_k"].get(k)) for k in ks], val(m["mrr"]),
                val(m["mean_retrieval_ms"]), val(m["mean_generation_ms"]), val(m["answer_faithfulness"]),
                val(m["citation_accuracy"]), val(m["source_coverage"]), val(m["topic_coverage"])])
    return buf.getvalue()
