# SQL-EvalForge

A full-stack **Text-to-SQL Evaluation Harness** for benchmarking LLMs (OpenRouter & Groq) against isolated SQLite and read-only PostgreSQL databases.

## Architecture

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, Monaco SQL Editor, Recharts
- **Backend**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (10 tables + Alembic), JWT Auth, Fernet secret encryption
- **Async Execution**: Celery + Redis (with `CELERY_TASK_ALWAYS_EAGER` / `BackgroundTasks` fallback)
- **Sandbox & Guardrails**: SQLGlot AST read-only validation (`SELECT` / `WITH ... SELECT` only), SQLite `mode=ro` + `PRAGMA query_only = ON` + progress-handler timeout, PostgreSQL `SET TRANSACTION READ ONLY` + `statement_timeout`
- **Evaluation Engine**:
  1. SQL Syntax Validity (`sqlglot`)
  2. Execution Success Rate
  3. Result Equivalence & Execution Accuracy (configurable column/row order, NULL handling, numeric tolerance, bag/set comparison, flexible column count)
  4. Exact String Match & Structural AST Match
  5. Schema Linking Accuracy (Precision / Recall / F1)
  6. Hallucinated Schema Detection
  7. Generation & Execution Latency Tracking
  8. Configurable Weighted Overall Score

## Quickstart (Docker Compose)

1. Copy `.env.example` to `.env` and add your `OPENROUTER_API_KEY` and/or `GROQ_API_KEY`.
2. Start all services:
   ```bash
   docker compose up --build
   ```
3. Open the UI at `http://localhost:5173` and click **One-Click Demo Login (Admin)** (`admin@evalforge.local` / `Admin123!`).
4. Backend API docs are available at `http://localhost:8000/docs`.

## Running Tests

```bash
cd backend
pytest tests -v
```
