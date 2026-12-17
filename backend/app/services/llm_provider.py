import re
import time
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.models import ModelConfiguration


@dataclass
class LLMGenerationResult:
    sql: str
    raw_response: str
    prompt_tokens: int
    completion_tokens: int
    generation_latency_ms: float
    estimated_cost_usd: float
    error_message: Optional[str] = None


def clean_sql(raw_text: str) -> str:
    """Strip markdown code fences and surrounding prose from LLM SQL output."""
    if not raw_text:
        return ""
    fence_match = re.search(r"```(?:sql)?\s*(.*?)```", raw_text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return raw_text.strip()


def estimate_cost_usd(
    prompt_tokens: int,
    completion_tokens: int,
    input_cost_per_1m: float,
    output_cost_per_1m: float,
) -> float:
    in_cost = (prompt_tokens / 1_000_000.0) * input_cost_per_1m
    out_cost = (completion_tokens / 1_000_000.0) * output_cost_per_1m
    return round(in_cost + out_cost, 6)


def _build_messages(question: str, schema_ddl: str, dialect: str = "sqlite") -> list[dict[str, str]]:
    system_prompt = (
        f"You are an expert {dialect.upper()} SQL assistant. "
        "Given the database schema and a user question, return ONLY a single valid read-only SQL query "
        "(SELECT or WITH ... SELECT). Do not include explanations or markdown unless fenced."
    )
    user_prompt = f"### Database Schema:\n{schema_ddl}\n\n### Question:\n{question}\n\n### SQL:"
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def generate_sql_with_model(
    model_config: ModelConfiguration,
    question: str,
    schema_ddl: str,
    dialect: str = "sqlite",
    timeout_seconds: float = 30.0,
) -> LLMGenerationResult:
    """Call OpenRouter or Groq chat completions API to generate SQL."""
    settings = get_settings()
    provider = (model_config.provider or "openrouter").lower()

    api_key = ""
    if model_config.encrypted_api_key:
        api_key = decrypt_secret(model_config.encrypted_api_key)
    if not api_key:
        api_key = settings.OPENROUTER_API_KEY if provider == "openrouter" else settings.GROQ_API_KEY

    if not api_key:
        return LLMGenerationResult(
            sql="",
            raw_response="",
            prompt_tokens=0,
            completion_tokens=0,
            generation_latency_ms=0.0,
            estimated_cost_usd=0.0,
            error_message=f"Missing API key for provider '{provider}'",
        )

    if provider == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
    else:
        url = "https://openrouter.ai/api/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model_config.model_slug,
        "messages": _build_messages(question, schema_ddl, dialect=dialect),
        "temperature": model_config.temperature,
        "max_tokens": model_config.max_tokens,
    }

    start = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

        raw_content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        prompt_tokens = int(usage.get("prompt_tokens", 0))
        completion_tokens = int(usage.get("completion_tokens", 0))
        cost = estimate_cost_usd(
            prompt_tokens,
            completion_tokens,
            model_config.input_cost_per_1m,
            model_config.output_cost_per_1m,
        )
        return LLMGenerationResult(
            sql=clean_sql(raw_content),
            raw_response=raw_content,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            generation_latency_ms=elapsed_ms,
            estimated_cost_usd=cost,
        )
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return LLMGenerationResult(
            sql="",
            raw_response="",
            prompt_tokens=0,
            completion_tokens=0,
            generation_latency_ms=elapsed_ms,
            estimated_cost_usd=0.0,
            error_message=str(exc),
        )
