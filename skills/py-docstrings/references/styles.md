# Docstring style templates

Use the project's style. Show only the sections that carry information;
these templates list every section only so you know the syntax.

## Google (default)

```python
def fetch(url: str, timeout: float = 5.0, *, retries: int = 3) -> bytes:
    """Download a resource, retrying on connection errors.

    Retries use exponential backoff starting at 0.5 s. HTTP errors
    (4xx/5xx) are not retried.

    Args:
        timeout: Per-attempt timeout in seconds, not total.
        retries: Extra attempts after the first one; 0 disables retries.

    Returns:
        Raw response body; empty for 204 responses.

    Raises:
        httpx.HTTPStatusError: Response status is 4xx or 5xx.
        httpx.ConnectError: All attempts failed to connect.

    Example:
        >>> fetch("https://example.com/health", retries=0)
        b'ok'
    """
```

Notes: `url` is omitted from `Args:` because its meaning is obvious.
Other sections: `Yields:`, `Attributes:` (classes), `Note:`, `Warning:`,
`See Also:`, `Todo:`. Types in `Args:` only when the signature lacks
annotations: `timeout (float): ...`.

Class:

```python
class RateLimiter:
    """Token bucket limiter shared by all coroutines of one process.

    Not safe across processes: use `RedisRateLimiter` there.

    Args:
        rate: Tokens added per second.
        burst: Bucket capacity; requests above it wait.
    """
```

Module (first statement in the file, before imports):

```python
"""Billing API client: invoices, refunds and webhook signature checks."""
```

## NumPy

```python
def resample(series: pd.Series, freq: str) -> pd.Series:
    """Resample a time series, forward-filling gaps.

    Parameters
    ----------
    freq
        Pandas offset alias, e.g. ``"15min"`` or ``"1D"``.

    Returns
    -------
    pd.Series
        New series; the input is not modified.

    Raises
    ------
    ValueError
        If the index is not a ``DatetimeIndex``.
    """
```

Sections: `Parameters`, `Returns`, `Yields`, `Raises`, `Warns`,
`See Also`, `Notes`, `Examples`, `Attributes` (classes). Underline length
equals the header length.

## Sphinx / reST

```python
def resample(series, freq):
    """Resample a time series, forward-filling gaps.

    :param freq: Pandas offset alias, e.g. ``"15min"``.
    :type freq: str
    :returns: New series; the input is not modified.
    :rtype: pandas.Series
    :raises ValueError: If the index is not a ``DatetimeIndex``.
    """
```

Use `:type:` / `:rtype:` only when the signature has no annotations.
Inline code is double backticks in reST, single in Markdown.

## Summary-line placement

- `D212` (ruff/pydocstyle "multi-line-summary-first-line"): summary
  directly after `"""` — the default here and the Google/NumPy common
  practice.
- `D213`: summary on the line after `"""`. Use only if the project selects
  it or already does it consistently.
