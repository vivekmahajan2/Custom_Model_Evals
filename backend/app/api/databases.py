import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import decrypt_secret, encrypt_secret
from app.models import DatabaseConnection, User
from app.services.schema_service import SchemaService

router = APIRouter(prefix="/api/databases", tags=["databases"])


class DatabaseCreate(BaseModel):
    name: str
    db_type: str = "sqlite"
    sqlite_file_path: Optional[str] = None
    connection_uri: Optional[str] = None


@router.get("")
def list_databases(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    conns = list(db.scalars(select(DatabaseConnection).order_by(DatabaseConnection.name)))
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "db_type": c.db_type,
            "sqlite_file_path": c.sqlite_file_path,
            "is_active": c.is_active,
        }
        for c in conns
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_database(
    payload: DatabaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    existing = db.scalar(select(DatabaseConnection).where(DatabaseConnection.name == payload.name))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Database connection name already exists")

    conn = DatabaseConnection(
        name=payload.name,
        db_type=payload.db_type,
        sqlite_file_path=payload.sqlite_file_path,
        connection_uri_encrypted=encrypt_secret(payload.connection_uri) if payload.connection_uri else None,
        is_active=True,
        created_by=current_user.id,
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return {"id": str(conn.id), "name": conn.name, "db_type": conn.db_type, "is_active": conn.is_active}


@router.get("/{db_id}/schema")
def get_database_schema(
    db_id: str,
    refresh: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    conn = None
    try:
        conn = db.get(DatabaseConnection, uuid.UUID(db_id))
    except ValueError:
        conn = db.scalar(select(DatabaseConnection).where(DatabaseConnection.name == db_id))

    if conn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Database connection not found")

    if conn.schema_cache_json and not refresh:
        return conn.schema_cache_json

    try:
        if conn.db_type == "postgresql" and conn.connection_uri_encrypted:
            uri = decrypt_secret(conn.connection_uri_encrypted)
            graph = SchemaService.introspect_postgres(uri)
        elif conn.sqlite_file_path:
            graph = SchemaService.introspect_sqlite(conn.sqlite_file_path)
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing database path or URI")
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    conn.schema_cache_json = graph
    db.commit()
    return graph
