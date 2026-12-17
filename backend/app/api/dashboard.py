from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import (
    DatabaseConnection,
    Dataset,
    EvaluationMetric,
    EvaluationRun,
    ModelConfiguration,
    TestCase,
    User,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
def get_dashboard_stats(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> dict[str, Any]:
    total_datasets = db.scalar(select(func.count(Dataset.id))) or 0
    total_test_cases = db.scalar(select(func.count(TestCase.id))) or 0
    total_models = db.scalar(select(func.count(ModelConfiguration.id))) or 0
    total_runs = db.scalar(select(func.count(EvaluationRun.id))) or 0
    total_databases = db.scalar(select(func.count(DatabaseConnection.id))) or 0
    avg_accuracy = db.scalar(select(func.avg(EvaluationMetric.execution_accuracy))) or 0.0

    recent_runs = list(
        db.scalars(select(EvaluationRun).order_by(EvaluationRun.started_at.desc().nullslast()).limit(10))
    )

    return {
        "kpis": {
            "total_datasets": total_datasets,
            "total_test_cases": total_test_cases,
            "total_models": total_models,
            "total_runs": total_runs,
            "total_databases": total_databases,
            "avg_execution_accuracy": round(float(avg_accuracy), 4),
        },
        "recent_runs": [
            {
                "id": str(r.id),
                "status": r.status,
                "total_tasks": r.total_tasks,
                "completed_tasks": r.completed_tasks,
                "started_at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in recent_runs
        ],
    }
