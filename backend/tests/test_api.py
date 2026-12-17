"""Integration tests for FastAPI endpoints and seeded data."""
import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_evalforge.db"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["BENCHMARK_DB_DIR"] = str(Path(__file__).resolve().parents[2] / "datasets" / "dbs")

from fastapi.testclient import TestClient

from app.main import app


def test_auth_and_core_endpoints():
    with TestClient(app) as client:
        # Health
        assert client.get("/health").status_code == 200

        # Login with seeded admin
        login = client.post(
            "/api/auth/login",
            json={"email": "admin@evalforge.local", "password": "EvalForge2025!"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Dashboard stats
        dash = client.get("/api/dashboard/stats", headers=headers)
        assert dash.status_code == 200
        assert dash.json()["summary"]["total_test_cases"] >= 5

        # Databases & Schema
        dbs = client.get("/api/databases", headers=headers)
        assert dbs.status_code == 200
        assert len(dbs.json()) >= 1

        # Playground execute
        exec_res = client.post(
            "/api/playground/execute",
            headers=headers,
            json={
                "db_id": "sales_db",
                "sql": "SELECT customer_id, SUM(amount) AS total_sales FROM orders GROUP BY customer_id ORDER BY total_sales DESC LIMIT 5",
            },
        )
        assert exec_res.status_code == 200
        assert exec_res.json()["success"] is True
        assert exec_res.json()["row_count"] == 5

        # Datasets
        ds = client.get("/api/datasets", headers=headers)
        assert ds.status_code == 200
        assert len(ds.json()) >= 2

        # Models
        models = client.get("/api/models", headers=headers)
        assert models.status_code == 200
        assert len(models.json()) >= 4
