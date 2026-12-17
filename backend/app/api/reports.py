import csv
import io
import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import EvaluationMetric, EvaluationResult, EvaluationRun, ModelConfiguration, User

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _build_report_payload(db: Session, evaluation_id: uuid.UUID) -> dict[str, Any]:
    run = db.get(EvaluationRun, evaluation_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation run not found")

    metrics = list(db.scalars(select(EvaluationMetric).where(EvaluationMetric.evaluation_run_id == run.id)))
    results = list(db.scalars(select(EvaluationResult).where(EvaluationResult.evaluation_run_id == run.id)))
    models_map = {m.id: m.display_name for m in db.scalars(select(ModelConfiguration))}

    return {
        "evaluation_id": str(run.id),
        "status": run.status,
        "total_tasks": run.total_tasks,
        "completed_tasks": run.completed_tasks,
        "model_summaries": [
            {
                "model_name": models_map.get(m.model_config_id, "Unknown"),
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
        "failed_cases": [
            {
                "model_name": r.model_name,
                "question": r.question,
                "generated_sql": r.generated_sql,
                "error_message": r.error_message,
            }
            for r in results
            if not r.execution_accuracy
        ],
    }


@router.get("/{evaluation_id}")
def get_report(
    evaluation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    return _build_report_payload(db, evaluation_id)


@router.get("/{evaluation_id}/export")
def export_report(
    evaluation_id: uuid.UUID,
    format: str = Query("json", pattern="^(csv|json|pdf)$"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    payload = _build_report_payload(db, evaluation_id)

    if format == "json":
        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=report_{evaluation_id}.json"},
        )

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "model_name",
                "execution_accuracy",
                "exact_match_ast",
                "syntax_validity_rate",
                "execution_success_rate",
                "schema_linking_accuracy",
                "hallucination_rate",
                "avg_overall_score",
                "estimated_cost_usd",
            ]
        )
        for m in payload["model_summaries"]:
            writer.writerow(
                [
                    m["model_name"],
                    m["execution_accuracy"],
                    m["exact_match_ast"],
                    m["syntax_validity_rate"],
                    m["execution_success_rate"],
                    m["schema_linking_accuracy"],
                    m["hallucination_rate"],
                    m["avg_overall_score"],
                    m["estimated_cost_usd"],
                ]
            )
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=report_{evaluation_id}.csv"},
        )

    # PDF export via ReportLab
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf, pagesize=letter)
    y = 750
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"SQL-EvalForge Evaluation Report")
    y -= 24
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Run ID: {payload['evaluation_id']} | Status: {payload['status']}")
    y -= 28

    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Model Summaries")
    y -= 18
    c.setFont("Helvetica", 10)
    for m in payload["model_summaries"]:
        line = (
            f"{m['model_name']}: ExecAcc={m['execution_accuracy']:.2%}, "
            f"Overall={m['avg_overall_score']:.2%}, Cost=${m['estimated_cost_usd']:.4f}"
        )
        c.drawString(50, y, line)
        y -= 16
        if y < 60:
            c.showPage()
            y = 750

    c.save()
    pdf_buf.seek(0)
    return StreamingResponse(
        pdf_buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=report_{evaluation_id}.pdf"},
    )
