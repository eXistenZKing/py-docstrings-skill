# Framework-specific docstring rules

Read the section for each framework the target uses. A framework rule wins
over the general rules in SKILL.md when they conflict, because here the
docstring is consumed by a tool, not only by a developer. The ground rules
still apply: every claim must come from code you read (handler,
dependencies, decorators, settings). Examples here are shortened to show
format; their claims stand for facts found in the omitted code.

Contents: [Web APIs: common rules](#web-apis-common-rules) ·
[FastAPI](#fastapi) · [Django Ninja](#django-ninja) ·
[Litestar](#litestar) · [Starlette](#starlette) · [Flask](#flask) ·
[Django](#django) · [Django REST framework](#django-rest-framework) ·
[aiohttp](#aiohttp) · [Sanic](#sanic) · [Click / Typer](#click--typer) ·
[Pydantic](#pydantic) · [ORM models](#orm-models) · [pytest](#pytest) ·
[Task queues](#task-queues) · [Telegram bots](#telegram-bots-aiogram-python-telegram-bot)

---

## Web APIs: common rules

Applies to every route handler (path operation function, view, endpoint).

1. **Find out who reads the docstring.** If the framework publishes it to
   OpenAPI / Swagger / Browsable API, the audience is the API client: write
   about HTTP behavior, not about Python internals.
2. **Do not duplicate the schema.** Whatever is already declared in code —
   path, method, `response_model`, `status_code`, parameter descriptions,
   `responses=`, tags — is already in the docs. Do not repeat it.
3. **Do document what the schema does not show:**
   - what the operation does for the client, in one line;
   - auth and permissions (derive them from dependencies, decorators,
     permission classes, middleware);
   - business rules and validation beyond the schema ("only the owner can
     cancel an order in status `paid`");
   - error responses raised in the handler or its dependencies
     (`HTTPException(404)`, `abort(409)`, `PermissionDenied`) with the
     condition, if they are not declared in `responses=`;
   - side effects: emails, background tasks, events, external API calls;
   - idempotency, pagination and sorting semantics, rate limits,
     caching headers.
4. Format: Markdown when the docstring is rendered by Swagger UI / ReDoc,
   reST when rendered by Sphinx or Django admindocs.
5. Status codes as a list: `- **404** — order not found.`

---

## FastAPI

- The path operation function's docstring becomes the OpenAPI
  `description` unless `description=` is passed to the decorator. The
  OpenAPI `summary` comes from `summary=` or the function name, not from
  the docstring.
- Swagger UI and ReDoc render it as **Markdown**.
- **`\f` (form feed) truncates** the OpenAPI description. Everything after
  `\f` is visible only in code. Put maintainer notes (transaction
  handling, internal events, `Args:` for internal callers) after `\f`.
  The docstring must **not** be raw (`r"""`), otherwise `\f` is two
  literal characters. Ruff's D301 flags the backslash and offers an
  unsafe fix to `r"""`: do not apply it; put `# noqa: D301` after the
  closing quotes.
- Auth: read `Depends(...)` / `Security(...)` in the signature and in the
  router (`APIRouter(dependencies=[...])`), then the dependency itself;
  name the requirement ("Requires the `admin` scope"). If the dependency
  cannot be read, do not guess the rule from its name.
- Errors: collect `HTTPException` raised in the handler and in its
  dependencies.
- Dependencies (`Depends` callables) are internal code: regular docstring
  saying what they provide and which HTTP errors they raise. For `yield`
  dependencies, say what happens on teardown (commit/rollback, close).
- Background work: `BackgroundTasks.add_task(...)` -> mention it as a side
  effect ("Sends the confirmation email after the response").
- WebSocket endpoints: describe the message protocol (what the client
  sends, what the server sends, when it closes and with which code).
- Request/response models: see [Pydantic](#pydantic) — their class
  docstrings are public too.

```python
@router.post("/orders/{order_id}/cancel", status_code=204)
async def cancel_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Cancel an order and refund the payment.

    Only the order owner can cancel, and only before shipping.
    Repeated calls for a cancelled order also return 204.

    - **403** — the order belongs to another user.
    - **404** — order not found.
    - **409** — the order is already shipped.
    \f
    Commits the transaction itself; publishes `order.cancelled`.
    """
```

## Django Ninja

Same as FastAPI: the operation function docstring becomes the OpenAPI
description (Markdown) unless `description=` is set. Auth comes from
`auth=` on the operation, router or `NinjaAPI`. Schemas (`ninja.Schema`)
are Pydantic models.

## Litestar

- The handler docstring is used as the OpenAPI description only if
  `OpenAPIConfig(use_handler_docstrings=True)` and the handler has no
  `description=`. Check the config: if it is on, write client-facing
  Markdown; otherwise the docstring is internal.
- Guards (`guards=[...]`) define auth; mention them.
- `raises=[...]` already documents exceptions in the schema; do not repeat.

## Starlette

- `SchemaGenerator` parses **YAML after a `---` line** in endpoint
  docstrings into the OpenAPI operation. Keep the YAML exactly (it is
  indentation-sensitive); edit only the text above `---`.
- Without schema generation the docstring is internal: describe route,
  method, auth middleware, errors.

## Flask

- Plain Flask does not publish docstrings: write a normal internal
  docstring mentioning method(s), auth decorators (`@login_required`),
  `abort(...)` codes, redirects, template rendered.
- **flasgger**: the OpenAPI spec is YAML after `---` in the view
  docstring. Never rewrite the YAML; improve only the text above it.
- **flask-smorest / apispec**: the first docstring line becomes the
  operation `summary`, the rest the `description`; YAML may follow `---`.
  Keep the first line short and client-facing.
- **Flask-RESTX**: method docstrings of `Resource` classes appear in
  Swagger; same rules as flask-smorest.
- MethodView / Resource classes: class docstring describes the resource;
  each HTTP method (`get`, `post`…) gets its own short docstring.

## Django

- Function views: say which HTTP methods are handled, the URL name, access
  rules (`@login_required`, `@permission_required`, `@require_POST`),
  template and important context keys, redirects, form handling.
- Class-based views: the class docstring describes the page or endpoint;
  overridden hooks (`get_queryset`, `get_context_data`, `form_valid`)
  document only what is custom ("Limit to the current user's projects.").
- **django.contrib.admindocs**: if it is in `INSTALLED_APPS`, docstrings of
  views, models, template tags and filters are rendered in the admin with
  **reST**. Use reST there and its roles: `:model:`app_label.ModelName``,
  `:view:`, `:template:`, `:tag:`, `:filter:`.
- Model fields: user-facing documentation is `help_text` (code — do not
  change; suggest in the report).
- Management commands: `--help` text comes from the `help` attribute, not
  from the docstring. The class docstring is internal: say what it does,
  whether it is safe to rerun, and how long it runs on large data.
- Signals receivers: say which signal and sender, and what side effects
  happen.

## Django REST framework

- The view/viewset docstring is shown in the Browsable API (as Markdown if
  the `markdown` package is installed) and used by schema generators.
- Viewsets may use per-action sections in the class docstring (read by
  DRF's schema generation); keep this format if present:

  ```python
  class UserViewSet(viewsets.ModelViewSet):
      """
      list:
      Return active users, newest first.

      create:
      Register a user and send an activation email.
      """
  ```

- **drf-spectacular**: the method/view docstring becomes the operation
  description unless `@extend_schema(description=...)` is used. Write
  client-facing text; do not repeat what `@extend_schema` declares.
- Permissions: read `permission_classes`, `get_permissions()`,
  `authentication_classes`; throttling: `throttle_classes`.
- Custom `@action(detail=..., methods=[...])` methods: document like
  endpoints.
- Serializers: class docstring states which model/payload it represents and
  non-obvious validation (`validate_*`, `validate`).

## aiohttp

- Docstrings are internal unless aiohttp-apispec / aiohttp-swagger is
  used (then follow their format, usually YAML after `---`).
- Mention route and method (from `@routes.get(...)` or `router.add_*`),
  auth from middleware, raised `web.HTTP*` exceptions and their meaning,
  streaming responses.
- Class-based `web.View`: same as Flask MethodView.

## Sanic

- With Sanic Extensions OpenAPI, the first docstring line becomes the
  `summary` and the rest the `description`; a YAML block introduced by an
  `openapi:` line is parsed into the operation. Keep that block intact.
- Otherwise write an internal docstring like for aiohttp.

## Click / Typer

- **The command's docstring is the `--help` text shown to end users.**
  Write for the CLI user: what the command does, side effects, an
  invocation example if useful. No `Args:` / `Returns:` sections — option
  help belongs in `help=` (code; suggest it in the report).
- The first sentence becomes the short help in Click's command list,
  shortened with `...` to fit (`get_short_help_str`, default limit 45
  characters): keep it short.
- Click re-wraps paragraphs. A line containing only `\b` before a
  paragraph disables rewrapping for it (lists, examples).
- `\f` cuts the help text: maintainer notes go after it.
- Docstrings with `\b` / `\f` must not be raw (see the D301 note under
  FastAPI).
- Typer: same rules; its Rich help also honors `\f` and `\b` (checked
  with Typer 0.29) and lists the whole first paragraph as the short
  help. The default `rich_markup_mode="rich"` interprets Rich console
  markup such as `[bold]...[/bold]` in docstrings; `"markdown"` renders
  Markdown. Run `--help` after editing to see the result.
- Group callbacks (`@app.callback()`, `@click.group()`): the docstring is
  the help for the whole group.

```python
@app.command()
def sync(dry_run: bool = False) -> None:
    """Pull invoices from the billing API into the local database.

    Safe to rerun: existing invoices are updated, not duplicated.

    \b
    Example:
        app sync --dry-run
    \f
    Uses the BILLING_TOKEN env var; runs ~2 min per 10k invoices.
    """
```

## Pydantic

- **v2 puts the model's class docstring into JSON Schema as the model
  `description`**, so it appears in FastAPI / Ninja OpenAPI docs. For API
  models: one or two client-facing sentences; no `Attributes:` section
  (it would leak into the public schema as raw text).
- Field documentation belongs in `Field(description=...)`. If the model
  has `model_config = ConfigDict(use_attribute_docstrings=True)`,
  attribute docstrings (string literal right after the field) become
  field descriptions — then those are legitimate public docs.
- Validators (`@field_validator`, `@model_validator`): one line on the rule
  enforced.
- `BaseSettings`: list the env prefix and non-obvious variables, defaults
  that matter in production.
- Internal (non-API) models: normal Google/NumPy class docstring is fine.

## ORM models

SQLAlchemy, Django ORM, SQLModel, Tortoise:

- Class docstring: what an instance represents, important invariants,
  soft-delete semantics, ownership/tenancy, unusual indexes or unique
  constraints that drive behavior.
- Do not list every column. Document only columns with non-obvious
  meaning, units or states (enum-like status fields).
- Hybrid properties / custom managers / querysets: say what they filter or
  compute and whether they hit the DB.

## pytest

- **Fixture docstrings are shown by `pytest --fixtures`**: say what the
  fixture provides, its scope if it matters (shared state between tests),
  and what cleanup it does.
- `conftest.py` module docstring: what kind of fixtures live there.
- Test functions usually need no docstring when the name states the
  scenario. If one is added, a single line with the scenario and the
  expected outcome.

## Task queues

Celery, RQ, Dramatiq, arq, Taskiq:

- Who enqueues it / on which schedule (beat), retry policy and whether the
  task is idempotent (it must be safe to run twice when retries are on).
- Arguments are serialized: mention ids vs objects, size limits.
- Side effects and timeouts (`soft_time_limit`, `max_retries`).

## Telegram bots (aiogram, python-telegram-bot)

- Handler docstring: what triggers it (command, filter, callback data
  prefix, FSM state), what the user sees, state transitions
  (`state.set_state(...)`, `state.clear()`), side effects.
- Routers / middlewares: what they filter or inject into handler data.
