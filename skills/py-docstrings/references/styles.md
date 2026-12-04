# Docstring style templates

Use the project's style. Show only the sections that carry information;
the templates below show several sections at once only to give the
syntax. Do not mix styles in one file.

Contents: [Google](#google) · [NumPy](#numpy) · [Sphinx / reST](#sphinx--rest) ·
[Prose](#prose) · [Summary-line placement](#summary-line-placement)

## Google

Reference: Google Python Style Guide, section 3.8.

```python
def split_amount(total_cents: int, parts: int) -> list[int]:
    """Split an amount into near-equal integer parts that add up to it.

    The first ``total_cents % parts`` parts get one extra cent.

    Args:
        total_cents: Amount to split, in cents; may be negative.
        parts: Number of parts; must be positive.

    Returns:
        A list of ``parts`` amounts, largest first.

    Raises:
        ValueError: ``parts`` is zero or negative.

    Example:
        >>> split_amount(100, 3)
        [34, 33, 33]
    """
    if parts <= 0:
        raise ValueError("parts must be positive")
    base, extra = divmod(total_cents, parts)
    return [base + 1] * extra + [base] * (parts - extra)
```

- `Args:` lists every parameter by name when present (ruff D417 checks
  this under `convention = "google"`); write `*args` and `**kwargs` with
  their stars. Types go in `Args:` only when the signature has no
  annotation: `parts (int): ...`.
- Other sections: `Yields:`, `Attributes:` (public attributes of a class),
  `Note:`, `Warning:`, `See Also:`, `Todo:`.
- Descriptive summaries ("Returns the…") are allowed by the Google guide
  if a file uses them consistently; ruff's google convention does not
  enforce D401.

Class with a hand-written constructor (arguments in `__init__`, as in the
Google guide and PEP 257):

```python
class RateLimiter:
    """Token bucket shared by all coroutines of one process.

    Not safe across processes: each process has its own bucket.
    """

    def __init__(self, rate: float, burst: int) -> None:
        """Create a full bucket.

        Args:
            rate: Tokens added per second.
            burst: Bucket capacity; larger requests always wait.
        """
```

Dataclass (generated constructor, so fields go in the class docstring):

```python
@dataclass(frozen=True)
class Window:
    """Half-open time interval ``[start, end)`` in UTC.

    Attributes:
        start: Inclusive start.
        end: Exclusive end; equal to ``start`` for an empty window.
    """

    start: datetime
    end: datetime
```

Generator:

```python
def read_chunks(path: Path, size: int = 65536) -> Iterator[bytes]:
    """Read a file in binary chunks; the file stays open while iterating.

    Yields:
        Chunks of ``size`` bytes; the last one may be shorter.
    """
```

## NumPy

Reference: numpydoc format guide. Constructor parameters go in the class
docstring under `Parameters`; no separate `__init__` docstring needed.

```python
def resample(series: pd.Series, freq: str) -> pd.Series:
    """Resample a time series, forward-filling gaps.

    Parameters
    ----------
    series : pd.Series
        Series with a ``DatetimeIndex``.
    freq : str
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

- Sections: `Parameters`, `Returns`, `Yields`, `Raises`, `Warns`,
  `See Also`, `Notes`, `Examples`, `Attributes` (classes). The underline
  is as long as the header.
- `name : type` is the numpydoc form; the type may be omitted
  (`freq` alone) if the project does so. `Returns` always names a type.
- The NumPy and pep257 ruff conventions enforce an imperative summary
  (D401).

## Sphinx / reST

```python
def resample(series, freq):
    """Resample a time series, forward-filling gaps.

    :param series: Series with a ``DatetimeIndex``.
    :type series: pandas.Series
    :param freq: Pandas offset alias, e.g. ``"15min"``.
    :type freq: str
    :returns: New series; the input is not modified.
    :rtype: pandas.Series
    :raises ValueError: If the index is not a ``DatetimeIndex``.
    """
```

Use `:type:` / `:rtype:` only when the signature has no annotations (with
`sphinx-autodoc-typehints` they come from the annotations). Inline code
is double backticks.

## Prose

Projects such as CPython and Django write docstrings as plain sentences
without sections. Keep that: mention parameters in the text where they
need explanation.

```python
def get_or_create(self, defaults=None, **kwargs):
    """
    Look up an object with the given kwargs, creating one if necessary.
    Return a tuple of (object, created), where created is a boolean
    specifying whether an object was created.
    """
```

## Summary-line placement

- `D212` (multi-line-summary-first-line): summary right after `"""`.
  Default here; common in Google and NumPy code.
- `D213` (multi-line-summary-second-line): summary on the line after
  `"""`. Use when the project selects it or already does it consistently
  (the prose example above).
