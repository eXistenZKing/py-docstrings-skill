import json
from pathlib import Path

REQUIRED_KEYS = ("name", "version")


class ConfigError(Exception):
    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"{path}: {reason}")
        self.path = path
        self.reason = reason


def load_config(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ConfigError(path, f"invalid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ConfigError(path, "top level must be an object")
    missing = [k for k in REQUIRED_KEYS if not data.get(k)]
    if missing:
        raise ConfigError(path, f"missing keys: {', '.join(missing)}")
    data.setdefault("debug", False)
    return data


def safe_int(value: str, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
