# py-docstrings — Python docstring skill for AI agents

An [Agent Skill](https://docs.claude.com/en/docs/claude-code/skills) that
makes coding agents write Python docstrings people actually read:
PEP 8 / PEP 257 formatting, no filler, only practical facts — contracts,
side effects, errors, units — and framework-aware rules for route handlers,
CLI commands, models and fixtures.

## Two commands

| Command | What it does |
|---|---|
| `rewrite <target>` | Rewrites docstrings that already exist: removes filler, fixes stale facts, aligns with the project's style. Never adds new ones. |
| `add <target>` | Writes docstrings only for modules, classes and functions that have none. Never touches existing ones. |

`<target>` can be a file, a directory, an object name or plain words:

```text
/py-docstrings rewrite app/services/billing.py
/py-docstrings add UserService
/py-docstrings add app/api/v1.py::create_order
/py-docstrings rewrite all FastAPI endpoints in app/api, keep Russian
/py-docstrings add                      # files changed in the current branch
```

When installed as a plugin the command is namespaced:
`/py-docstrings:py-docstrings rewrite ...`. You can also just ask in plain
language ("add docstrings to the billing module") and the agent picks the
skill up automatically.

## What it takes into account

- Project conventions: ruff/pydocstyle config, Google / NumPy / Sphinx
  style, line length, docstring language.
- Framework behavior: FastAPI (OpenAPI description, Markdown, `\f`),
  Django / DRF / drf-spectacular, Django Ninja, Litestar, Starlette,
  Flask (flasgger, flask-smorest, Flask-RESTX), aiohttp, Sanic, Click /
  Typer (`--help` text, `\b`, `\f`), Pydantic (schema descriptions),
  ORM models, pytest fixtures, Celery-like tasks, aiogram handlers.
- Safety: a verification script proves that only docstrings changed.

## Installation

### Claude Code — as a plugin (recommended)

```text
/plugin marketplace add eXistenZKing/py-docstrings-skill
/plugin install py-docstrings@py-docstrings
```

### Claude Code — as a plain skill

```bash
git clone https://github.com/eXistenZKing/py-docstrings-skill.git
# for all projects:
cp -r py-docstrings-skill/skills/py-docstrings ~/.claude/skills/
# or for one project (commit it to share with the team):
cp -r py-docstrings-skill/skills/py-docstrings .claude/skills/
```

### Other agents

The skill is a standard `SKILL.md` folder. Copy `skills/py-docstrings` into
the skills directory your agent reads (for example `~/.codex/skills/` or
`.agents/skills/`), or install it with the cross-agent installer:

```bash
npx skills add eXistenZKing/py-docstrings-skill
```

Agents without skill support can be pointed at `SKILL.md` directly
("follow skills/py-docstrings/SKILL.md, mode add, target src/").

## Layout

```text
skills/py-docstrings/
├── SKILL.md                      # workflow and writing rules
├── references/
│   ├── frameworks.md             # per-framework rules
│   ├── styles.md                 # Google / NumPy / Sphinx templates
│   └── examples.md               # before / after
└── scripts/
    ├── docstring_inventory.py    # list objects with/without docstrings
    └── verify_docstring_only.py  # prove only docstrings changed
```

The scripts need Python 3.9+ and no dependencies:

```bash
python3 skills/py-docstrings/scripts/docstring_inventory.py src --missing
python3 skills/py-docstrings/scripts/verify_docstring_only.py src/app.py
```

## License

MIT
