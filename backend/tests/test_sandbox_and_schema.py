import sqlite3
from pathlib import Path

import pytest

from app.sandbox.ast_guard import validate_read_only_sql
from app.sandbox.executor import execute_sqlite_readonly
from app.services.schema_service import SchemaService


@pytest.fixture()
def sample_sqlite_db(tmp_path: Path) -> str:
    db_file = tmp_path / "test_sales.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT);")
    conn.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, amount REAL, FOREIGN KEY(customer_id) REFERENCES customers(id));")
    conn.execute("INSERT INTO customers VALUES (1, 'Alice', 'NYC'), (2, 'Bob', 'LA');")
    conn.execute("INSERT INTO orders VALUES (10, 1, 100.5), (11, 1, 49.5), (12, 2, 200.0);")
    conn.commit()
    conn.close()
    return str(db_file)


def test_ast_guard_allows_select_and_cte():
    assert validate_read_only_sql("SELECT * FROM customers;").is_safe is True
    assert validate_read_only_sql("WITH cte AS (SELECT id FROM customers) SELECT * FROM cte;").is_safe is True


def test_ast_guard_blocks_mutations_and_multiple_statements():
    assert validate_read_only_sql("DROP TABLE customers;").is_safe is False
    assert validate_read_only_sql("INSERT INTO customers VALUES (3, 'Eve', 'SF');").is_safe is False
    assert validate_read_only_sql("SELECT 1; SELECT 2;").is_safe is False
    assert validate_read_only_sql("PRAGMA table_info(customers);").is_safe is False


def test_sqlite_readonly_execution_and_row_cap(sample_sqlite_db: str):
    res = execute_sqlite_readonly(sample_sqlite_db, "SELECT name, amount FROM customers c JOIN orders o ON c.id = o.customer_id ORDER BY o.id;")
    assert res.success is True
    assert res.columns == ["name", "amount"]
    assert res.row_count == 3
    assert res.truncated is False

    capped = execute_sqlite_readonly(sample_sqlite_db, "SELECT * FROM orders;", max_rows=2)
    assert capped.success is True
    assert capped.row_count == 2
    assert capped.truncated is True


def test_schema_service_introspect_sqlite(sample_sqlite_db: str):
    graph = SchemaService.introspect_sqlite(sample_sqlite_db, sample_rows=2)
    assert graph["dialect"] == "sqlite"
    table_names = [t["name"] for t in graph["tables"]]
    assert table_names == ["customers", "orders"]

    prompt_text = SchemaService.format_schema_for_prompt(graph)
    assert "CREATE TABLE customers" in prompt_text
    assert "Alice" in prompt_text

    catalog = SchemaService.get_schema_catalog(graph)
    assert "customers" in catalog
    assert "name" in catalog["customers"]
