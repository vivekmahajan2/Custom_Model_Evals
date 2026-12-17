"""Startup seed script for SQL-EvalForge."""
import csv
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.entities import (
    DatabaseConnection,
    Dataset,
    DatasetVersion,
    ModelConfiguration,
    SystemSetting,
    TestCase,
    User,
)

settings = get_settings()


def seed_initial_data(db: Session) -> None:
    # 1. Seed default admin user
    admin = db.query(User).filter(User.email == "admin@evalforge.local").first()
    if not admin:
        admin = User(
            email="admin@evalforge.local",
            hashed_password=hash_password("EvalForge2025!"),
            full_name="EvalForge Admin",
            role="admin",
        )
        db.add(admin)
        db.flush()

    # 2. Seed default scoring weights
    if not db.query(SystemSetting).filter(SystemSetting.key == "scoring_weights").first():
        db.add(
            SystemSetting(
                key="scoring_weights",
                value_json={
                    "execution_accuracy": 0.50,
                    "execution_success": 0.15,
                    "syntax_validity": 0.10,
                    "schema_linking": 0.15,
                    "exact_match_ast": 0.10,
                    "hallucination_penalty": 0.10,
                },
            )
        )

    # 3. Seed benchmark databases
    db_dir = Path(settings.BENCHMARK_DB_DIR).resolve()
    sales_path = db_dir / "sales_db.sqlite"
    ipl_path = db_dir / "ipl_cricket.sqlite"

    sales_conn = db.query(DatabaseConnection).filter(DatabaseConnection.name == "sales_db").first()
    if not sales_conn and sales_path.exists():
        sales_conn = DatabaseConnection(
            name="sales_db",
            db_type="sqlite",
            sqlite_file_path=str(sales_path),
            created_by=admin.id,
        )
        db.add(sales_conn)
        db.flush()

    ipl_conn = db.query(DatabaseConnection).filter(DatabaseConnection.name == "ipl_cricket").first()
    if not ipl_conn and ipl_path.exists():
        ipl_conn = DatabaseConnection(
            name="ipl_cricket",
            db_type="sqlite",
            sqlite_file_path=str(ipl_path),
            created_by=admin.id,
        )
        db.add(ipl_conn)
        db.flush()

    # 4. Seed default LLM models
    default_models = [
        ("GPT-4o Mini (OpenRouter)", "openrouter", "openai/gpt-4o-mini", 0.15, 0.60),
        ("Claude 3.5 Sonnet (OpenRouter)", "openrouter", "anthropic/claude-3.5-sonnet", 3.00, 15.00),
        ("Gemini 2.0 Flash (OpenRouter)", "openrouter", "google/gemini-2.0-flash-001", 0.10, 0.40),
        ("Llama 3.3 70B (Groq)", "groq", "llama-3.3-70b-versatile", 0.59, 0.79),
    ]
    for name, provider, slug, in_cost, out_cost in default_models:
        if not db.query(ModelConfiguration).filter(ModelConfiguration.model_slug == slug).first():
            db.add(
                ModelConfiguration(
                    display_name=name,
                    provider=provider,
                    model_slug=slug,
                    temperature=0.0,
                    max_tokens=800,
                    input_cost_per_1m=in_cost,
                    output_cost_per_1m=out_cost,
                )
            )

    # 5. Seed sample datasets
    datasets_dir = db_dir.parent
    sales_json = datasets_dir / "sales_eval.json"
    if sales_json.exists() and not db.query(Dataset).filter(Dataset.name == "Sales Analytics Benchmark").first():
        cases = json.loads(sales_json.read_text(encoding="utf-8"))
        ds = Dataset(
            name="Sales Analytics Benchmark",
            description="E-commerce customer, product, and order queries for Text-to-SQL evaluation.",
            db_connection_id=sales_conn.id if sales_conn else None,
            tags=["sales", "ecommerce", "sample"],
            created_by=admin.id,
        )
        db.add(ds)
        db.flush()
        ver = DatasetVersion(
            dataset_id=ds.id, version_number=1, changelog="Initial seed", test_case_count=len(cases)
        )
        db.add(ver)
        db.flush()
        for c in cases:
            db.add(
                TestCase(
                    dataset_version_id=ver.id,
                    external_id=str(c.get("id")),
                    question=c["question"],
                    db_id=c.get("db_id", "sales_db"),
                    reference_sql=c["reference_sql"],
                    difficulty=c.get("difficulty", "medium"),
                    expected_result_json=c.get("expected_result"),
                    tags=c.get("tags", []),
                    order_sensitive=bool(c.get("order_sensitive", False)),
                )
            )

    cricket_csv = datasets_dir / "cricket_eval.csv"
    if cricket_csv.exists() and not db.query(Dataset).filter(Dataset.name == "IPL Cricket Benchmark").first():
        with open(cricket_csv, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        ds = Dataset(
            name="IPL Cricket Benchmark",
            description="Cricket match and delivery analytics adapted from the CampusX reference schema.",
            db_connection_id=ipl_conn.id if ipl_conn else None,
            tags=["cricket", "ipl", "campusx"],
            created_by=admin.id,
        )
        db.add(ds)
        db.flush()
        ver = DatasetVersion(
            dataset_id=ds.id, version_number=1, changelog="Initial seed", test_case_count=len(rows)
        )
        db.add(ver)
        db.flush()
        for r in rows:
            db.add(
                TestCase(
                    dataset_version_id=ver.id,
                    external_id=str(r.get("id")),
                    question=r["question"],
                    db_id=r.get("db_id", "ipl_cricket"),
                    reference_sql=r["reference_sql"],
                    difficulty=r.get("difficulty", "medium"),
                    expected_result_json=json.loads(r["expected_result"]) if r.get("expected_result") else None,
                    tags=[t.strip() for t in r.get("tags", "").split(",") if t.strip()],
                    order_sensitive=str(r.get("order_sensitive", "")).lower() == "true",
                )
            )

    db.commit()
