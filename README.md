# py-docstrings

An [Agent Skill](https://agentskills.io) that makes AI coding agents write
Python docstrings that are **accurate, short and consistent with your
project** — and checks the result mechanically.

## The problem

Ask an agent to "add docstrings" and you typically get:

- **plausible but invented facts**: retries, exceptions or guarantees the
  code does not have, inferred from a function's name;
- **filler**: "This function is used to…", `user_id: The user ID.`,
  types repeated from annotations;
- **style drift**: Google sections dropped into a NumPy or prose project,
  70–80 character lines in a 72-column codebase, private helpers documented
  as if they were public API;
- **broken tooling**: a `\f` turned literal by `r"""`, which leaks
  maintainer notes into Swagger UI or `--help`.

This skill gives the agent a workflow and rules that prevent those
failures, plus three stdlib-only scripts that verify the outcome.

## What it does

| Mode | Does | Never does |
|---|---|---|
| `add` | Writes docstrings for modules, classes, functions, methods and properties that have none | Touches existing docstrings |
| `rewrite` | Fixes existing docstrings: stale parameters, exceptions that are never raised, filler, style | Adds docstrings to undocumented objects |

The target can be a file, a directory, an object or plain words:

```text
/py-docstrings add app/services/billing.py
/py-docstrings rewrite UserService
/py-docstrings add app/api/v1.py::create_order
/py-docstrings rewrite all FastAPI endpoints in app/api, keep Russian
/py-docstrings add                  # files changed in the current branch
```

You can also ask in plain language ("document the billing module") and the
agent loads the skill on its own.

Key rules:

- **Evidence only.** Every claim must be traceable to code the agent read.
  Behavior it cannot establish is left out and listed as "Unverified" in
  its report, rather than guessed.
- **Docstrings only.** Code is never changed; suggested code changes
  (missing type hints, `help=` for CLI options) go into the report.
- **Your conventions.** The style, mood, constructor placement, line width
  and language come from your ruff/pydocstyle/numpydoc/Sphinx config and
  existing docstrings.
- **Mismatches are reported.** A docstring that contradicts the code may
  point at a bug; the agent lists each one.

## Supported styles

| Style | Detected from | Notes |
|---|---|---|
| Google | `convention = "google"`, `Args:` sections | Default when nothing is configured. Constructor args in `__init__`, as in the Google guide |
| NumPy | `convention = "numpy"`, `Parameters` + `----------` | Constructor args in the class docstring, per numpydoc |
| Sphinx / reST | `:param x:` fields | `:type:` only without annotations |
| Prose | Docstrings without sections (CPython, Django style) | Parameters explained in sentences |

PEP 257 formatting and the PEP 8 72-character docstring width apply to
all of them unless your config sets another width.

Framework-aware rules for docstrings that end up in front of users:
FastAPI and Django Ninja (OpenAPI descriptions, Markdown, `\f`), Django,
DRF and drf-spectacular, Litestar, Starlette, Flask (flasgger,
flask-smorest, Flask-RESTX), aiohttp, Sanic, Click and Typer (`--help`,
`\b`, `\f`), Pydantic (JSON Schema descriptions), ORM models, pytest
fixtures, task queues and Telegram bot handlers.

## Before / after

`rewrite` on a stale docstring:

```python
# Before
def find_user(users: list[User], email: str) -> User | None:
    """
    This function is used to find a user.

    Args:
        users (list[User]): The list of users.
        email (str): The email.
        case_sensitive (bool): Whether to match case.

    Returns:
        User: The user.

    Raises:
        ValueError: If the user is not found.
    """
    needle = email.strip().lower()
    for user in users:
        if user.email.lower() == needle:
            return user
    return None

# After
def find_user(users: list[User], email: str) -> User | None:
    """Return the first user with this email, or None if there is none.

    Matching ignores case and whitespace around ``email``.
    """
```

The agent also reports: "`find_user` documented a non-existent
`case_sensitive` parameter and a `ValueError` that is never raised; it
returns None instead." The checker flags both mechanically:

```text
c12_existing.py:17  ERROR    unknown-param  find_user: documents parameter `case_sensitive` that is not in the signature
c12_existing.py:17  WARNING  raises-unverified  find_user: documents ValueError, but no `raise ValueError` is found here or in same-file helpers; ...
```

`add` where the obvious guess would be wrong (`connect` only builds a
settings dict):

```python
def connect(host: str = "localhost", port: int = 5432,
            timeout: float | None = None, retries: int = 0) -> dict[str, object]:
    """Build connection settings; no connection is opened.

    Returns a dict with ``host``, ``port``, ``timeout`` (``None``
    becomes ``30.0``) and ``attempts`` (``retries + 1``).
    """
```

Only `timeout` and `retries` need a note, so they are explained in one
sentence instead of an `Args:` section padded with "port: The port.".
The unit of `timeout` is not stated because the code does not show it.

More examples, including what *not* to write:
[skills/py-docstrings/references/examples.md](skills/py-docstrings/references/examples.md).

## Installation

### Claude Code — plugin

```text
/plugin marketplace add eXistenZKing/py-docstrings-skill
/plugin install py-docstrings@py-docstrings
```

Plugin skills are namespaced: `/py-docstrings:py-docstrings add src/`.

### Claude Code — plain skill

```bash
git clone https://github.com/eXistenZKing/py-docstrings-skill.git
cp -r py-docstrings-skill/skills/py-docstrings ~/.claude/skills/      # all projects
cp -r py-docstrings-skill/skills/py-docstrings .claude/skills/        # one project
```

### Claude apps and the Claude API

Build the archive and upload `dist/py-docstrings.zip` as a custom skill:

```bash
python3 tools/package_skill.py
```

The ZIP contains a single `py-docstrings/` folder with `SKILL.md` inside,
which is the layout Claude's skill upload expects. The bundled scripts need
a code execution environment with Python 3.9+; without one, the agent still
follows the rules but cannot run the checks.

### Other agents

The skill follows the open [Agent Skills specification](https://agentskills.io/specification)
(only standard frontmatter fields). Copy `skills/py-docstrings` to the
skills directory your agent reads; see its documentation for the location.
Only Claude Code was used for testing (see [Testing](#testing)). In agents
that do not expand `$ARGUMENTS` or `${CLAUDE_SKILL_DIR}`, the skill tells
the agent how to proceed without them.

## Repository layout

```text
skills/py-docstrings/             # the skill — this folder is what gets installed
├── SKILL.md                      # workflow and writing rules
├── references/
│   ├── styles.md                 # Google / NumPy / Sphinx / prose templates
│   ├── frameworks.md             # per-framework rules
│   └── examples.md               # before / after, good / bad
└── scripts/
    ├── docstring_inventory.py    # work list: objects with/without docstrings
    ├── verify_docstring_only.py  # code unchanged + add/rewrite contract
    └── check_docstrings.py       # docstring claims vs code
evals/                            # behavioral test cases and grader
tests/                            # unit tests for scripts, docs and packaging
tools/
├── validate_skill.py             # spec, links, manifests
└── package_skill.py              # dist/py-docstrings.zip
.claude-plugin/                   # Claude Code plugin + marketplace manifests
```

## Scripts

All three use only the Python 3.9+ standard library. They read files and
never write them, and they make no network calls. The only subprocess is
`git show` in `verify_docstring_only.py`.

```bash
S=skills/py-docstrings/scripts
python3 $S/docstring_inventory.py src --missing          # what needs a docstring
python3 $S/verify_docstring_only.py src/app.py --mode add  # only docstrings changed?
python3 $S/check_docstrings.py src --max-doc-length 72     # claims match the code?
```

`check_docstrings.py` reports **errors**, where the code contradicts the
docstring:
- a documented parameter that does not exist;
- `Yields` on a function that is not a generator;
- a raw docstring that breaks a `\f`/`\b` marker.

It reports **warnings** for issues that need a look:
- exceptions not raised in the function or in same-file helpers;
- `Returns` on a function that returns nothing;
- parameter lists that omit parameters;
- repeated types, filler summaries, long lines, mixed styles.

## Testing

```bash
python3 -m unittest discover -s tests   # 37 tests: scripts, docs, packaging
python3 tools/validate_skill.py         # spec + links + manifests
```

`evals/` holds 15 Python files covering simple functions, defaults,
complex annotations, async code, generators, classes, properties,
decorators, exceptions, business logic, private members, stale docstrings,
missing annotations, FastAPI/Click and already-good docstrings. Each file
comes with the facts a docstring should state and the claims it must not
make. See [evals/README.md](evals/README.md) for how to run an agent on
them and grade the result.

## Limitations

- **Scripts are static.** They see one file at a time. `raises-unverified`
  cannot follow calls into other modules or libraries, so a correct
  "propagates from `open()`" stays a warning for the agent to confirm.
- **The grader checks text.** Its fact and forbidden-claim checks are
  regular expressions: they catch known failure modes but do not prove a
  docstring correct. Read the diff.
- **Framework rules can age.** They were checked against current
  FastAPI, Click 8.5 and Typer 0.29 documentation and behavior. Other
  frameworks are documented from their docs, not tested here.
- **Results depend on the model.** In our evals a strong model without the
  skill already avoided most hallucinations. The skill's measurable gains
  were conciseness, project-consistent formatting, scope (skipping private
  helpers) and the mechanical checks. Weaker models may differ in either
  direction.
- **Claude apps description limit.** Claude's help center has mentioned a
  200-character description limit for uploaded skills, while the
  specification and the API allow 1024. This skill's description is
  longer than 200 characters. If an upload is rejected, shorten the
  `description` in `SKILL.md`.

## License

MIT, see [LICENSE](LICENSE).
