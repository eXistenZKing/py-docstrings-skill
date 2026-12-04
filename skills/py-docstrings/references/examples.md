# Before / after examples

Every example shows the code, so each claim in the docstring can be
traced to a line. Google style unless noted.

## `rewrite`: stale facts, filler and repeated types

Before:

```python
def get_active_users(db: Session, limit: int = 100) -> list[User]:
    """
    This function is used to get the active users from the database.

    Args:
        db (Session): The database session.
        limit (int): The limit.
        offset (int): The offset.

    Returns:
        list[User]: A list of users.

    Raises:
        NotFoundError: If there are no users.
    """
    return (
        db.query(User)
        .filter(User.is_active, User.deleted_at.is_(None))
        .order_by(User.created_at.desc())
        .limit(limit)
        .all()
    )
```

After:

```python
def get_active_users(db: Session, limit: int = 100) -> list[User]:
    """Return up to ``limit`` active, not soft-deleted users, newest first.

    An empty list means no active users; there is no offset/pagination.
    """
```

Report: "`get_active_users`: docstring documented a non-existent
`offset` parameter and a `NotFoundError` that is never raised." The one
parameter worth explaining fits in the summary, so there is no `Args:`
section to keep complete.

## `rewrite`: a good docstring stays byte for byte

```python
def parse_duration(value: str) -> int:
    """Parse a ``"1h30m"``-style duration into seconds.

    Raises:
        ValueError: The string is empty or has an unknown unit.
    """
    parts = _PART.findall(value)
    if not parts or "".join(n + u for n, u in parts) != value:
        raise ValueError(f"invalid duration: {value!r}")
    return sum(int(n) * _FACTORS[u] for n, u in parts)
```

No change: accurate, concise, lint-clean.

## `add`: do not fill gaps with plausible behavior

```python
class Notifier:
    def __init__(self, client: "PushClient") -> None:
        self._client = client

    def notify(self, user: User, text: str) -> str:
        if not user.push_token:
            raise MissingTokenError(user.id)
        return self._client.send(user.push_token, text[:240])
```

Bad (retries, `ConnectionError` and "delivered" are not in this code):

```python
        """Send a push notification, retrying up to 3 times.

        Returns:
            The delivery receipt once the message is delivered.

        Raises:
            ConnectionError: The push service is unreachable.
        """
```

Good:

```python
        """Send a push notification; text is cut to 240 characters.

        Returns:
            Whatever ``PushClient.send`` returns for the message.

        Raises:
            MissingTokenError: The user has no push token.
        """
```

Report: "Unverified: retry and error behavior of `PushClient.send` (not
in the target)."

## `add`: side effects and errors

```python
def publish(event: Event, *, retries: int = 3) -> str:
    """Publish an event to the broker and return its message id.

    Retries only on ``ConnectionError``, sleeping 1 s between attempts.

    Args:
        event: Serialized with ``model_dump_json()``.
        retries: Extra attempts after the first one; 0 disables retries.

    Raises:
        BrokerUnavailable: All attempts failed to connect.
    """
    payload = event.model_dump_json()
    for attempt in range(retries + 1):
        try:
            return _broker.send(event.topic, payload)
        except ConnectionError as exc:
            if attempt == retries:
                raise BrokerUnavailable(event.topic) from exc
            time.sleep(1)
```

## `add`: class, constructor and property

```python
class Quota:
    """Monthly API quota of one tenant."""

    def __init__(self, limit: int, used: int = 0) -> None:
        """Create a quota.

        Args:
            limit: Requests allowed per calendar month.
            used: Requests already made this month.
        """
        self.limit = limit
        self.used = used

    @property
    def remaining(self) -> int:
        """Requests left this month; never negative."""
        return max(self.limit - self.used, 0)
```

## `add`: generator

```python
def iter_pages(client: Client, url: str) -> Iterator[list[dict]]:
    """Fetch a paginated collection lazily, one request per page.

    Follows ``next`` links until a page has none.

    Yields:
        The ``items`` list of each page.
    """
    while url:
        page = client.get(url).json()
        yield page["items"]
        url = page.get("next")
```

## `add`: decorator factory

```python
def cached(ttl: float) -> Callable[[F], F]:
    """Cache results per positional arguments for ``ttl`` seconds.

    Arguments must be hashable; keyword arguments bypass the cache.
    The cache is per process and is never pruned.
    """
    def decorator(func: F) -> F:
        store: dict[tuple, tuple[float, Any]] = {}

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if kwargs:
                return func(*args, **kwargs)
            hit = store.get(args)
            if hit and time.monotonic() - hit[0] < ttl:
                return hit[1]
            value = func(*args)
            store[args] = (time.monotonic(), value)
            return value

        return wrapper

    return decorator
```

## `add`: parameters without annotations

```python
def chunked(seq, n):
    """Split ``seq`` into slices of ``n`` items; the last may be shorter.

    ``seq`` must support ``len()`` and slicing; chunks keep its type.

    Raises:
        ValueError: ``n`` is zero or negative.
    """
    if n <= 0:
        raise ValueError("n must be positive")
    return [seq[i:i + n] for i in range(0, len(seq), n)]
```

The type is described by what the code needs, not guessed. Report:
"Suggest annotations for `chunked`."

## `rewrite`: FastAPI endpoint

Before:

```python
@router.get("/users/{user_id}", response_model=UserOut)
async def get_user(user_id: int, db=Depends(get_db), _=Depends(require_staff)):
    """
    Get user endpoint.

    :param user_id: id of user
    :param db: database
    :return: UserOut
    """
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    return user
```

After (Markdown for Swagger UI):

```python
    """Get a user profile, including deactivated users.

    Staff only.

    - **404** — user not found.
    """
```

`user_id` and the response shape are already in the OpenAPI schema.
"Including deactivated users" is stated because the query has no
`is_active` filter. "Staff only" is written after reading
`require_staff` in its module; if it cannot be read, leave the line out
and list it under "Unverified".

## `add`: Typer command (the docstring is `--help`)

```python
@app.command()
def purge(days: int = 30, dry_run: bool = False) -> None:
    """Delete uploaded files older than DAYS days.

    With --dry-run, only list the files.
    """
    for path in storage.older_than(days):
        if dry_run:
            typer.echo(path)
        else:
            storage.delete(path)
```

Not "Irreversible": whether `storage.delete` can be undone is not
visible here.

## `add`: module

```python
"""Retry and backoff helpers for outbound HTTP calls.

All delays are in seconds. Functions without the ``_async`` suffix
call ``time.sleep`` and must not be used inside the event loop.
"""
```
