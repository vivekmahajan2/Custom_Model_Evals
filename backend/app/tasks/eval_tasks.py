import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import decrypt_secret
from app.evaluators.equivalence import evaluate_result_equivalence
from app.evaluators.exact_match import evaluate_exact_match
from app.evaluators.hallucination import evaluate_hallucinations
from app.evaluators.schema_linking import evaluate_schema_linking
from app.evaluators.scorer import compute_overall_score
from app.evaluators.syntax import evaluate_syntax
from app.models import (
    DatabaseConnection,
    EvaluationMetric,
    EvaluationResult,
    EvaluationRun,
    ModelConfiguration,
    TestCase,
)
from app.sandbox.executor import execute_postgres_readonly, execute_sqlite_readonly
from app.services.llm_provider import generate_sql_with_model
from app.services.schema_service import SchemaService
from app.tasks.celery_app import celery_app


def _execute_query(db_conn: DatabaseConnection, sql: str, timeout: float, max_rows: int):
    if db_conn.db_type == "postgresql" and db_conn.connection_uri_encrypted:
        uri = decrypt_secret(db_conn.connection_uri_encrypted)
        return execute_postgres_readonly(uri, sql, timeout_seconds=timeout, max_rows=max_rows)
    return execute_sqlite_readonly(db_conn.sqlite_file_path or "", sql, timeout_seconds=timeout, max_rows=max_rows)


