from __future__ import annotations

import re
from datetime import datetime, timezone


def parse_dt(value) -> datetime | None:
    """Parse une date ISO 8601. Vide -> None. Sans fuseau -> supposée UTC. Invalide -> ValueError."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip()
        if not s:
            return None
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def slug(value: str | None, default: str = "csv") -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", (value or "").strip().lower()).strip("_")
    return s or default


def to_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
