import csv
import io
import json
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Dataset, DatasetVersion, TestCase, User

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


class DatasetCreate(BaseModel):
    name: str
    description: str = ""
    db_connection_id: Optional[uuid.UUID] = None
    tags: list[str] = []


class TestCaseUpdate(BaseModel):
    question: Optional[str] = None
    reference_sql: Optional[str] = None
    difficulty: Optional[str] = None
    db_id: Optional[str] = None
    order_sensitive: Optional[bool] = None
    tags: Optional[list[str]] = None


@router.get("")
def list_datasets(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    datasets = list(db.scalars(select(Dataset).order_by(Dataset.created_at.desc())))
    out = []
    for ds in datasets:
        versions = list(
            db.scalars(
                select(DatasetVersion)
                .where(DatasetVersion.dataset_id == ds.id)
                .order_by(DatasetVersion.version_number.desc())
            )
        )
        out.append(
            {
                "id": str(ds.id),
                "name": ds.name,
                "description": ds.description,
                "tags": ds.tags or [],
                "created_at": ds.created_at.isoformat(),
                "versions": [
                    {
                        "id": str(v.id),
                        "version_number": v.version_number,
                        "test_case_count": v.test_case_count,
                        "created_at": v.created_at.isoformat(),
                    }
                    for v in versions
                ],
            }
        )
    return out


@router.post("", status_code=status.HTTP_201_CREATED)
def create_dataset(
    payload: DatasetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    existing = db.scalar(select(Dataset).where(Dataset.name == payload.name))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Dataset name already exists")

    ds = Dataset(
        name=payload.name,
        description=payload.description,
        db_connection_id=payload.db_connection_id,
        tags=payload.tags,
        created_by=current_user.id,
    )
    db.add(ds)
    db.flush()

    ver = DatasetVersion(dataset_id=ds.id, version_number=1, changelog="Initial version", test_case_count=0)
    db.add(ver)
    db.commit()
    return {"id": str(ds.id), "name": ds.name, "version_id": str(ver.id)}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    name: str = Form(...),
    description: str = Form(""),
    db_id: str = Form("sales_db"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    content = (await file.read()).decode("utf-8-sig")
    filename = (file.filename or "").lower()

    rows: list[dict[str, Any]] = []
    if filename.endswith(".json"):
        parsed = json.loads(content)
        rows = parsed if isinstance(parsed, list) else parsed.get("test_cases", [])
    elif filename.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(content))
        rows = list(reader)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only .csv and .json files are supported")

    ds = db.scalar(select(Dataset).where(Dataset.name == name))
    if ds is None:
        ds = Dataset(name=name, description=description, created_by=current_user.id)
        db.add(ds)
        db.flush()
        next_ver = 1
    else:
        latest = db.scalar(
            select(DatasetVersion)
            .where(DatasetVersion.dataset_id == ds.id)
            .order_by(DatasetVersion.version_number.desc())
        )
        next_ver = (latest.version_number + 1) if latest else 1

    ver = DatasetVersion(
        dataset_id=ds.id,
        version_number=next_ver,
        changelog=f"Uploaded {file.filename}",
        test_case_count=len(rows),
    )
    db.add(ver)
    db.flush()

    for idx, row in enumerate(rows):
        question = row.get("question") or ""
        ref_sql = row.get("reference_sql") or row.get("gold_sql") or row.get("sql") or ""
        if not question or not ref_sql:
            continue
        order_val = str(row.get("order_sensitive", "false")).lower() in ("true", "1", "yes")
        tc = TestCase(
            dataset_version_id=ver.id,
            external_id=str(row.get("id") or row.get("external_id") or f"case-{idx + 1}"),
            question=question,
            db_id=row.get("db_id") or db_id,
            reference_sql=ref_sql,
            difficulty=row.get("difficulty") or "medium",
            order_sensitive=order_val,
        )
        db.add(tc)

    db.commit()
    return {"dataset_id": str(ds.id), "version_id": str(ver.id), "version_number": next_ver, "count": len(rows)}


@router.get("/{dataset_id}")
def get_dataset_detail(
    dataset_id: uuid.UUID,
    version_id: Optional[uuid.UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    if version_id:
        ver = db.get(DatasetVersion, version_id)
    else:
        ver = db.scalar(
            select(DatasetVersion)
            .where(DatasetVersion.dataset_id == ds.id)
            .order_by(DatasetVersion.version_number.desc())
        )
    if ver is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset version not found")

    cases = list(db.scalars(select(TestCase).where(TestCase.dataset_version_id == ver.id)))
    return {
        "id": str(ds.id),
        "name": ds.name,
        "description": ds.description,
        "version_id": str(ver.id),
        "version_number": ver.version_number,
        "test_cases": [
            {
                "id": str(tc.id),
                "external_id": tc.external_id,
                "question": tc.question,
                "db_id": tc.db_id,
                "reference_sql": tc.reference_sql,
                "difficulty": tc.difficulty,
                "order_sensitive": tc.order_sensitive,
                "tags": tc.tags or [],
            }
            for tc in cases
        ],
    }


@router.put("/{dataset_id}/test-cases/{case_id}")
def update_test_case(
    dataset_id: uuid.UUID,
    case_id: uuid.UUID,
    payload: TestCaseUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    tc = db.get(TestCase, case_id)
    if tc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")

    if payload.question is not None:
        tc.question = payload.question
    if payload.reference_sql is not None:
        tc.reference_sql = payload.reference_sql
    if payload.difficulty is not None:
        tc.difficulty = payload.difficulty
    if payload.db_id is not None:
        tc.db_id = payload.db_id
    if payload.order_sensitive is not None:
        tc.order_sensitive = payload.order_sensitive
    if payload.tags is not None:
        tc.tags = payload.tags

    db.commit()
    return {"id": str(tc.id), "updated": True}


@router.delete("/{dataset_id}/test-cases/{case_id}")
def delete_test_case(
    dataset_id: uuid.UUID,
    case_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    tc = db.get(TestCase, case_id)
    if tc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    db.delete(tc)
    db.commit()
    return {"deleted": True}


@router.get("/{dataset_id}/download")
def download_dataset(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    ver = db.scalar(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.version_number.desc())
    )
    if ver is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    cases = list(db.scalars(select(TestCase).where(TestCase.dataset_version_id == ver.id)))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["external_id", "question", "db_id", "reference_sql", "difficulty", "order_sensitive"])
    for tc in cases:
        writer.writerow([tc.external_id, tc.question, tc.db_id, tc.reference_sql, tc.difficulty, tc.order_sensitive])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=dataset_{dataset_id}.csv"},
    )
