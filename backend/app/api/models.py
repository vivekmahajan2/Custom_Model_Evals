import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import encrypt_secret
from app.models import EvaluationMetric, ModelConfiguration, User

router = APIRouter(prefix="/api/models", tags=["models"])


class ModelCreate(BaseModel):
    display_name: str
    provider: str = "openrouter"
    model_slug: str
    temperature: float = 0.0
    max_tokens: int = 1024
    input_cost_per_1m: float = 0.0
    output_cost_per_1m: float = 0.0
    api_key: Optional[str] = None
    is_active: bool = True


class ModelUpdate(BaseModel):
    display_name: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    input_cost_per_1m: Optional[float] = None
    output_cost_per_1m: Optional[float] = None
    api_key: Optional[str] = None
    is_active: Optional[bool] = None


class ModelCompareRequest(BaseModel):
    model_ids: list[uuid.UUID] = []
    evaluation_run_id: Optional[uuid.UUID] = None


@router.get("")
def list_models(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    models = list(db.scalars(select(ModelConfiguration).order_by(ModelConfiguration.display_name)))
    return [
        {
            "id": str(m.id),
            "display_name": m.display_name,
            "provider": m.provider,
            "model_slug": m.model_slug,
            "temperature": m.temperature,
            "max_tokens": m.max_tokens,
            "input_cost_per_1m": m.input_cost_per_1m,
            "output_cost_per_1m": m.output_cost_per_1m,
            "has_custom_api_key": bool(m.encrypted_api_key),
            "is_active": m.is_active,
        }
        for m in models
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_model(
    payload: ModelCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    m = ModelConfiguration(
        display_name=payload.display_name,
        provider=payload.provider,
        model_slug=payload.model_slug,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        input_cost_per_1m=payload.input_cost_per_1m,
        output_cost_per_1m=payload.output_cost_per_1m,
        encrypted_api_key=encrypt_secret(payload.api_key) if payload.api_key else None,
        is_active=payload.is_active,
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return {"id": str(m.id), "display_name": m.display_name, "model_slug": m.model_slug}


@router.put("/{model_id}")
def update_model(
    model_id: uuid.UUID,
    payload: ModelUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    m = db.get(ModelConfiguration, model_id)
    if m is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model configuration not found")

    if payload.display_name is not None:
        m.display_name = payload.display_name
    if payload.temperature is not None:
        m.temperature = payload.temperature
    if payload.max_tokens is not None:
        m.max_tokens = payload.max_tokens
    if payload.input_cost_per_1m is not None:
        m.input_cost_per_1m = payload.input_cost_per_1m
    if payload.output_cost_per_1m is not None:
        m.output_cost_per_1m = payload.output_cost_per_1m
    if payload.api_key is not None:
        m.encrypted_api_key = encrypt_secret(payload.api_key) if payload.api_key else None
    if payload.is_active is not None:
        m.is_active = payload.is_active

    db.commit()
    return {"id": str(m.id), "display_name": m.display_name, "is_active": m.is_active}


@router.post("/compare")
def compare_models(
    payload: ModelCompareRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    stmt = select(EvaluationMetric)
    if payload.evaluation_run_id:
        stmt = stmt.where(EvaluationMetric.evaluation_run_id == payload.evaluation_run_id)
    if payload.model_ids:
        stmt = stmt.where(EvaluationMetric.model_config_id.in_(payload.model_ids))

    metrics = list(db.scalars(stmt))
    models_map = {m.id: m for m in db.scalars(select(ModelConfiguration))}

    return [
        {
            "evaluation_run_id": str(m.evaluation_run_id),
            "model_config_id": str(m.model_config_id),
            "model_name": models_map[m.model_config_id].display_name if m.model_config_id in models_map else "Unknown",
            "execution_accuracy": m.execution_accuracy,
            "exact_match_string": m.exact_match_string,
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
    ]