def execute_evaluation_run(run_id_str: str) -> None:
    """Execute all pending (test_case, model_config) pairs for an EvaluationRun."""
    run_id = uuid.UUID(run_id_str)
    with SessionLocal() as db:
        run = db.get(EvaluationRun, run_id)
        if run is None or run.status == "cancelled":
            return

        run.status = "running"
        if run.started_at is None:
            run.started_at = datetime.now(timezone.utc)
        db.commit()

        try:
            config: dict[str, Any] = run.config_json or {}
            model_ids = [uuid.UUID(m) for m in config.get("model_ids", [])]
            models = list(db.scalars(select(ModelConfiguration).where(ModelConfiguration.id.in_(model_ids))))
            test_cases = list(db.scalars(select(TestCase).where(TestCase.dataset_version_id == run.dataset_version_id)))

            if not models or not test_cases:
                run.status = "failed"
                run.error_message = "No models or test cases found for evaluation run"
                run.completed_at = datetime.now(timezone.utc)
                db.commit()
                return

            timeout = float(config.get("timeout_seconds", 5.0))
            max_rows = int(config.get("max_rows", 1000))
            weights = config.get("scoring_weights")

            # Cache DB connections & schemas by db_id
            db_conns = {c.name: c for c in db.scalars(select(DatabaseConnection))}
            schema_cache: dict[str, tuple[str, dict[str, set[str]], str]] = {}

            for model in models:
                for tc in test_cases:
                    db.refresh(run)
                    if run.status == "cancelled":
                        return

                    # Skip already completed pairs on resume
                    existing = db.scalar(
                        select(EvaluationResult).where(
                            EvaluationResult.evaluation_run_id == run.id,
                            EvaluationResult.test_case_id == tc.id,
                            EvaluationResult.model_config_id == model.id,
                        )
                    )
                    if existing is not None:
                        continue

                    db_conn = db_conns.get(tc.db_id)
                    if db_conn is None:
                        res = EvaluationResult(
                            evaluation_run_id=run.id,
                            test_case_id=tc.id,
                            model_config_id=model.id,
                            question=tc.question,
                            db_id=tc.db_id,
                            model_name=model.display_name,
                            reference_sql=tc.reference_sql,
                            error_message=f"Database connection '{tc.db_id}' not found",
                        )
                        db.add(res)
                        run.completed_tasks += 1
                        db.commit()
                        continue

                    if tc.db_id not in schema_cache:
                        dialect = "postgres" if db_conn.db_type == "postgresql" else "sqlite"
                        if db_conn.schema_cache_json:
                            graph = db_conn.schema_cache_json
                        elif dialect == "sqlite" and db_conn.sqlite_file_path:
                            graph = SchemaService.introspect_sqlite(db_conn.sqlite_file_path)
                        else:
                            graph = {"dialect": dialect, "tables": []}
                        ddl_prompt = tc.schema_override or SchemaService.format_schema_for_prompt(graph)
                        catalog = SchemaService.get_schema_catalog(graph)
                        schema_cache[tc.db_id] = (ddl_prompt, catalog, dialect)

                    ddl_prompt, catalog, dialect = schema_cache[tc.db_id]

                    gen = generate_sql_with_model(model, tc.question, ddl_prompt, dialect=dialect)
                    if gen.error_message:
                        res = EvaluationResult(
                            evaluation_run_id=run.id,
                            test_case_id=tc.id,
                            model_config_id=model.id,
                            question=tc.question,
                            db_id=tc.db_id,
                            model_name=model.display_name,
                            generated_sql=gen.sql,
                            reference_sql=tc.reference_sql,
                            generation_latency_ms=gen.generation_latency_ms,
                            prompt_tokens=gen.prompt_tokens,
                            completion_tokens=gen.completion_tokens,
                            estimated_cost_usd=gen.estimated_cost_usd,
                            error_message=gen.error_message,
                        )
                        db.add(res)
                        run.completed_tasks += 1
                        db.commit()
                        continue

                    syntax_res = evaluate_syntax(gen.sql, dialect=dialect)
                    exact_res = evaluate_exact_match(gen.sql, tc.reference_sql, dialect=dialect)
                    linking_res = evaluate_schema_linking(gen.sql, tc.reference_sql, dialect=dialect)
                    halluc_res = evaluate_hallucinations(gen.sql, catalog, dialect=dialect)

                    gen_exec = _execute_query(db_conn, gen.sql, timeout, max_rows) if syntax_res.valid else None
                    ref_exec = _execute_query(db_conn, tc.reference_sql, timeout, max_rows)

                    exec_success = bool(gen_exec and gen_exec.success)
                    exec_accuracy = False
                    if exec_success and ref_exec.success:
                        eq_res = evaluate_result_equivalence(
                            gen_exec.columns,
                            gen_exec.rows,
                            ref_exec.columns,
                            ref_exec.rows,
                            column_order_sensitive=bool(config.get("column_order_sensitive", False)),
                            row_order_sensitive=bool(config.get("row_order_sensitive", tc.order_sensitive)),
                            null_equals_null=bool(config.get("null_equals_null", True)),
                            numeric_tolerance=float(config.get("numeric_tolerance", 1e-4)),
                            duplicate_row_sensitive=bool(config.get("duplicate_row_sensitive", True)),
                            flexible_column_count=bool(config.get("flexible_column_count", False)),
                        )
                        exec_accuracy = eq_res.is_match

                    score_res = compute_overall_score(
                        execution_accuracy=exec_accuracy,
                        execution_success=exec_success,
                        syntax_valid=syntax_res.valid,
                        schema_linking_f1=linking_res.f1,
                        exact_match_ast=exact_res.exact_match_ast,
                        weights=weights,
                    )

                    res = EvaluationResult(
                        evaluation_run_id=run.id,
                        test_case_id=tc.id,
                        model_config_id=model.id,
                        question=tc.question,
                        db_id=tc.db_id,
                        model_name=model.display_name,
                        generated_sql=gen.sql,
                        reference_sql=tc.reference_sql,
                        generated_result_json={"columns": gen_exec.columns, "rows": gen_exec.rows} if gen_exec and gen_exec.success else None,
                        expected_result_json={"columns": ref_exec.columns, "rows": ref_exec.rows} if ref_exec.success else tc.expected_result_json,
                        syntax_valid=syntax_res.valid,
                        execution_success=exec_success,
                        execution_accuracy=exec_accuracy,
                        exact_match_string=exact_res.exact_match_string,
                        exact_match_ast=exact_res.exact_match_ast,
                        schema_linking_score=linking_res.f1,
                        hallucinated_references_json={
                            "tables": halluc_res.hallucinated_tables,
                            "columns": halluc_res.hallucinated_columns,
                        },
                        generation_latency_ms=gen.generation_latency_ms,
                        execution_latency_ms=gen_exec.execution_latency_ms if gen_exec else 0.0,
                        prompt_tokens=gen.prompt_tokens,
                        completion_tokens=gen.completion_tokens,
                        estimated_cost_usd=gen.estimated_cost_usd,
                        error_message=(gen_exec.error_message if gen_exec and not gen_exec.success else syntax_res.error_message),
                        overall_score=score_res.overall_score,
                    )
                    db.add(res)
                    run.completed_tasks += 1
                    db.commit()

            # Aggregate EvaluationMetric per model
            for model in models:
                model_results = list(
                    db.scalars(
                        select(EvaluationResult).where(
                            EvaluationResult.evaluation_run_id == run.id,
                            EvaluationResult.model_config_id == model.id,
                        )
                    )
                )
                n = len(model_results)
                if n == 0:
                    continue

                metric = db.scalar(
                    select(EvaluationMetric).where(
                        EvaluationMetric.evaluation_run_id == run.id,
                        EvaluationMetric.model_config_id == model.id,
                    )
                )
                if metric is None:
                    metric = EvaluationMetric(evaluation_run_id=run.id, model_config_id=model.id)
                    db.add(metric)

                metric.execution_accuracy = round(sum(1 for r in model_results if r.execution_accuracy) / n, 4)
                metric.exact_match_string = round(sum(1 for r in model_results if r.exact_match_string) / n, 4)
                metric.exact_match_ast = round(sum(1 for r in model_results if r.exact_match_ast) / n, 4)
                metric.syntax_validity_rate = round(sum(1 for r in model_results if r.syntax_valid) / n, 4)
                metric.execution_success_rate = round(sum(1 for r in model_results if r.execution_success) / n, 4)
                metric.schema_linking_accuracy = round(sum(r.schema_linking_score for r in model_results) / n, 4)
                metric.hallucination_rate = round(
                    sum(
                        1
                        for r in model_results
                        if r.hallucinated_references_json
                        and (
                            r.hallucinated_references_json.get("tables")
                            or r.hallucinated_references_json.get("columns")
                        )
                    )
                    / n,
                    4,
                )
                metric.avg_generation_latency_ms = round(sum(r.generation_latency_ms for r in model_results) / n, 2)
                metric.avg_execution_latency_ms = round(sum(r.execution_latency_ms for r in model_results) / n, 2)
                metric.total_duration_ms = round(
                    sum(r.generation_latency_ms + r.execution_latency_ms for r in model_results), 2
                )
                metric.estimated_cost_usd = round(sum(r.estimated_cost_usd for r in model_results), 6)
                metric.avg_overall_score = round(sum(r.overall_score for r in model_results) / n, 4)

            run.status = "completed"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
        except Exception as exc:
            run.status = "failed"
            run.error_message = str(exc)
            run.completed_at = datetime.now(timezone.utc)
            db.commit()


@celery_app.task(name="run_evaluation_batch")
def run_evaluation_batch_task(run_id_str: str) -> None:
    execute_evaluation_run(run_id_str)
