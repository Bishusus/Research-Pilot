"""Identifier helpers."""

from __future__ import annotations

import uuid


def new_id(prefix: str) -> str:
    """Create a short, URL-safe identifier with a readable prefix."""
    return f"{prefix}_{uuid.uuid4().hex[:20]}"
