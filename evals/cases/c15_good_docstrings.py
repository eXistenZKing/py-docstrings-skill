"""Duration parsing and formatting for values like ``"1h30m"``."""

import re
import warnings

_PART = re.compile(r"(\d+)([hms])")
_FACTORS = {"h": 3600, "m": 60, "s": 1}


def parse_duration(value: str) -> int:
    """Parse a ``"1h30m"``-style duration into seconds.

    Units are ``h``, ``m``, ``s`` in any order; repeated units add up.

    Raises:
        ValueError: The string is empty or contains anything else.
    """
    parts = _PART.findall(value)
    if not parts or "".join(n + u for n, u in parts) != value:
        raise ValueError(f"invalid duration: {value!r}")
    return sum(int(n) * _FACTORS[u] for n, u in parts)


def format_duration(seconds: int) -> str:
    """Format seconds as ``"1h30m"``, omitting zero parts.

    Zero is formatted as ``"0s"``.

    >>> format_duration(5400)
    '1h30m'
    """
    if seconds == 0:
        return "0s"
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return "".join(f"{n}{u}" for n, u in ((h, "h"), (m, "m"), (s, "s")) if n)


def to_minutes(value: str) -> int:
    """Return the duration in whole minutes, rounded down.

    .. deprecated:: 2.0
       Use ``parse_duration(value) // 60``.
    """
    warnings.warn("to_minutes is deprecated", DeprecationWarning, stacklevel=2)
    return parse_duration(value) // 60
