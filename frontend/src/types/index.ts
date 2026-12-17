export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

export interface DatabaseConnection {
  id: string;
  name: string;
  db_type: string;
  is_active: boolean;
  created_at: string;
}

export interface Dataset {
  id: string;
  name: string;
  description?: string;
  tags: string[];
  latest_version_id?: string;
  latest_version_number: number;
  test_case_count: number;
  created_at: string;
}

export interface TestCase {
  id: string;
  dataset_version_id: string;
  external_id?: string;
  question: string;
  db_id: string;
  reference_sql: string;
  difficulty?: string;
  tags: string[];
  order_sensitive: boolean;
}

export interface ModelConfig {
  id: string;
  display_name: string;
  provider: string;
  model_slug: string;
  temperature: number;
  max_tokens: number;
  input_cost_per_1m: number;
  output_cost_per_1m: number;
  has_custom_key: boolean;
  is_active: boolean;
}

export interface EvaluationMetric {
  model_config_id: string;
  model_name: string;
  total_cases: number;
  execution_accuracy: number;
  exact_match_string: number;
  exact_match_ast: number;
  syntax_validity_rate: number;
  execution_success_rate: number;
  schema_linking_accuracy: number;
  hallucination_rate: number;
  avg_generation_latency_ms: number;
  avg_execution_latency_ms: number;
  total_duration_ms: number;
  estimated_cost_usd: number;
  avg_overall_score: number;
}

export interface EvaluationRun {
  id: string;
  dataset_version_id: string;
  dataset_name: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled";
  total_tasks: number;
  completed_tasks: number;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  created_at: string;
  metrics: EvaluationMetric[];
}

export interface EvaluationResultItem {
  id: string;
  test_case_id: string;
  model_config_id: string;
  question: string;
  db_id: string;
  model_name: string;
  generated_sql: string;
  reference_sql: string;
  generated_result_json?: { columns: string[]; rows: unknown[][] } | null;
  expected_result_json?: { columns: string[]; rows: unknown[][] } | null;
  syntax_valid: boolean;
  execution_success: boolean;
  execution_accuracy: boolean;
  exact_match_string: boolean;
  exact_match_ast: boolean;
  schema_linking_score: number;
  hallucinated_references: string[];
  generation_latency_ms: number;
  execution_latency_ms: number;
  estimated_cost_usd: number;
  error_message?: string;
  overall_score: number;
}
