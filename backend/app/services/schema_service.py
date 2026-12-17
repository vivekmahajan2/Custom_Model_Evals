import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote

import psycopg2


class SchemaService:
    """Introspects SQLite and PostgreSQL databases into structured schema graphs and DDL prompts."""

    @staticmethod
    def introspect_sqlite(db_path: str, sample_rows: int = 3) -> dict[str, Any]:
        resolved = Path(db_path).resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"SQLite database not found: {db_path}")

        uri = f"file:{quote(str(resolved))}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
        conn.execute("PRAGMA query_only = ON;")
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
            )
            table_rows = cur.fetchall()

            tables: list[dict[str, Any]] = []
            for table_name, ddl in table_rows:
                cur.execute(f'PRAGMA table_info("{table_name}");')
                cols_info = cur.fetchall()
                columns = [
                    {
                        "name": col[1],
                        "type": col[2] or "TEXT",
                        "nullable": not bool(col[3]),
                        "primary_key": bool(col[5]),
                    }
                    for col in cols_info
                ]

                cur.execute(f'PRAGMA foreign_key_list("{table_name}");')
                fk_info = cur.fetchall()
                foreign_keys = [
                    {
                        "from_column": fk[3],
                        "to_table": fk[2],
                        "to_column": fk[4],
                    }
                    for fk in fk_info
                ]

                samples: list[list[Any]] = []
                if sample_rows > 0:
                    cur.execute(f'SELECT * FROM "{table_name}" LIMIT {int(sample_rows)};')
                    samples = [list(r) for r in cur.fetchall()]

                tables.append(
                    {
                        "name": table_name,
                        "ddl": ddl or "",
                        "columns": columns,
                        "foreign_keys": foreign_keys,
                        "sample_rows": samples,
                    }
                )

            return {"dialect": "sqlite", "tables": tables}
        finally:
            conn.close()

    @staticmethod
    def introspect_postgres(connection_uri: str, schema_name: str = "public", sample_rows: int = 3) -> dict[str, Any]:
        conn = psycopg2.connect(connection_uri)
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("SET TRANSACTION READ ONLY;")
                    cur.execute(
                        """
                        SELECT table_name
                        FROM information_schema.tables
                        WHERE table_schema = %s AND table_type = 'BASE TABLE'
                        ORDER BY table_name;
                        """,
                        (schema_name,),
                    )
                    table_names = [r[0] for r in cur.fetchall()]

                    tables: list[dict[str, Any]] = []
                    for table_name in table_names:
                        cur.execute(
                            """
                            SELECT column_name, data_type, is_nullable
                            FROM information_schema.columns
                            WHERE table_schema = %s AND table_name = %s
                            ORDER BY ordinal_position;
                            """,
                            (schema_name, table_name),
                        )
                        columns = [
                            {
                                "name": col[0],
                                "type": col[1],
                                "nullable": col[2] == "YES",
                                "primary_key": False,
                            }
                            for col in cur.fetchall()
                        ]

                        samples: list[list[Any]] = []
                        if sample_rows > 0:
                            cur.execute(f'SELECT * FROM "{schema_name}"."{table_name}" LIMIT %s;', (sample_rows,))
                            samples = [list(r) for r in cur.fetchall()]

                        col_defs = ", ".join(f'"{c["name"]}" {c["type"]}' for c in columns)
                        ddl = f'CREATE TABLE "{table_name}" ({col_defs});'
                        tables.append(
                            {
                                "name": table_name,
                                "ddl": ddl,
                                "columns": columns,
                                "foreign_keys": [],
                                "sample_rows": samples,
                            }
                        )

            return {"dialect": "postgres", "tables": tables}
        finally:
            conn.close()

    @staticmethod
    def format_schema_for_prompt(schema_graph: dict[str, Any], include_samples: bool = True) -> str:
        """Format a structured schema graph into a clean DDL + sample rows string for LLM prompts."""
        parts: list[str] = []
        for table in schema_graph.get("tables", []):
            ddl = table.get("ddl") or ""
            if not ddl:
                cols = ", ".join(f"{c['name']} {c['type']}" for c in table.get("columns", []))
                ddl = f"CREATE TABLE {table['name']} ({cols});"
            parts.append(ddl.strip())

            if include_samples and table.get("sample_rows"):
                col_names = [c["name"] for c in table.get("columns", [])]
                parts.append(f"-- Sample rows for {table['name']} ({', '.join(col_names)}):")
                for row in table["sample_rows"][:3]:
                    parts.append(f"--   {row}")
            parts.append("")
        return "\n".join(parts).strip()

    @staticmethod
    def get_schema_catalog(schema_graph: dict[str, Any]) -> dict[str, set[str]]:
        """Return mapping of lowercase table_name -> set of lowercase column names."""
        catalog: dict[str, set[str]] = {}
        for table in schema_graph.get("tables", []):
            t_name = table["name"].lower()
            catalog[t_name] = {c["name"].lower() for c in table.get("columns", [])}
        return catalog
