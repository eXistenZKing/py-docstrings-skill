# Before / after examples

## `rewrite`: filler and repeated types removed, stale fact fixed

Before:

```python
def get_active_users(db: Session, limit: int = 100) -> list[User]:
    """
    This function is used to get the active users from the database.

    In order to get the users, it queries the database and filters
    them by the is_active flag, then returns them as a list.

    Args:
        db (Session): The database session.
        limit (int): The limit.
        offset (int): The offset.

    Returns:
        list[User]: A list of users.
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
    """Return active, not soft-deleted users, newest first.

    Args:
        limit: Maximum number of users; there is no pagination.
    """
```

Report line: "`get_active_users`: docstring documented a non-existent
`offset` parameter."

## `rewrite`: an already good docstring stays as is

```python
def parse_duration(value: str) -> int:
    """Parse "1h30m"-style durations into seconds.

    Raises:
        ValueError: Unknown unit or empty string.
    """
```

No change: concise, accurate, practical.

## `add`: function with side effects and errors

```python
def publish(event: Event, *, retries: int = 3) -> str:
    """Publish an event to the broker and return its message id.

    Retries only on connection errors, with a 1 s pause. The event is
    serialized with `event.model_dump_json()`; non-JSON fields fail fast.

    Raises:
        BrokerUnavailable: All attempts failed.
        pydantic.ValidationError: The event cannot be serialized.
    """
```

## `add`: property and class

```python
class Quota:
    """Monthly API quota of one tenant, reset on the 1st (UTC)."""

    @property
    def remaining(self) -> int:
        """Requests left this month; never negative."""
```

## `add`: obvious function — one line is enough

```python
def full_name(self) -> str:
    """Return "First Last", skipping the empty parts."""
```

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
```

After (Markdown for Swagger; internal notes after `\f`):

```python
@router.get("/users/{user_id}", response_model=UserOut)
async def get_user(user_id: int, db=Depends(get_db), _=Depends(require_staff)):
    """Get a user profile, including deactivated users.

    Requires a staff account.

    - **404** — user not found.
    """
```

`user_id` and the response shape are already in the OpenAPI schema, so
they are not repeated.

## `add`: Typer command (docstring is `--help`)

```python
@app.command()
def purge(days: int = 30) -> None:
    """Delete uploaded files older than DAYS from storage.

    Irreversible. Files referenced by active orders are kept.
    """
```

## `add`: module

```python
"""Retry and backoff helpers for outbound HTTP calls.

All delays are in seconds. Functions here never sleep in async code: use
the `*_async` variants inside the event loop.
"""
```
