#!/usr/bin/env python3
"""List Python modules, classes and functions with or without docstrings.

Builds the work list for the py-docstrings skill. Stdlib only; read-only.

Usage:
    docstring_inventory.py PATH [PATH ...] [--missing | --existing]
                           [--name NAME] [--all] [--json]

PATH may be a file, a directory (recursive) or ``file.py::Qual.name``.
Output: ``path:line  kind  qualname  [flags]``, summary on stderr.

By default skips private names, dunders, ``@overload`` stubs, property
setters/deleters, functions nested in functions and empty ``__init__.py``
modules; ``--all`` keeps them.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

SKIP_DIRS = {
    ".git", ".hg", ".venv", "venv", "env", ".env", "build", "dist",
    "site-packages", "__pycache__", "node_modules", "migrations",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox", ".nox",
}
GENERATED_SUFFIXES = ("_pb2.py", "_pb2_grpc.py", "_pb2.pyi")

ROUTE_ATTRS = {
    "get", "post", "put", "patch", "delete", "head", "options", "trace",
    "route", "api_route", "websocket", "websocket_route", "api_view",
    "action", "view", "add_route",
}
CLI_ATTRS = {"command", "group", "callback"}
BOT_ATTRS = {
    "message", "callback_query", "inline_query", "edited_message",
    "channel_post", "my_chat_member", "chat_member", "pre_checkout_query",
}
MODEL_BASES = {
    "BaseModel", "BaseSettings", "SQLModel", "Schema", "ModelSchema",
    "Model", "DeclarativeBase", "Base", "TypedDict", "NamedTuple",
}
VIEW_BASE_SUFFIXES = ("View", "ViewSet", "APIView", "Resource", "Endpoint")


@dataclass
class Item:
    """One documentable object found in a file."""

    path: str
    line: int
    kind: str
    qualname: str
    has_docstring: bool
    flags: list[str] = field(default_factory=list)


def _dotted(node: ast.AST) -> str:
    """Return ``a.b.c`` for a decorator/base expression, ignoring calls."""
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Subscript):
        node = node.value
    try:
        return ast.unparse(node)
    except Exception:  # pragma: no cover - defensive
        return ""


def _decorator_flags(decorators: list[ast.expr]) -> set[str]:
    """Derive framework flags from decorator names."""
    flags: set[str] = set()
    for dec in decorators:
        name = _dotted(dec)
        last = name.rsplit(".", 1)[-1]
        if last in ("property", "cached_property"):
            flags.add("property")
        elif last in ("setter", "deleter"):
            flags.add("setter")
        elif last == "overload":
            flags.add("overload")
        elif last == "override":
            flags.add("override")
        elif last in ("staticmethod", "classmethod"):
            flags.add(last)
        elif last == "fixture":
            flags.add("fixture")
        elif last in ("task", "shared_task", "actor", "job"):
            flags.add("task")
        elif last in ROUTE_ATTRS and "." in name or last == "api_view":
            flags.add("route")
        elif last in CLI_ATTRS and "." in name:
            flags.add("cli")
        elif last in BOT_ATTRS and "." in name:
            flags.add("bot-handler")
        elif last in ("field_validator", "model_validator", "validator",
                      "root_validator"):
            flags.add("validator")
        elif last == "dataclass":
            flags.add("dataclass")
        elif last == "receiver":
            flags.add("signal")
    return flags


def _is_private(name: str) -> bool:
    return name.startswith("_") and not _is_dunder(name)


def _is_dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__") and len(name) > 4


def _module_is_empty(tree: ast.Module) -> bool:
    """True for modules with no code besides a docstring/imports/__all__."""
    for stmt in tree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom, ast.Pass)):
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            continue
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            if all(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
                continue
        return False
    return True


class _Collector(ast.NodeVisitor):
    def __init__(self, path: str, tree: ast.Module) -> None:
        self.path = path
        self.items: list[Item] = []
        self.stack: list[tuple[str, str]] = []  # (name, kind)
        mod_flags = ["empty-module"] if _module_is_empty(tree) else []
        if Path(path).name == "conftest.py":
            mod_flags.append("conftest")
        self.items.append(Item(
            path, 1, "module", Path(path).stem,
            ast.get_docstring(tree, clean=False) is not None, mod_flags,
        ))

    def _qual(self, name: str) -> str:
        return ".".join([n for n, _ in self.stack] + [name])

    def _ancestor_flags(self) -> set[str]:
        flags = set()
        if any(_is_private(n) for n, _ in self.stack):
            flags.add("private-parent")
        if any(k in ("function", "method") for _, k in self.stack):
            flags.add("nested")
        return flags

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        flags = _decorator_flags(node.decorator_list) | self._ancestor_flags()
        for base in node.bases:
            last = _dotted(base).rsplit(".", 1)[-1]
            if last in MODEL_BASES:
                flags.add("model")
            elif last.endswith(VIEW_BASE_SUFFIXES):
                flags.add("view")
            elif last in ("Enum", "IntEnum", "StrEnum", "Flag"):
                flags.add("enum")
            elif last in ("Protocol", "ABC"):
                flags.add(last.lower())
            elif last == "BaseCommand":
                flags.add("mgmt-command")
        if _is_private(node.name):
            flags.add("private")
        if node.name.startswith("Test"):
            flags.add("test")
        self.items.append(Item(
            self.path, node.lineno, "class", self._qual(node.name),
            ast.get_docstring(node, clean=False) is not None, sorted(flags),
        ))
        self.stack.append((node.name, "class"))
        self.generic_visit(node)
        self.stack.pop()

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        in_class = bool(self.stack) and self.stack[-1][1] == "class"
        kind = "method" if in_class else "function"
        flags = _decorator_flags(node.decorator_list) | self._ancestor_flags()
        if isinstance(node, ast.AsyncFunctionDef):
            flags.add("async")
        if _is_private(node.name):
            flags.add("private")
        if _is_dunder(node.name):
            flags.add("init" if node.name == "__init__" else "dunder")
        if node.name.startswith("test_") or "test" in flags:
            flags.add("test")
        if in_class and any(n.startswith("Test") for n, _ in self.stack):
            flags.add("test")
        if in_class and node.name in ("get", "post", "put", "patch",
                                      "delete", "list", "create",
                                      "retrieve", "update",
                                      "partial_update", "destroy"):
            parent_view = any(
                i.qualname == ".".join(n for n, _ in self.stack)
                and "view" in i.flags for i in self.items
            )
            if parent_view:
                flags.add("route")
        self.items.append(Item(
            self.path, node.lineno, kind, self._qual(node.name),
            ast.get_docstring(node, clean=False) is not None, sorted(flags),
        ))
        self.stack.append((node.name, kind))
        self.generic_visit(node)
        self.stack.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func


DEFAULT_SKIP = {
    "private", "private-parent", "dunder", "init", "overload", "setter",
    "nested", "empty-module",
}


def iter_files(paths: list[Path]):
    """Yield Python files under the given paths, skipping vendored dirs."""
    for p in paths:
        if p.is_file():
            yield p
        elif p.is_dir():
            for f in sorted(p.rglob("*.py")):
                if SKIP_DIRS.intersection(f.relative_to(p).parts[:-1]):
                    continue
                if f.name.endswith(GENERATED_SUFFIXES):
                    continue
                yield f
        else:
            print(f"warning: no such path: {p}", file=sys.stderr)


def name_matches(qualname: str, wanted: str) -> bool:
    """Match exact qualname, a dotted suffix, or members of a class."""
    return (
        qualname == wanted
        or qualname.endswith("." + wanted)
        or qualname.startswith(wanted + ".")
        or ("." + wanted + ".") in ("." + qualname)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--missing", action="store_true",
                       help="only objects without a docstring")
    group.add_argument("--existing", action="store_true",
                       help="only objects with a docstring")
    parser.add_argument("--name", help="qualname or its dotted suffix")
    parser.add_argument("--all", action="store_true",
                        help="do not apply the default skip rules")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    wanted = args.name
    paths: list[Path] = []
    for raw in args.paths:
        if "::" in raw:
            raw, wanted = raw.split("::", 1)
        paths.append(Path(raw))

    items: list[Item] = []
    errors = 0
    for f in iter_files(paths):
        try:
            source = f.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(f))
        except (SyntaxError, UnicodeDecodeError) as exc:
            print(f"warning: cannot parse {f}: {exc}", file=sys.stderr)
            errors += 1
            continue
        collector = _Collector(str(f), tree)
        collector.visit(tree)
        items.extend(collector.items)

    if wanted:
        items = [i for i in items if i.kind != "module"
                 and name_matches(i.qualname, wanted)]
    elif not args.all:
        items = [i for i in items if not DEFAULT_SKIP.intersection(i.flags)]
    if args.missing:
        items = [i for i in items if not i.has_docstring]
    elif args.existing:
        items = [i for i in items if i.has_docstring]

    if args.json:
        json.dump([asdict(i) for i in items], sys.stdout, indent=2)
        print()
    else:
        for i in items:
            flags = f"  [{', '.join(i.flags)}]" if i.flags else ""
            mark = "" if args.missing or args.existing else (
                "  (has docstring)" if i.has_docstring else "  (missing)")
            print(f"{i.path}:{i.line}  {i.kind}  {i.qualname}{flags}{mark}")

    files = len({i.path for i in items})
    missing = sum(not i.has_docstring for i in items)
    print(f"{len(items)} objects in {files} files, {missing} without "
          f"docstrings, {errors} unparsable files", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
