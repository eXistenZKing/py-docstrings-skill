from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable, Mapping
from typing import Any, TypeVar

K = TypeVar("K", bound=Hashable)
Row = Mapping[str, Any]


def group_by(
    rows: Iterable[Row],
    key: Callable[[Row], K] | str,
    *,
    default: K | None = None,
) -> dict[K | None, list[Row]]:
    get_key = (lambda row: row.get(key, default)) if isinstance(key, str) else key
    groups: dict[K | None, list[Row]] = {}
    for row in rows:
        groups.setdefault(get_key(row), []).append(row)
    return groups


def index_by(rows: Iterable[Row], field: str) -> dict[Any, Row]:
    result: dict[Any, Row] = {}
    for row in rows:
        result[row[field]] = row
    return result
