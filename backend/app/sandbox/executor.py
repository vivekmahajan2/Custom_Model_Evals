import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

import psycopg2

from app.core.config import get_settings
from app.sandbox.ast_guard import validate_read_only_sql


@dataclass
class SandboxExecutionResult:
    success: bool
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    execution_latency_ms: float = 0.0
    error_message: Optional[str] = None


def execute_sqlite_readonly(
    db_path: str,
    sql: str,
    timeout_seconds: Optional[float] = None,
    max_rows: Optional[int] = None,
) -> SandboxExecutionResult:
    """Execute a validated read-only SQL query against an isolated SQLite database."""
    settings = get_settings()
    timeout = timeout_seconds if timeout_seconds is not None else settings.SANDBOX_TIMEOUT_SECONDS
    row_limit = max_rows if max_rows is not None else settings.SANDBOX_MAX_ROWS

    guard = validate_read_only_sql(sql, dialect="sqlite")
    if not guard.is_safe:
        return SandboxExecutionResult(success=False, error_message=guard.reason)

    resolved = Path(db_path).resolve()
    if not resolved.exists():
        return SandboxExecutionResult(success=False, error_message=f"SQLite database not found: {db_path}")

    uri = f"file:{quote(str(resolved))}?mode=ro"
    start = time.perf_counter()
    deadline = start + timeout

    def _progress_handler() -> int:
        if time.perf_counter() > deadline:
            return 1  # Abort query
        return 0

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=timeout, check_same_thread=False)
        conn.execute("PRAGMA query_only = ON;")
        conn.set_progress_handler(_progress_handler, 1000)

        cursor = conn.cursor()
        cursor.execute(sql)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        fetched = cursor.fetchmany(row_limit + 1)
        truncated = len(fetched) > row_limit
        rows = [list(r) for r in fetched[:row_limit]]
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        return SandboxExecutionResult(
            success=True,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            execution_latency_ms=round(elapsed_ms, 2),
        )
    except sqlite3.OperationalError as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        msg = str(exc)
        if "interrupted" in msg.lower():
            msg = f"Query exceeded timeout of {timeout}s"
        return SandboxExecutionResult(
            success=False,
            execution_latency_ms=round(elapsed_ms, 2),
            error_message=msg,
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return SandboxExecutionResult(
            success=False,
            execution_latency_ms=round(elapsed_ms, 2),
            error_message=str(exc),
        )
    finally:
        if conn is not None:
            conn.close()


def execute_postgres_readonly(
    connection_uri: str,
    sql: str,
    timeout_seconds: Optional[float] = None,
    max_rows: Optional[int] = None,
) -> SandboxExecutionResult:
    """Execute a validated read-only SQL query against a PostgreSQL database."""
    settings = get_settings()
    timeout = timeout_seconds if timeout_seconds is not None else settings.SANDBOX_TIMEOUT_SECONDS
    row_limit = max_rows if max_rows is not None else settings.SANDBOX_MAX_ROWS

    guard = validate_read_only_sql(sql, dialect="postgres")
    if not guard.is_safe:
        return SandboxExecutionResult(success=False, error_message=guard.reason)

    start = time.perf_counter()
    timeout_ms = int(timeout * 1000)
    conn = None
    try:
        conn = psycopg2.connect(connection_uri)
        with conn:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY;")
                cur.execute(f"SET LOCAL statement_timeout = {timeout_ms};")
                cur.execute(sql)
                columns = [desc[0] for desc in cur.description] if cur.description else []
                fetched = cur.fetchmany(row_limit + 1)
                truncated = len(fetched) > row_limit
                rows = [list(r) for r in fetched[:row_limit]]
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return SandboxExecutionResult(
            success=True,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            execution_latency_ms=round(elapsed_ms, 2),
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return SandboxExecutionResult(
            success=False,
            execution_latency_ms=round(elapsed_ms, 2),
            error_message=str(exc),
        )
    finally:
        if conn is not None:
            conn.close()
