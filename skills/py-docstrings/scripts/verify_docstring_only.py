#!/usr/bin/env python3
"""Check that edited Python files differ from a baseline only in docstrings.

Compares ASTs with module/class/function docstrings stripped, so formatting
and comments are ignored but any code change is caught. Stdlib only.

Usage:
    verify_docstring_only.py FILE [FILE ...] [--ref REF]   # vs git (HEAD)
    verify_docstring_only.py FILE --before OLD_FILE        # vs a copy

Exit code 1 if any file has non-docstring changes or fails to parse.
"""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path

DOC_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _is_docstring(stmt: ast.stmt) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _is_placeholder(stmt: ast.stmt) -> bool:
    """`pass` or `...` — interchangeable with a docstring as a body."""
    return isinstance(stmt, ast.Pass) or (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and stmt.value.value is Ellipsis
    )


def strip_docstrings(tree: ast.AST) -> ast.AST:
    """Remove docstrings in place; normalize placeholder-only bodies."""
    for node in ast.walk(tree):
        if not isinstance(node, DOC_OWNERS):
            continue
        body = node.body
        if body and _is_docstring(body[0]):
            body = body[1:]
        if all(_is_placeholder(s) for s in body):
            body = [] if isinstance(node, ast.Module) else [ast.Pass()]
        node.body = body
    return tree


def _defs(tree: ast.AST, prefix: str = "") -> dict[str, str]:
    """Map qualname -> AST dump for every def/class (for diff hints)."""
    out: dict[str, str] = {}
    for node in getattr(tree, "body", []):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            q = f"{prefix}{node.name}"
            out[q] = ast.dump(node)
            out.update(_defs(node, q + "."))
    return out


def compare(old_src: str, new_src: str, label: str) -> tuple[bool, str]:
    """Return (same, message) for two versions of one file."""
    try:
        old = strip_docstrings(ast.parse(old_src))
    except SyntaxError as exc:
        return True, f"SKIP     {label}: baseline does not parse ({exc})"
    try:
        new = strip_docstrings(ast.parse(new_src))
    except SyntaxError as exc:
        return False, f"ERROR    {label}: does not parse: {exc}"
    if ast.dump(old) == ast.dump(new):
        return True, f"OK       {label}"
    old_defs, new_defs = _defs(old), _defs(new)
    changed = sorted(
        q for q in old_defs.keys() | new_defs.keys()
        if old_defs.get(q) != new_defs.get(q)
    )
    # Report the innermost changed objects only.
    leaves = [q for q in changed if not any(c.startswith(q + ".") for c in changed)]
    where = ", ".join(leaves) if leaves else "module-level code"
    return False, f"CHANGED  {label}: code differs in {where}"


def git_baseline(path: Path, ref: str) -> str | None:
    """Return the file content at REF, or None if git has no such file."""
    try:
        res = subprocess.run(
            ["git", "show", f"{ref}:./{path.name}"],
            cwd=path.parent, capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        return None
    return res.stdout if res.returncode == 0 else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--ref", default="HEAD", help="git revision (HEAD)")
    parser.add_argument("--before", type=Path,
                        help="baseline copy of a single FILE instead of git")
    args = parser.parse_args(argv)

    if args.before and len(args.files) != 1:
        parser.error("--before works with exactly one FILE")

    ok = True
    for f in args.files:
        f = f.resolve()
        new_src = f.read_text(encoding="utf-8")
        if args.before:
            old_src = args.before.read_text(encoding="utf-8")
        else:
            old_src = git_baseline(f, args.ref)
            if old_src is None:
                print(f"SKIP     {f}: no baseline in git ({args.ref})")
                continue
        same, msg = compare(old_src, new_src, str(f))
        ok &= same
        print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
