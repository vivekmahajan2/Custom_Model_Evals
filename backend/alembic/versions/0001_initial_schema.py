"""Initial schema with 10 core tables

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "database_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("db_type", sa.String(length=50), nullable=False),
        sa.Column("connection_uri_encrypted", sa.Text(), nullable=True),
        sa.Column("sqlite_file_path", sa.String(length=512), nullable=True),
        sa.Column("schema_cache_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_database_connections_name"), "database_connections", ["name"], unique=True)

    op.create_table(
        "datasets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("db_connection_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["db_connection_id"], ["database_connections.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_datasets_name"), "datasets", ["name"], unique=True)

    op.create_table(
        "dataset_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("changelog", sa.Text(), nullable=False),
        sa.Column("test_case_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_dataset_versions_dataset_id"), "dataset_versions", ["dataset_id"], unique=False)

    op.create_table(
        "test_cases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_id", sa.String(length=120), nullable=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("db_id", sa.String(length=120), nullable=False),
        sa.Column("reference_sql", sa.Text(), nullable=False),
        sa.Column("schema_override", sa.Text(), nullable=True),
        sa.Column("difficulty", sa.String(length=50), nullable=False),
        sa.Column("expected_result_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("order_sensitive", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_version_id"], ["dataset_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_test_cases_dataset_version_id"), "test_cases", ["dataset_version_id"], unique=False)

    op.create_table(
        "model_configurations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("display_name", sa.String(length=150), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("model_slug", sa.String(length=200), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("max_tokens", sa.Integer(), nullable=False),
        sa.Column("input_cost_per_1m", sa.Float(), nullable=False),
        sa.Column("output_cost_per_1m", sa.Float(), nullable=False),
        sa.Column("encrypted_api_key", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_model_configurations_model_slug"), "model_configurations", ["model_slug"], unique=False)

    op.create_table(
        "evaluation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("total_tasks", sa.Integer(), nullable=False),
        sa.Column("completed_tasks", sa.Integer(), nullable=False),
        sa.Column("config_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dataset_version_id"], ["dataset_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_evaluation_runs_dataset_version_id"), "evaluation_runs", ["dataset_version_id"], unique=False)
    op.create_index(op.f("ix_evaluation_runs_status"), "evaluation_runs", ["status"], unique=False)

    op.create_table(
        "evaluation_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evaluation_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_config_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_accuracy", sa.Float(), nullable=False),
        sa.Column("exact_match_string", sa.Float(), nullable=False),
        sa.Column("exact_match_ast", sa.Float(), nullable=False),
        sa.Column("syntax_validity_rate", sa.Float(), nullable=False),
        sa.Column("execution_success_rate", sa.Float(), nullable=False),
        sa.Column("schema_linking_accuracy", sa.Float(), nullable=False),
        sa.Column("hallucination_rate", sa.Float(), nullable=False),
        sa.Column("avg_generation_latency_ms", sa.Float(), nullable=False),
        sa.Column("avg_execution_latency_ms", sa.Float(), nullable=False),
        sa.Column("total_duration_ms", sa.Float(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False),
        sa.Column("avg_overall_score", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["evaluation_run_id"], ["evaluation_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_config_id"], ["model_configurations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_evaluation_metrics_evaluation_run_id"), "evaluation_metrics", ["evaluation_run_id"], unique=False)
    op.create_index(op.f("ix_evaluation_metrics_model_config_id"), "evaluation_metrics", ["model_config_id"], unique=False)

    op.create_table(
        "evaluation_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evaluation_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("test_case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_config_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("db_id", sa.String(length=120), nullable=False),
        sa.Column("model_name", sa.String(length=150), nullable=False),
        sa.Column("generated_sql", sa.Text(), nullable=True),
        sa.Column("reference_sql", sa.Text(), nullable=False),
        sa.Column("generated_result_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("expected_result_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("syntax_valid", sa.Boolean(), nullable=False),
        sa.Column("execution_success", sa.Boolean(), nullable=False),
        sa.Column("execution_accuracy", sa.Boolean(), nullable=False),
        sa.Column("exact_match_string", sa.Boolean(), nullable=False),
        sa.Column("exact_match_ast", sa.Boolean(), nullable=False),
        sa.Column("schema_linking_score", sa.Float(), nullable=False),
        sa.Column("hallucinated_references_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("generation_latency_ms", sa.Float(), nullable=False),
        sa.Column("execution_latency_ms", sa.Float(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evaluation_run_id"], ["evaluation_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_config_id"], ["model_configurations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_case_id"], ["test_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_evaluation_results_evaluation_run_id"), "evaluation_results", ["evaluation_run_id"], unique=False)
    op.create_index(op.f("ix_evaluation_results_model_config_id"), "evaluation_results", ["model_config_id"], unique=False)
    op.create_index(op.f("ix_evaluation_results_test_case_id"), "evaluation_results", ["test_case_id"], unique=False)

    op.create_table(
        "reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evaluation_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["evaluation_run_id"], ["evaluation_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_reports_evaluation_run_id"), "reports", ["evaluation_run_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_reports_evaluation_run_id"), table_name="reports")
    op.drop_table("reports")
    op.drop_index(op.f("ix_evaluation_results_test_case_id"), table_name="evaluation_results")
    op.drop_index(op.f("ix_evaluation_results_model_config_id"), table_name="evaluation_results")
    op.drop_index(op.f("ix_evaluation_results_evaluation_run_id"), table_name="evaluation_results")
    op.drop_table("evaluation_results")
    op.drop_index(op.f("ix_evaluation_metrics_model_config_id"), table_name="evaluation_metrics")
    op.drop_index(op.f("ix_evaluation_metrics_evaluation_run_id"), table_name="evaluation_metrics")
    op.drop_table("evaluation_metrics")
    op.drop_index(op.f("ix_evaluation_runs_status"), table_name="evaluation_runs")
    op.drop_index(op.f("ix_evaluation_runs_dataset_version_id"), table_name="evaluation_runs")
    op.drop_table("evaluation_runs")
    op.drop_index(op.f("ix_model_configurations_model_slug"), table_name="model_configurations")
    op.drop_table("model_configurations")
    op.drop_index(op.f("ix_test_cases_dataset_version_id"), table_name="test_cases")
    op.drop_table("test_cases")
    op.drop_index(op.f("ix_dataset_versions_dataset_id"), table_name="dataset_versions")
    op.drop_table("dataset_versions")
    op.drop_index(op.f("ix_datasets_name"), table_name="datasets")
    op.drop_table("datasets")
    op.drop_index(op.f("ix_database_connections_name"), table_name="database_connections")
    op.drop_table("database_connections")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
