import re

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    return _NON_ALNUM.sub("-", text.lower()).strip("-")


def is_blank(value: str | None) -> bool:
    return value is None or not value.strip()


def clamp(value: float, low: float, high: float) -> float:
    if low > high:
        raise ValueError(f"low ({low}) is greater than high ({high})")
    return max(low, min(value, high))
