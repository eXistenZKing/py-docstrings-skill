---
name: py-docstrings
description: >-
  Rewrite existing Python docstrings or write missing ones so they follow
  PEP 8 / PEP 257, carry no filler, and give the reader practical facts
  (contracts, side effects, errors, units, framework behavior). Two modes:
  `rewrite` improves docstrings that already exist; `add` writes docstrings
  only where none exist. The target can be a file, a directory, an object
  name (module, class, function, method) or a free-form instruction.
  Framework-aware for route handlers (FastAPI, Flask, Django/DRF, Django
  Ninja, Litestar, Starlette, aiohttp, Sanic), CLI commands (Click, Typer),
  Pydantic models, pytest fixtures and bot handlers. Use when the user asks
  to document Python code, add docstrings, or fix, clean up, shorten or
  standardize docstrings.
argument-hint: "rewrite|add [file | dir | object | free-form instruction]"
---

# Python docstrings: `rewrite` and `add`

User request: `$ARGUMENTS`

If the line above is empty or still shows the placeholder literally, take the
mode and target from the user's message instead.

Helper scripts live in `scripts/` next to this file (in Claude Code:
`${CLAUDE_SKILL_DIR}/scripts`). They need only Python 3.9+ and never modify
files.

## 1. Parse the request

**Mode** is the first word:

| Mode | Aliases | Does | Never does |
|---|---|---|---|
| `rewrite` | fix, improve, clean, shorten, refactor | Rewrites docstrings that exist | Adds docstrings to undocumented objects |
| `add` | missing, write, generate, document | Writes docstrings where there are none | Touches existing docstrings |

No mode word: infer it ("document X" -> `add`; "clean up the docstrings" ->
`rewrite`). "Document this properly" / "fix all docs" -> run `add`, then
`rewrite`.

**Target** is the rest:

| Form | Example | How to resolve |
|---|---|---|
| File / dir / glob | `app/api/users.py`, `src/`, `services/*.py` | Recurse into dirs; skip `.venv`, `venv`, `build`, `dist`, `site-packages`, `__pycache__`, `migrations`, generated code (`*_pb2.py`, `*_pb2_grpc.py`) |
| Object | `UserService`, `get_user`, `users.py::UserService.create` | `docstring_inventory.py <path> --name <name>`; for a class, include its methods. Several matches with different meaning -> ask which one |
| Instruction | "all endpoints in api/v1", "public functions in services" | Interpret it; use inventory flags (`route`, `cli`, `model`...) to select |
| Nothing | — | Python files changed vs the default branch plus untracked ones (`git diff --name-only <base>...`, `git status --porcelain`). No git or no changes -> ask for a target |

The user's explicit instructions (style, language, "include private",
"skip tests", length) override every default below.

