import copy


def merge_settings(base, override=None, *, deep=True):
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if deep and isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_settings(result[key], value, deep=True)
        else:
            result[key] = value
    return result


def chunked(seq, n):
    if n <= 0:
        raise ValueError("n must be positive")
    return [seq[i:i + n] for i in range(0, len(seq), n)]


def describe(obj, verbose: bool = False) -> str:
    name = getattr(obj, "__name__", type(obj).__name__)
    return f"{name}: {obj!r}" if verbose else name
