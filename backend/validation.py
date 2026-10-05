"""Shared request-validation utilities.

Centralizes the recursive payload-size guard used to prevent memory/CPU DoS on
JSON-heavy endpoints (audit, pws, pqr, wpq, ndt, materials). Endpoints with a
Pydantic request model can simply inherit :class:`SizeLimitedModel`.
"""

from typing import Any, Optional

from pydantic import BaseModel, model_validator

# Field-level quotas (recursive)
MAX_STR_LEN = 10000
MAX_LIST_ITEMS = 1000
MAX_DEPTH = 8

# Hard request-body cap enforced by middleware in backend/main.py
MAX_BODY_BYTES = 8 * 1024 * 1024  # 8 MB


def payload_too_large(data: Any, depth: int = 0) -> Optional[str]:
    """Return an error message if ``data`` violates size quotas, else ``None``."""
    if depth > MAX_DEPTH:
        return "Payload iç içe geçme derinliği çok fazla."
    if isinstance(data, str):
        return f"Metin alanı {MAX_STR_LEN} karakteri aşamaz." if len(data) > MAX_STR_LEN else None
    if isinstance(data, dict):
        for value in data.values():
            err = payload_too_large(value, depth + 1)
            if err:
                return err
    elif isinstance(data, (list, tuple)):
        if len(data) > MAX_LIST_ITEMS:
            return f"Liste en fazla {MAX_LIST_ITEMS} öğe içerebilir."
        for value in data:
            err = payload_too_large(value, depth + 1)
            if err:
                return err
    return None


class SizeLimitedModel(BaseModel):
    """Base model that rejects oversized or over-nested payloads on construction."""

    @model_validator(mode="after")
    def _guard_size(self):
        err = payload_too_large(self.model_dump())
        if err:
            raise ValueError(err)
        return self