## 2. Build the work list

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/docstring_inventory.py" PATH... --missing   # add
python3 "${CLAUDE_SKILL_DIR}/scripts/docstring_inventory.py" PATH... --existing  # rewrite
```

Useful options: `--name NAME` (object filter, also `file.py::Qual.name`),
`--all` (include private, dunder, overloads, nested functions),
`--json`. Each line is `path:line  kind  qualname  [flags]`; flags such as
`route`, `cli`, `fixture`, `model`, `property`, `override`, `test` tell you
which framework rules apply.

For a large scope (more than ~30 objects), say how many objects and files
you will process, then work file by file. Do not stop to ask unless the
target is ambiguous.

## 3. Detect the project's conventions first

Check, in this order, and follow what you find:

1. Config: `pyproject.toml` / `ruff.toml` / `setup.cfg` / `tox.ini` /
   `.pydocstyle` -> `[tool.ruff.lint.pydocstyle] convention`, selected or
   ignored `D` rules (`D212` vs `D213`, `D417`), `max-doc-length`,
   `line-length`; Sphinx `conf.py` (`napoleon`, `autodoc`), `mkdocstrings`
   options (`docstring_style`).
2. Dominant style in existing docstrings of the same package: Google
   (`Args:`), NumPy (`Parameters\n----------`), or Sphinx (`:param x:`).
3. Docstring language (keep Russian if the project writes in Russian, etc.).
4. Framework(s): imports and decorators. Then read the matching section of
   [references/frameworks.md](references/frameworks.md) before writing
   docstrings for route handlers, CLI commands, models or fixtures.

Nothing found -> Google style, English, 72-character docstring lines.
Never switch an established convention. Templates for each style:
[references/styles.md](references/styles.md).

## 4. Writing rules (both modes)

### Read before you write

Read the whole body of the object, and the helpers it calls when the
behavior depends on them. Describe only what the code really does. Never
invent exceptions, return values, side effects or guarantees. If behavior is
unclear, write less rather than guess, and mention it in the report.

### Format (PEP 257, as referenced by PEP 8)

- Triple double quotes `"""`. Use `r"""` if the text has backslashes,
  **except** when a control escape is intended (FastAPI/Click `\f`, Click
  `\b`): those docstrings must stay non-raw.
- One-liner: opening and closing quotes on the same line, no blank lines
  around it: `"""Return the active user with this email, or None."""`
- Multi-line: summary line, one blank line, body; closing `"""` on its own
  line. Summary on the first or second line per the project's D212/D213.
- Docstring text at most 72 characters per line (PEP 8), or the project's
  `max-doc-length`; never beyond the code `line-length`.
- Same indentation as the code; no trailing whitespace; no blank line
  between `def` and the docstring.

### Summary line

- One line, ends with a period, says what the object is for.
- Functions/methods: imperative mood — "Return…", "Create…", "Send…"
  (not "Returns", not "This function returns").
- Classes and modules: a noun phrase — "Async Redis cache with per-key
  TTL."
- Properties: describe the value like an attribute — "Remaining retry
  budget in seconds."
- Must add information beyond the name: `get_user` -> "Return the user by
  primary key, including soft-deleted ones." not "Get user."

### What earns a line in the body (in priority order)

1. Non-obvious contract: units (seconds vs ms), ranges, what `None` /
   empty result means, ordering, mutation of arguments, idempotency,
   thread/async safety, caching.
2. Side effects: DB writes and commits, network calls, file I/O, sent
   messages/events, global state, retries.
3. `Raises:` exceptions the caller is expected to handle (raised in the
   body or deliberately propagated) — not every theoretically possible one.
4. `Returns:` / `Yields:` only when the annotation plus summary do not say
   it already (tuple element meaning, sentinel values).
5. `Args:` only for parameters whose meaning, format, units or constraints
   are not obvious from name + type hint. Skip the rest; drop the section
   if empty — unless the project enforces documenting all params (`D417`
   or an all-params convention), then make each line informative.
6. `Example:` only when usage is not obvious (formats, DSLs, regexes,
   builders). Use `>>>` doctests that actually pass.
7. `Note:` / `Warning:` for gotchas: O(n²), loads the whole file into
   memory, must be called inside a transaction, deprecated (with the
   replacement).

### Cut (water)

- "This function/method/class…", "Helper to…", "Utility for…", "is used
  to…", "allows you to…", "In order to…", "basically", "simply".
- Marketing words: robust, powerful, efficient, seamless, elegant.
- Restating the name or the signature; parameter lines like
  `user_id: The user ID.`
- Types already present in annotations (`user_id (int):` when the
  signature has `user_id: int`). Without annotations, give types in the
  docstring, since it is the only source.
- Step-by-step narration of the implementation ("First we loop…"). Say
  what and why, not how.
- Author, dates, changelogs (that is what VCS is for).

Target size: most functions need 1–5 lines. A long docstring is justified
only by real contract complexity, never by section completeness.

## 5. Mode `rewrite`

- Check every claim of the old docstring against the code. Keep facts
  that are still true, fix stale ones (renamed params, changed return
  type, removed exceptions), drop filler. Report every mismatch found: a
  doc/code mismatch can be a bug in the code.
- Preserve exactly: doctests (fix only if wrong, keep them runnable),
  Sphinx roles and directives (`:class:`, `.. versionadded::`,
  `.. deprecated::`), framework blocks (YAML after `---`, `openapi:`
  blocks, `\f`, `\b`), license headers in module docstrings, links and
  ticket references that explain *why*, TODO/FIXME notes.
- Bring the docstring to the project's convention; do not switch the
  convention itself.
- Leave a docstring that is already good untouched. No churn for its own
  sake.

## 6. Mode `add`

Add docstrings to (default scope, see inventory without `--all`):

- modules with code (one line for a package `__init__.py` if it exports a
  public API; skip empty ones);
- public classes, functions, methods, properties;
- route handlers, CLI commands, pytest fixtures, models, bot handlers — with
  the framework rules from `references/frameworks.md`.

Skip unless the user asks:

- private `_names` and dunders (except `__init__` per convention below);
- `@overload` stubs, property setters/deleters, nested functions, lambdas;
- methods overriding a documented parent without changing its contract
  (`@override`, same signature) — documentation tools inherit the parent's;
- `test_*` functions and `Test*` classes when the name already states the
  scenario;
- generated code and migrations.

Constructor arguments: document them once — in the class docstring (Google
default) or in `__init__`, whichever the project does. Never both.

Do not change code to fit a docstring: no new type hints, no `Field(
description=...)`, no reordering. Suggest such changes in the report.

## 7. Verify

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_docstring_only.py" FILE...   # vs git HEAD
```

It compares each file's AST with docstrings stripped against git `HEAD`
(`--ref` for another revision, `--before OLD` for a file without git). Any
`CHANGED` means code outside docstrings changed: find and revert it.

Then, when available in the project:

- `python3 -m py_compile FILE...`
- `ruff check --select D FILE...` (or `pydocstyle`) with the project's
  config; fix only violations in docstrings you touched.
- doctests you touched: `python3 -m doctest -v FILE` or
  `pytest --doctest-modules FILE`.

Do not run a formatter over whole files: it creates unrelated diff noise.

## 8. Report

Keep it short:

- files touched; number of docstrings rewritten / added / left as is;
- skipped objects with the reason (private, override, generated…);
- doc/code mismatches found (possible bugs);
- suggestions that need code changes (missing type hints, `Field(
  description=...)`, `help=` for CLI options), not applied.

Before/after examples: [references/examples.md](references/examples.md).
