from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import mask_secret
from app.evaluators.scorer import DEFAULT_WEIGHTS
from app.models import User

router = APIRouter(prefix="/api/settings", tags=["settings"])

# In-memory runtime settings store (initialized from env + defaults)
_RUNTIME_SETTINGS: dict[str, Any] = {
    "scoring_weights": dict(DEFAULT_WEIGHTS),
    "equivalence_defaults": {
        "column_order_sensitive": False,
        "row_order_sensitive": False,
        "null_equals_null": True,
        "numeric_tolerance": 1e-4,
        "duplicate_row_sensitive": True,
        "flexible_column_count": False,
    },
    "sandbox_limits": {
        "timeout_seconds": get_settings().SANDBOX_TIMEOUT_SECONDS,
        "max_rows": get_settings().SANDBOX_MAX_ROWS,
    },
}


class SettingsUpdate(BaseModel):
    scoring_weights: dict[str, float] | None = None
    equivalence_defaults: dict[str, Any] | None = None
    sandbox_limits: dict[str, Any] | None = None


@router.get("")
def get_app_settings(_: User = Depends(get_current_user)) -> dict[str, Any]:
    s = get_settings()
    return {
        **_RUNTIME_SETTINGS,
        "providers": {
            "openrouter_configured": bool(s.OPENROUTER_API_KEY),
            "openrouter_key_masked": mask_secret(s.OPENROUTER_API_KEY),
            "groq_configured": bool(s.GROQ_API_KEY),
            "groq_key_masked": mask_secret(s.GROQ_API_KEY),
        },
    }


@router.put("")
def update_app_settings(
    payload: SettingsUpdate,
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    if payload.scoring_weights is not None:
        _RUNTIME_SETTINGS["scoring_weights"] = payload.scoring_weights
    if payload.equivalence_defaults is not None:
        _RUNTIME_SETTINGS["equivalence_defaults"].update(payload.equivalence_defaults)
    if payload.sandbox_limits is not None:
        _RUNTIME_SETTINGS["sandbox_limits"].update(payload.sandbox_limits)
    return _RUNTIME_SETTINGS
