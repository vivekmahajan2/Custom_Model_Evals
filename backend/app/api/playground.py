import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import decrypt_secret
from app.models import DatabaseConnection, ModelConfiguration, User
from app.sandbox.executor import execute_postgres_readonly, execute_sqlite_readonly
from app.services.llm_provider import generate_sql_with_model
from app.services.schema_service import SchemaService

router = APIRouter(prefix="/api/playground", tags=["playground"])


class PlaygroundGenerateRequest(BaseModel):
    question: str
    db_id: str
    model_id: uuid.UUID


class PlaygroundExecuteRequest(BaseModel):
    db_id: str
    sql: str
    timeout_seconds: Optional[float] = None
    max_rows: Optional[int] = None


def _resolve_db_conn(db: Session, db_id: str) -> DatabaseConnection:
    conn = None
    try:
        conn = db.get(DatabaseConnection, uuid.UUID(db_id))
    except ValueError:
        conn = db.scalar(select(DatabaseConnection).where(DatabaseConnection.name == db_id))
    if conn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Database connection not found")
    return conn


@router.post("/generate")
def playground_generate(
    payload: PlaygroundGenerateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    conn = _resolve_db_conn(db, payload.db_id)
    model = db.get(ModelConfiguration, payload.model_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model configuration not found")

    dialect = "postgres" if conn.db_type == "postgresql" else "sqlite"
    if conn.schema_cache_json:
        graph = conn.schema_cache_json
    elif dialect == "sqlite" and conn.sqlite_file_path:
        graph = SchemaService.introspect_sqlite(conn.sqlite_file_path)
        conn.schema_cache_json = graph
        db.commit()
    else:
        graph = {"dialect": dialect, "tables": []}

    ddl_prompt = SchemaService.format_schema_for_prompt(graph)
    gen = generate_sql_with_model(model, payload.question, ddl_prompt, dialect=dialect)

    return {
        "sql": gen.sql,
        "raw_response": gen.raw_response,
        "generation_latency_ms": gen.generation_latency_ms,
        "prompt_tokens": gen.prompt_tokens,
        "completion_tokens": gen.completion_tokens,
        "estimated_cost_usd": gen.estimated_cost_usd,
        "error_message": gen.error_message,
    }


@router.post("/execute")
def playground_execute(
    payload: PlaygroundExecuteRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    conn = _resolve_db_conn(db, payload.db_id)
    if conn.db_type == "postgresql" and conn.connection_uri_encrypted:
        uri = decrypt_secret(conn.connection_uri_encrypted)
        res = execute_postgres_readonly(
            uri, payload.sql, timeout_seconds=payload.timeout_seconds, max_rows=payload.max_rows
        )
    else:
        res = execute_sqlite_readonly(
            conn.sqlite_file_path or "",
            payload.sql,
            timeout_seconds=payload.timeout_seconds,
            max_rows=payload.max_rows,
        )

    return {
        "success": res.success,
        "columns": res.columns,
        "rows": res.rows,
        "row_count": res.row_count,
        "truncated": res.truncated,
        "execution_latency_ms": res.execution_latency_ms,
        "error_message": res.error_message,
    }
