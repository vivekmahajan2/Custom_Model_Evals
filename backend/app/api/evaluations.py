import csv
import io
import uuid
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models import EvaluationMetric, EvaluationResult, EvaluationRun, TestCase, User
from app.tasks.eval_tasks import execute_evaluation_run, run_evaluation_batch_task

router = APIRouter(prefix="/api/evaluations", tags=["evaluations"])


class EvaluationRunRequest(BaseModel):
    dataset_version_id: uuid.UUID
    model_ids: list[uuid.UUID]
    config: dict[str, Any] = {}


def _dispatch_run(run_id: str, background_tasks: BackgroundTasks) -> None:
    settings = get_settings()
    if settings.CELERY_TASK_ALWAYS_EAGER:
        background_tasks.add_task(execute_evaluation_run, run_id)
        return
    try:
        run_evaluation_batch_task.delay(run_id)
    except Exception:
        # Fallback to FastAPI BackgroundTasks if Redis/Celery broker is unavailable
        background_tasks.add_task(execute_evaluation_run, run_id)


@router.post("/run", status_code=status.HTTP_202_ACCEPTED)
def start_evaluation(
    payload: EvaluationRunRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    tc_count = db.scalar(
        select(func.count(TestCase.id)).where(TestCase.dataset_version_id == payload.dataset_version_id)
    ) or 0
    total_tasks = tc_count * len(payload.model_ids)

    config_json = dict(payload.config)
    config_json["model_ids"] = [str(m) for m in payload.model_ids]

    run = EvaluationRun(
        dataset_version_id=payload.dataset_version_id,
        status="pending",
        total_tasks=total_tasks,
        completed_tasks=0,
        config_json=config_json,
        created_by=current_user.id,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    _dispatch_run(str(run.id), background_tasks)
    return {"id": str(run.id), "status": run.status, "total_tasks": run.total_tasks}


@router.get("")
def list_evaluations(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    runs = list(db.scalars(select(EvaluationRun).order_by(EvaluationRun.started_at.desc().nullslast())))
    return [
        {
            "id": str(r.id),
            "dataset_version_id": str(r.dataset_version_id),
            "status": r.status,
            "total_tasks": r.total_tasks,
            "completed_tasks": r.completed_tasks,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "error_message": r.error_message,
        }
        for r in runs
    ]


@router.get("/{evaluation_id}")
def get_evaluation(
    evaluation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    run = db.get(EvaluationRun, evaluation_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation run not found")

    metrics = list(db.scalars(select(EvaluationMetric).where(EvaluationMetric.evaluation_run_id == run.id)))
    return {
        "id": str(run.id),
        "dataset_version_id": str(run.dataset_version_id),
        "status": run.status,
        "total_tasks": run.total_tasks,
        "completed_tasks": run.completed_tasks,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "error_message": run.error_message,
        "metrics": [
            {
                "model_config_id": str(m.model_config_id),
                "execution_accuracy": m.execution_accuracy,
                "exact_match_ast": m.exact_match_ast,
                "syntax_validity_rate": m.syntax_validity_rate,
                "execution_success_rate": m.execution_success_rate,
                "schema_linking_accuracy": m.schema_linking_accuracy,
                "hallucination_rate": m.hallucination_rate,
                "avg_generation_latency_ms": m.avg_generation_latency_ms,
                "avg_execution_latency_ms": m.avg_execution_latency_ms,
                "estimated_cost_usd": m.estimated_cost_usd,
                "avg_overall_score": m.avg_overall_score,
            }
            for m in metrics
        ],
    }


@router.get("/{evaluation_id}/results")
def get_evaluation_results(
    evaluation_id: uuid.UUID,
    filter_type: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    stmt = select(EvaluationResult).where(EvaluationResult.evaluation_run_id == evaluation_id)
    results = list(db.scalars(stmt.order_by(EvaluationResult.created_at)))

    out = []
    for r in results:
        if filter_type == "correct" and not r.execution_accuracy:
            continue
        if filter_type == "incorrect" and r.execution_accuracy:
            continue
        if filter_type == "syntax_error" and r.syntax_valid:
            continue
        if filter_type == "execution_error" and r.execution_success:
            continue
        out.append(
            {
                "id": str(r.id),
                "test_case_id": str(r.test_case_id),
                "model_config_id": str(r.model_config_id),
                "model_name": r.model_name,
                "question": r.question,
                "db_id": r.db_id,
                "generated_sql": r.generated_sql,
                "reference_sql": r.reference_sql,
                "generated_result_json": r.generated_result_json,
                "expected_result_json": r.expected_result_json,
                "syntax_valid": r.syntax_valid,
                "execution_success": r.execution_success,
                "execution_accuracy": r.execution_accuracy,
                "exact_match_string": r.exact_match_string,
                "exact_match_ast": r.exact_match_ast,
                "schema_linking_score": r.schema_linking_score,
                "hallucinated_references_json": r.hallucinated_references_json,
                "generation_latency_ms": r.generation_latency_ms,
                "execution_latency_ms": r.execution_latency_ms,
                "estimated_cost_usd": r.estimated_cost_usd,
                "error_message": r.error_message,
                "overall_score": r.overall_score,
            }
        )
    return out


@router.post("/{evaluation_id}/cancel")
def cancel_evaluation(
    evaluation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    run = db.get(EvaluationRun, evaluation_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation run not found")
    run.status = "cancelled"
    db.commit()
    return {"id": str(run.id), "status": run.status}


@router.post("/{evaluation_id}/resume")
def resume_evaluation(
    evaluation_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    run = db.get(EvaluationRun, evaluation_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation run not found")
    run.status = "pending"
    db.commit()
    _dispatch_run(str(run.id), background_tasks)
    return {"id": str(run.id), "status": run.status}


@router.get("/{evaluation_id}/download")
def download_evaluation_results(
    evaluation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    results = list(db.scalars(select(EvaluationResult).where(EvaluationResult.evaluation_run_id == evaluation_id)))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "model_name",
            "question",
            "generated_sql",
            "reference_sql",
            "syntax_valid",
            "execution_success",
            "execution_accuracy",
            "overall_score",
            "error_message",
        ]
    )
    for r in results:
        writer.writerow(
            [
                r.model_name,
                r.question,
                r.generated_sql,
                r.reference_sql,
                r.syntax_valid,
                r.execution_success,
                r.execution_accuracy,
                r.overall_score,
                r.error_message,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=evaluation_{evaluation_id}.csv"},
    )
