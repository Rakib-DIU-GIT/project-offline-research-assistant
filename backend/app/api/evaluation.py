from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response

from app.core.deps import Container, get_container
from app.core.errors import NotFoundError, ValidationFailure
from app.evaluation.export import run_to_csv, run_to_json
from app.evaluation.runner import run_evaluation
from app.schemas.requests import EvaluationRunRequest, RatingRequest
from app.utils.files import utcnow_iso

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.post("/run", status_code=202)
def run(body: EvaluationRunRequest, c: Container = Depends(get_container)) -> dict[str, str]:
    if not c.docs.list("ready"):
        raise ValidationFailure("There are no ready documents to evaluate against.")
    aid = c.jobs.create("evaluation", [], body.dataset.name, {"k_values": body.k_values, "run_generation": body.run_generation,
                                                               "num_questions": len(body.dataset.questions)})
    c.jobs.submit(aid, lambda ctx: run_evaluation(ctx, c, body), pool="query")
    return {"analysis_id": aid}


@router.get("/results")
def list_runs(c: Container = Depends(get_container)):
    return [
        {"id": r["id"], "dataset_name": r["dataset_name"], "created_at": r["created_at"], "k_values": r["k_values"],
         "run_generation": r["run_generation"], "num_questions": len(r["per_question"]), "metrics": r["metrics"]}
        for r in c.evals.list_runs()
    ]


@router.get("/results/aggregate")
def aggregate(c: Container = Depends(get_container)):
    return c.evals.aggregate()


@router.get("/results/{run_id}")
def get_run(run_id: str, c: Container = Depends(get_container)):
    run = c.evals.get_run(run_id)
    if not run:
        raise NotFoundError("Evaluation run not found.")
    return run


@router.get("/results/{run_id}/export")
def export_run(run_id: str, format: str = Query("json", pattern="^(csv|json)$"), c: Container = Depends(get_container)):  # noqa: A002
    run = c.evals.get_run(run_id)
    if not run:
        raise NotFoundError("Evaluation run not found.")
    if format == "csv":
        body, media = run_to_csv(run), "text/csv; charset=utf-8"
    else:
        body, media = run_to_json(run), "application/json"
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="evaluation-{run_id[:8]}.{format}"'})


@router.post("/ratings")
def rate(body: RatingRequest, c: Container = Depends(get_container)):
    a = c.analyses.get(body.analysis_id)
    if not a:
        raise NotFoundError("Analysis not found.")
    if a["kind"] not in ("literature_review", "research_gaps"):
        raise ValidationFailure("Only literature_review and research_gaps analyses can be rated.")
    if a["status"] != "completed":
        raise ValidationFailure("Only completed analyses can be rated.")
    return c.evals.upsert_rating(body.analysis_id, a["kind"], body.score, body.notes, utcnow_iso())


@router.get("/ratings")
def ratings(c: Container = Depends(get_container)):
    return c.evals.list_ratings()
