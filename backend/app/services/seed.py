from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_password_hash
from app.models import (
    DatabaseConnection,
    Dataset,
    DatasetVersion,
    ModelConfiguration,
    TestCase,
    User,
)


def seed_database(db: Session) -> None:
    """Idempotently seed default admin user, sample DB connections, datasets, and model configs."""
    settings = get_settings()
    db_dir = Path(settings.BENCHMARK_DB_DIR)

    # 1. Default Admin User
    admin = db.scalar(select(User).where(User.email == "admin@evalforge.local"))
    if admin is None:
        admin = User(
            email="admin@evalforge.local",
            hashed_password=get_password_hash("Admin123!"),
            full_name="EvalForge Admin",
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.flush()

    # 2. Sample Database Connections
    sample_dbs = [
        ("sales_db", str(db_dir / "sales_db.sqlite")),
        ("ipl_cricket_db", str(db_dir / "ipl_cricket.sqlite")),
    ]
    db_conn_map: dict[str, DatabaseConnection] = {}
    for name, sqlite_path in sample_dbs:
        conn = db.scalar(select(DatabaseConnection).where(DatabaseConnection.name == name))
        if conn is None:
            conn = DatabaseConnection(
                name=name,
                db_type="sqlite",
                sqlite_file_path=sqlite_path,
                is_active=True,
                created_by=admin.id,
            )
            db.add(conn)
            db.flush()
        db_conn_map[name] = conn

    # 3. Sample Datasets & Test Cases
    sales_dataset = db.scalar(select(Dataset).where(Dataset.name == "Sales Analytics Golden"))
    if sales_dataset is None:
        sales_dataset = Dataset(
            name="Sales Analytics Golden",
            description="Benchmark queries for customer orders, revenue, and product analytics.",
            db_connection_id=db_conn_map["sales_db"].id,
            tags=["sales", "aggregation", "joins"],
            created_by=admin.id,
        )
        db.add(sales_dataset)
        db.flush()

        version = DatasetVersion(
            dataset_id=sales_dataset.id,
            version_number=1,
            changelog="Initial golden dataset",
            test_case_count=3,
        )
        db.add(version)
        db.flush()

        sales_cases = [
            TestCase(
                dataset_version_id=version.id,
                external_id="sales-001",
                question="Find the top 5 customers by total sales.",
                db_id="sales_db",
                reference_sql=(
                    "SELECT c.customer_id, c.name, SUM(o.total_amount) AS total_sales "
                    "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
                    "GROUP BY c.customer_id, c.name ORDER BY total_sales DESC LIMIT 5;"
                ),
                difficulty="medium",
                tags=["aggregation", "join", "limit"],
                order_sensitive=True,
            ),
            TestCase(
                dataset_version_id=version.id,
                external_id="sales-002",
                question="Count the total number of orders placed in 2024.",
                db_id="sales_db",
                reference_sql="SELECT COUNT(*) AS order_count FROM orders WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01';",
                difficulty="easy",
                tags=["count", "filter"],
                order_sensitive=False,
            ),
            TestCase(
                dataset_version_id=version.id,
                external_id="sales-003",
                question="List all product categories with average unit price above 50.",
                db_id="sales_db",
                reference_sql="SELECT category, AVG(price) AS avg_price FROM products GROUP BY category HAVING AVG(price) > 50;",
                difficulty="medium",
                tags=["group_by", "having"],
                order_sensitive=False,
            ),
        ]
        db.add_all(sales_cases)

    # 4. Default Model Configurations
    default_models = [
        {
            "display_name": "GPT-4o Mini (OpenRouter)",
            "provider": "openrouter",
            "model_slug": "openai/gpt-4o-mini",
            "temperature": 0.0,
            "max_tokens": 1024,
            "input_cost_per_1m": 0.15,
            "output_cost_per_1m": 0.60,
        },
        {
            "display_name": "Llama 3.3 70B (Groq)",
            "provider": "groq",
            "model_slug": "llama-3.3-70b-versatile",
            "temperature": 0.0,
            "max_tokens": 1024,
            "input_cost_per_1m": 0.59,
            "output_cost_per_1m": 0.79,
        },
    ]
    for model_data in default_models:
        existing_model = db.scalar(
            select(ModelConfiguration).where(ModelConfiguration.model_slug == model_data["model_slug"])
        )
        if existing_model is None:
            db.add(ModelConfiguration(**model_data, is_active=True))

    db.commit()
