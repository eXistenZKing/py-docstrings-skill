from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def paginate(
    items: Sequence[T],
    page: int = 1,
    per_page: int = 20,
    *,
    clamp: bool = True,
) -> list[T]:
    if per_page < 1:
        raise ValueError("per_page must be positive")
    if not items:
        return []
    last_page = (len(items) - 1) // per_page + 1
    if clamp:
        page = min(max(page, 1), last_page)
    start = (page - 1) * per_page
    return list(items[start:start + per_page])


def connect(
    host: str = "localhost",
    port: int = 5432,
    timeout: float | None = None,
    retries: int = 0,
) -> dict[str, object]:
    return {
        "host": host,
        "port": port,
        "timeout": 30.0 if timeout is None else timeout,
        "attempts": retries + 1,
    }
