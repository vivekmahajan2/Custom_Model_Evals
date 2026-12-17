"""Evaluation execution service: runs sandbox + all 8 custom metrics for a test case."""
from typing import Any, Optional

from app.core.security import decrypt_secret
from app.evaluators import (
    EquivalenceConfig,
    ScoringWeights,
    compute_overall_score,
    detect_hallucinated_schema,
    evaluate_exact_match,
    evaluate_result_equivalence,
    evaluate_schema_linking,
    evaluate_syntax,
)
from app.models.entities import DatabaseConnection, EvaluationResult, ModelConfiguration, TestCase
from app.sandbox import ExecutionOutcome, execute_readonly_postgres, execute_readonly_sqlite
from app.services.llm_provider import generate_sql_with_provider
from app.services.schema_service import get_schema_for_connection


def execute_on_connection(
    conn_obj: DatabaseConnection,
    sql: str,
    timeout_seconds: float = 5.0,
    max_rows: int = 1000,
) -> ExecutionOutcome:
    if conn_obj.db_type == "sqlite" and conn_obj.sqlite_file_path:
        return execute_readonly_sqlite(
            conn_obj.sqlite_file_path, sql, timeout_seconds=timeout_seconds, max_rows=max_rows
        )
    if conn_obj.db_type == "postgresql" and conn_obj.connection_uri_encrypted:
        uri = decrypt_secret(conn_obj.connection_uri_encrypted)
        return execute_readonly_postgres(
            uri, sql, timeout_seconds=timeout_seconds, max_rows=max_rows
        )
    return ExecutionOutcome(success=False, error=f"Unsupported DB connection: {conn_obj.name}")


def evaluate_test_case(
    evaluation_run_id: str,
    test_case: TestCase,
    model_cfg: ModelConfiguration,
    db_conn: DatabaseConnection,
    schema_info: Optional[dict[str, Any]] = None,
    eq_cfg: Optional[EquivalenceConfig] = None,
    weights: Optional[ScoringWeights] = None,
    timeout_seconds: float = 5.0,
    max_rows: int = 1000,
) -> EvaluationResult:
    """Run full Text-to-SQL generation, sandboxed execution, and metric computation."""
    if schema_info is None:
        schema_info = get_schema_for_connection(db_conn)

    dialect = schema_info.get("dialect", "sqlite")
    schema_ddl = test_case.schema_override or schema_info.get("ddl", "")
    schema_catalog = schema_info.get("catalog", {})

    api_key_override = (
        decrypt_secret(model_cfg.encrypted_api_key) if model_cfg.encrypted_api_key else None
    )

    gen = generate_sql_with_provider(
        question=test_case.question,
        schema_ddl=schema_ddl,
        provider=model_cfg.provider,
        model_slug=model_cfg.model_slug,
        temperature=model_cfg.temperature,
        max_tokens=model_cfg.max_tokens,
        api_key_override=api_key_override,
        dialect="PostgreSQL" if dialect == "postgres" else "SQLite",
    )

    cost_usd = (
        (gen.prompt_tokens / 1_000_000.0) * model_cfg.input_cost_per_1m
        + (gen.completion_tokens / 1_000_000.0) * model_cfg.output_cost_per_1m
    )

    # Expected result: use cached expected_result_json or execute reference_sql on same snapshot
    expected_json = test_case.expected_result_json
    if expected_json is None:
        ref_out = execute_on_connection(
            db_conn, test_case.reference_sql, timeout_seconds=timeout_seconds, max_rows=max_rows
        )
        if ref_out.success:
            expected_json = {"columns": ref_out.columns, "rows": ref_out.rows}

    if gen.error or not gen.sql:
        return EvaluationResult(
            evaluation_run_id=evaluation_run_id,
            test_case_id=test_case.id,
            model_config_id=model_cfg.id,
            question=test_case.question,
            db_id=test_case.db_id,
            model_name=model_cfg.display_name,
            generated_sql=gen.sql or "",
            reference_sql=test_case.reference_sql,
            generated_result_json=None,
            expected_result_json=expected_json,
            syntax_valid=False,
            execution_success=False,
            execution_accuracy=False,
            exact_match_string=False,
            exact_match_ast=False,
            schema_linking_score=0.0,
            hallucinated_references_json=[],
            generation_latency_ms=gen.generation_latency_ms,
            execution_latency_ms=0.0,
            prompt_tokens=gen.prompt_tokens,
            completion_tokens=gen.completion_tokens,
            estimated_cost_usd=round(cost_usd, 6),
            error_message=gen.error or "Empty SQL generated",
            overall_score=0.0,
        )

    syntax_res = evaluate_syntax(gen.sql, dialect=dialect)
    exact_res = evaluate_exact_match(gen.sql, test_case.reference_sql, dialect=dialect)
    linking_res = evaluate_schema_linking(gen.sql, test_case.reference_sql, dialect=dialect)
    hallucination_res = detect_hallucinated_schema(gen.sql, schema_catalog, dialect=dialect)

    exec_out = execute_on_connection(
        db_conn, gen.sql, timeout_seconds=timeout_seconds, max_rows=max_rows
    )
    gen_json = {"columns": exec_out.columns, "rows": exec_out.rows} if exec_out.success else None

    effective_eq = eq_cfg or EquivalenceConfig()
    if test_case.order_sensitive:
        effective_eq = EquivalenceConfig(
            column_order_sensitive=effective_eq.column_order_sensitive,
            row_order_sensitive=True,
            null_equals_null=effective_eq.null_equals_null,
            numeric_tolerance=effective_eq.numeric_tolerance,
            duplicate_row_sensitive=effective_eq.duplicate_row_sensitive,
            flexible_column_count=effective_eq.flexible_column_count,
        )

    eq_res = evaluate_result_equivalence(expected_json, gen_json, effective_eq)

    overall = compute_overall_score(
        execution_accuracy=eq_res.equivalent,
        execution_success=exec_out.success,
        syntax_valid=syntax_res.valid,
        schema_linking_f1=linking_res.f1,
        exact_match_ast=exact_res.exact_ast,
        has_hallucination=hallucination_res.has_hallucination,
        weights=weights,
    )

    error_msg = exec_out.error or (None if eq_res.equivalent else eq_res.reason)

    return EvaluationResult(
        evaluation_run_id=evaluation_run_id,
        test_case_id=test_case.id,
        model_config_id=model_cfg.id,
        question=test_case.question,
        db_id=test_case.db_id,
        model_name=model_cfg.display_name,
        generated_sql=gen.sql,
        reference_sql=test_case.reference_sql,
        generated_result_json=gen_json,
        expected_result_json=expected_json,
        syntax_valid=syntax_res.valid,
        execution_success=exec_out.success,
        execution_accuracy=eq_res.equivalent,
        exact_match_string=exact_res.exact_string,
        exact_match_ast=exact_res.exact_ast,
        schema_linking_score=linking_res.f1,
        hallucinated_references_json=hallucination_res.hallucinated_references,
        generation_latency_ms=gen.generation_latency_ms,
        execution_latency_ms=exec_out.execution_latency_ms,
        prompt_tokens=gen.prompt_tokens,
        completion_tokens=gen.completion_tokens,
        estimated_cost_usd=round(cost_usd, 6),
        error_message=error_msg,
        overall_score=overall,
    )
