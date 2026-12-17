"""Pydantic v2 request and response schemas for SQL-EvalForge."""
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=2)


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Databases ---
class DatabaseCreate(BaseModel):
    name: str
    db_type: str = "sqlite"
    connection_uri: Optional[str] = None
    sqlite_file_path: Optional[str] = None


class DatabaseOut(BaseModel):
    id: str
    name: str
    db_type: str
    is_active: bool
    created_at: datetime


# --- Playground ---
class PlaygroundGenerateRequest(BaseModel):
    question: str
    db_id: str
    model_id: str


class PlaygroundGenerateResponse(BaseModel):
    sql: str
    generation_latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    error: Optional[str] = None


class PlaygroundExecuteRequest(BaseModel):
    sql: str
    db_id: str


class PlaygroundExecuteResponse(BaseModel):
    success: bool
    columns: list[str] = []
    rows: list[list[Any]] = []
    row_count: int = 0
    truncated: bool = False
    execution_latency_ms: float = 0.0
    error: Optional[str] = None


# --- Datasets ---
class TestCaseIn(BaseModel):
    external_id: Optional[str] = None
    question: str
    db_id: str
    reference_sql: str
    schema_override: Optional[str] = None
    difficulty: Optional[str] = "medium"
    expected_result_json: Optional[dict[str, Any]] = None
    tags: list[str] = []
    order_sensitive: bool = False


class TestCaseOut(TestCaseIn):
    id: str
    dataset_version_id: str


class DatasetCreate(BaseModel):
    name: str
    description: Optional[str] = None
    db_connection_id: Optional[str] = None
    tags: list[str] = []
    test_cases: list[TestCaseIn] = []


class DatasetOut(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    tags: list[str] = []
    latest_version_id: Optional[str] = None
    latest_version_number: int = 1
    test_case_count: int = 0
    created_at: datetime


# --- Models ---
class ModelConfigIn(BaseModel):
    display_name: str
    provider: str = "openrouter"
    model_slug: str
    temperature: float = 0.0
    max_tokens: int = 800
    input_cost_per_1m: float = 0.0
    output_cost_per_1m: float = 0.0
    api_key: Optional[str] = None
    is_active: bool = True


class ModelConfigOut(BaseModel):
    id: str
    display_name: str
    provider: str
    model_slug: str
    temperature: float
    max_tokens: int
    input_cost_per_1m: float
    output_cost_per_1m: float
    has_custom_key: bool = False
    is_active: bool


class ModelCompareRequest(BaseModel):
    dataset_version_id: Optional[str] = None
    evaluation_run_id: Optional[str] = None
    model_ids: list[str] = []


# --- Evaluations ---
class EquivalenceConfigIn(BaseModel):
    column_order_sensitive: bool = False
    row_order_sensitive: bool = False
    null_equals_null: bool = True
    numeric_tolerance: float = 1e-4
    duplicate_row_sensitive: bool = True
    flexible_column_count: bool = False


class EvaluationRunCreate(BaseModel):
    dataset_version_id: str
    model_ids: list[str]
    metrics: list[str] = [
        "execution_accuracy",
        "exact_match",
        "syntax_validity",
        "execution_success",
        "schema_linking",
        "hallucination",
    ]
    equivalence: EquivalenceConfigIn = EquivalenceConfigIn()
    timeout_seconds: float = 5.0
    max_rows: int = 1000


class EvaluationRunOut(BaseModel):
    id: str
    dataset_version_id: str
    dataset_name: str = ""
    status: str
    total_tasks: int
    completed_tasks: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    created_at: datetime
    metrics: list[dict[str, Any]] = []


# --- Settings ---
class ScoringWeightsIn(BaseModel):
    execution_accuracy: float = 0.50
    execution_success: float = 0.15
    syntax_validity: float = 0.10
    schema_linking: float = 0.15
    exact_match_ast: float = 0.10
    hallucination_penalty: float = 0.10


class SettingsOut(BaseModel):
    scoring_weights: ScoringWeightsIn
    sandbox_timeout_seconds: float
    sandbox_max_rows: int
    openrouter_configured: bool
    groq_configured: bool
