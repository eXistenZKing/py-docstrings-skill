#!/usr/bin/env python3
r"""Check docstrings against the code they describe.

Catches claims the code contradicts and common slips, so a docstring pass
can be checked mechanically. Understands Google, NumPy and Sphinx fields.
Stdlib only; read-only.

Usage:
    check_docstrings.py PATH [PATH ...] [--name NAME]
                        [--max-doc-length N] [--json]

PATH may be a file, a directory (recursive) or ``file.py::Qual.name``.
Output: ``path:line  LEVEL  code  qualname: message``.

Errors (exit code 1) are claims the code contradicts: a documented
parameter or ``Yields`` that does not exist, a raw docstring that turns a
``\f``/``\b`` marker into literal text. Warnings need a look: an exception
documented but not raised in this file, ``Returns`` on a function that
returns nothing, a parameter list that omits parameters, types repeated
from annotations, filler, long lines, mixed styles.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from collections.abc import Iterator

from docstring_inventory import (
    dotted, is_generator, is_stub, iter_files, name_matches, own_nodes,
    parse_targets, read_source,
)

FUNC_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
SECTION_KINDS = {
    "args": "params", "arguments": "params", "parameters": "params",
    "params": "params", "keyword args": "params",
    "keyword arguments": "params", "other parameters": "params",
    "returns": "returns", "return": "returns",
    "yields": "yields", "yield": "yields",
    "raises": "raises", "exceptions": "raises",
    "attributes": "attributes",
}
GOOGLE_HEADER = re.compile(r"^([A-Z][A-Za-z ]*):\s*$")
NUMPY_UNDERLINE = re.compile(r"^-{3,}\s*$")
GOOGLE_ENTRY = re.compile(r"^(\*{0,2}[A-Za-z_]\w*)\s*(\(([^)]*)\))?\s*:")
NUMPY_ENTRY = re.compile(
    r"^(\*{0,2}[A-Za-z_]\w*(?:\s*,\s*\*{0,2}[A-Za-z_]\w*)*)\s*(?::\s*(.*))?$"
)
EXC_ENTRY = re.compile(r"^([A-Za-z_][\w.]*)\s*(?::|$)")
SPHINX_PARAM = re.compile(
    r"^:(?:param|parameter|arg|argument|key|keyword)\s+(?:(.+?)\s+)?"
    r"(\*{0,2}\w+)\s*:"
)
SPHINX_TYPE = re.compile(r"^:type\s+(\*{0,2}\w+)\s*:")
SPHINX_RAISES = re.compile(r"^:(?:raises?|except|exception)\s+([\w.]+)\s*:")
SPHINX_VAR = re.compile(r"^:(?:ivar|cvar|var)\s+(\w+)\s*:")
SPHINX_RETURNS = re.compile(r"^:(?:returns?|rtype)\s*:")
SPHINX_YIELDS = re.compile(r"^:(?:yields?|ytype)\s*:")
FILLER = re.compile(
    r"^(this|the)\s+(function|method|class|module|helper|property|decorator)\b"
    r"|^(a\s+)?(helper|utility)\s+(function|method|class|to|for)\b"
    r"|^(function|method)\s+(that|which|to|for)\b",
    re.IGNORECASE,
)


@dataclass
class Finding:
    """One problem found in a docstring."""

    path: str
    line: int
    level: str
    code: str
    qualname: str
    message: str


@dataclass
class Parsed:
    """Structured fields found in one docstring."""

    styles: set[str] = field(default_factory=set)
    params: list[tuple[str, str | None]] = field(default_factory=list)
    typed_params: set[str] = field(default_factory=set)
    attributes: list[str] = field(default_factory=list)
    raises: list[str] = field(default_factory=list)
    returns: bool = False
    yields: bool = False


def _norm(name: str) -> str:
    return name.replace("\\", "").strip("`*")


def parse_docstring(doc: str) -> Parsed:
    """Extract parameters, raises, returns and yields from a cleaned docstring."""
    p = Parsed()
    lines = doc.splitlines()
    section: str | None = None
    style = ""
    entry_indent: int | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        nxt = lines[i + 1] if i + 1 < len(lines) else ""

        if indent == 0 and stripped and NUMPY_UNDERLINE.match(nxt.strip()) \
                and len(nxt) - len(nxt.lstrip()) == 0:
            section = SECTION_KINDS.get(stripped.lower())
            style, entry_indent = "numpy", 0
            p.styles.add("numpy")
            _mark(p, section)
            i += 2
            continue
        m = GOOGLE_HEADER.match(line)
        if m and indent == 0:
            section = SECTION_KINDS.get(m.group(1).lower())
            style, entry_indent = "google", None
            if section:
                p.styles.add("google")
                _mark(p, section)
            i += 1
            continue
        if stripped.startswith(":"):
            _sphinx_line(p, stripped)
            i += 1
            continue
        if not stripped:
            i += 1
            continue
        if style == "google" and indent == 0:
            section = None
        if section and style == "google":
            if entry_indent is None:
                entry_indent = indent
            if indent == entry_indent:
                _entry(p, section, stripped, GOOGLE_ENTRY)
        elif section and style == "numpy" and indent == 0:
            _entry(p, section, stripped, NUMPY_ENTRY)
        i += 1
    return p


def _mark(p: Parsed, section: str | None) -> None:
    if section == "returns":
        p.returns = True
    elif section == "yields":
        p.yields = True


def _entry(p: Parsed, section: str, text: str, pattern: re.Pattern) -> None:
    if section == "raises":
        m = EXC_ENTRY.match(text)
        if m:
            p.raises.append(m.group(1))
        return
    if section not in ("params", "attributes"):
        return
    m = pattern.match(text)
    if not m:
        return
    names = [_norm(n) for n in m.group(1).split(",")]
    has_type = bool(m.group(2)) if pattern is GOOGLE_ENTRY else False
    for name in names:
        if section == "params":
            p.params.append((name, "google" if has_type else None))
        else:
            p.attributes.append(name)


def _sphinx_line(p: Parsed, text: str) -> None:
    m = SPHINX_PARAM.match(text)
    if m:
        p.styles.add("sphinx")
        p.params.append((_norm(m.group(2)), "sphinx" if m.group(1) else None))
        return
    for pattern, target in ((SPHINX_TYPE, "typed"), (SPHINX_RAISES, "raises"),
                            (SPHINX_VAR, "attributes")):
        m = pattern.match(text)
        if m:
            p.styles.add("sphinx")
            if target == "typed":
                p.typed_params.add(_norm(m.group(1)))
            else:
                getattr(p, target).append(_norm(m.group(1)))
            return
    if SPHINX_RETURNS.match(text):
        p.styles.add("sphinx")
        p.returns = True
    elif SPHINX_YIELDS.match(text):
        p.styles.add("sphinx")
        p.yields = True


def signature(func: ast.AST) -> tuple[list[str], set[str], bool]:
    """Return parameter names, annotated names, and whether **kwargs exists."""
    a = func.args
    params = a.posonlyargs + a.args + a.kwonlyargs
    names = [x.arg for x in params]
    annotated = {x.arg for x in params if x.annotation is not None}
    for extra in (a.vararg, a.kwarg):
        if extra is not None:
            names.append(extra.arg)
            if extra.annotation is not None:
                annotated.add(extra.arg)
    return names, annotated, a.kwarg is not None


def _bound_name(func: ast.AST, in_class: bool) -> str | None:
    """First parameter of a method (``self``/``cls``), if it is bound."""
    if not in_class:
        return None
    decorators = {dotted(d).rsplit(".", 1)[-1] for d in func.decorator_list}
    if "staticmethod" in decorators:
        return None
    a = func.args
    first = (a.posonlyargs + a.args)[:1]
    return first[0].arg if first else None


def _exc_names(node: ast.AST | None) -> set[str]:
    if node is None:
        return set()
    items = node.elts if isinstance(node, ast.Tuple) else [node]
    return {dotted(n).rsplit(".", 1)[-1] for n in items}


class Index:
    """Functions and methods of one module, for following helper calls."""

    def __init__(self, tree: ast.Module) -> None:
        self.functions: dict[str, ast.AST] = {}
        self.methods: dict[int, dict[str, ast.AST]] = {}
        self.owner: dict[int, ast.ClassDef] = {}
        for node in tree.body:
            if isinstance(node, FUNC_NODES):
                self.functions[node.name] = node
            elif isinstance(node, ast.ClassDef):
                self._add_class(node)

    def _add_class(self, cls: ast.ClassDef) -> None:
        table = {n.name: n for n in cls.body if isinstance(n, FUNC_NODES)}
        self.methods[id(cls)] = table
        for fn in table.values():
            self.owner[id(fn)] = cls
        for n in cls.body:
            if isinstance(n, ast.ClassDef):
                self._add_class(n)

    def raised(self, func: ast.AST, depth: int = 3,
               seen: set[int] | None = None) -> tuple[set[str], bool]:
        """Exception names raised by ``func`` or same-file helpers it calls.

        The flag is True when some ``raise`` cannot be resolved to a name.
        """
        seen = seen if seen is not None else set()
        seen.add(id(func))
        names: set[str] = set()
        opaque = False
        handler_vars: dict[str, set[str]] = {}
        for node in own_nodes(func):
            if isinstance(node, ast.ExceptHandler):
                types = _exc_names(node.type) or {"BaseException"}
                if node.name:
                    handler_vars[node.name] = types
                if any(isinstance(n, ast.Raise) and n.exc is None
                       for n in ast.walk(node)):
                    names |= types
        for node in own_nodes(func):
            if isinstance(node, ast.Raise) and node.exc is not None:
                exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                last = dotted(exc).rsplit(".", 1)[-1]
                if isinstance(exc, ast.Name) and exc.id in handler_vars:
                    names |= handler_vars[exc.id]
                elif isinstance(exc, (ast.Name, ast.Attribute)) and last[:1].isupper():
                    names.add(last)
                else:
                    opaque = True
            elif isinstance(node, ast.Call) and depth > 0:
                target = self._resolve(func, node.func)
                if target is not None and id(target) not in seen:
                    sub, sub_opaque = self.raised(target, depth - 1, seen)
                    names |= sub
                    opaque |= sub_opaque
        return names, opaque

    def _resolve(self, func: ast.AST, callee: ast.AST) -> ast.AST | None:
        if isinstance(callee, ast.Name):
            return self.functions.get(callee.id)
        if isinstance(callee, ast.Attribute) and isinstance(callee.value, ast.Name) \
                and callee.value.id in ("self", "cls"):
            cls = self.owner.get(id(func))
            if cls is not None:
                return self.methods[id(cls)].get(callee.attr)
        return None


def _returns_value(func: ast.AST) -> bool:
    return any(
        isinstance(n, ast.Return) and n.value is not None
        and not (isinstance(n.value, ast.Constant) and n.value.value is None)
        for n in own_nodes(func)
    )


def _class_fields(cls: ast.ClassDef) -> list[str] | None:
    """Constructor parameters of a class, or None if unknown (inherited)."""
    init = next((n for n in cls.body
                 if isinstance(n, FUNC_NODES) and n.name == "__init__"), None)
    if init is not None:
        names, _, _ = signature(init)
        return names[1:]
    markers = {dotted(d).rsplit(".", 1)[-1] for d in cls.decorator_list}
    markers |= {dotted(b).rsplit(".", 1)[-1] for b in cls.bases}
    if markers & {"dataclass", "define", "frozen", "attrs", "NamedTuple",
                  "TypedDict", "BaseModel", "BaseSettings", "SQLModel", "Schema"}:
        return [n.target.id for n in cls.body
                if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)]
    return None


def _class_attributes(cls: ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(cls):
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                for sub in ast.walk(t):
                    if isinstance(sub, ast.Name):
                        names.add(sub.id)
                    elif isinstance(sub, ast.Attribute) and \
                            isinstance(sub.value, ast.Name) and sub.value.id == "self":
                        names.add(sub.attr)
        elif isinstance(node, FUNC_NODES):
            names.add(node.name)
    return names


def _summary_restates_name(summary: str, name: str) -> bool:
    words = re.findall(r"[a-z0-9]+", summary.lower())
    parts = [w for w in name.strip("_").lower().split("_") if w]
    return bool(parts) and words == parts


class Checker:
    """Run all checks over one parsed file."""

    def __init__(self, path: str, tree: ast.Module, source: str,
                 max_len: int) -> None:
        self.path = path
        self.tree = tree
        self.lines = source.splitlines()
        self.source = source
        self.max_len = max_len
        self.index = Index(tree)
        self.findings: list[Finding] = []
        self.styles: dict[str, int] = {}

    def add(self, line: int, level: str, code: str, qual: str, msg: str) -> None:
        self.findings.append(Finding(self.path, line, level, code, qual, msg))

    def run(self, wanted: str | None) -> list[Finding]:
        for qual, node, parent in self._walk(self.tree, "", None):
            if wanted and (node is self.tree or not name_matches(qual, wanted)):
                continue
            self._check(qual, node, parent)
        if len(self.styles) > 1 and not wanted:
            mix = ", ".join(f"{k} ({v})" for k, v in sorted(self.styles.items()))
            self.add(1, "warning", "file-mixed-styles", "<module>",
                     f"file mixes docstring styles: {mix}")
        return self.findings

    def _walk(self, node: ast.AST, prefix: str, parent: ast.AST | None
              ) -> Iterator[tuple[str, ast.AST, ast.AST | None]]:
        if isinstance(node, ast.Module):
            yield "<module>", node, None
        for child in getattr(node, "body", []):
            if isinstance(child, (ast.ClassDef,) + FUNC_NODES):
                q = f"{prefix}{child.name}"
                yield q, child, node
                yield from self._walk(child, q + ".", child)

    def _check(self, qual: str, node: ast.AST, parent: ast.AST | None) -> None:
        body = getattr(node, "body", [])
        if not (body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            return
        expr = body[0].value
        doc = ast.get_docstring(node) or ""
        line = expr.lineno
        parsed = parse_docstring(doc)
        for style in parsed.styles:
            self.styles[style] = self.styles.get(style, 0) + 1

        self._check_text(qual, node, expr, doc, line, parsed)
        if isinstance(node, FUNC_NODES):
            self._check_function(qual, node, parent, line, parsed)
        elif isinstance(node, ast.ClassDef):
            self._check_class(qual, node, line, parsed)

    def _check_text(self, qual, node, expr, doc, line, parsed) -> None:
        summary = doc.strip().splitlines()[0].strip() if doc.strip() else ""
        if not summary:
            self.add(line, "warning", "empty-docstring", qual, "docstring is empty")
            return
        if FILLER.search(summary):
            self.add(line, "warning", "filler-summary", qual,
                     f"summary starts with filler: {summary[:40]!r}")
        name = getattr(node, "name", "")
        if name and _summary_restates_name(summary, name):
            self.add(line, "warning", "summary-restates-name", qual,
                     f"summary only restates the name: {summary!r}")
        if len(parsed.styles) > 1:
            self.add(line, "warning", "mixed-style", qual,
                     "one docstring mixes " + " and ".join(sorted(parsed.styles)))
        segment = ast.get_source_segment(self.source, expr) or ""
        prefix = segment[: len(segment) - len(segment.lstrip("rRbBuUfF"))]
        if "r" in prefix.lower() and any(
                ln.strip() in ("\\f", "\\b") for ln in doc.splitlines()):
            self.add(line, "error", "raw-control-marker", qual,
                     "raw docstring: the \\f / \\b marker is literal text here; "
                     "drop the r prefix (silence D301 with a noqa comment)")
        for n in range(expr.lineno, (expr.end_lineno or expr.lineno) + 1):
            text = self.lines[n - 1] if n - 1 < len(self.lines) else ""
            if len(text) > self.max_len and " " in text.strip() \
                    and "://" not in text:
                self.add(n, "warning", "line-too-long", qual,
                         f"docstring line is {len(text)} > {self.max_len} chars")

    def _check_function(self, qual, node, parent, line, parsed) -> None:
        names, annotated, has_kwargs = signature(node)
        bound = _bound_name(node, isinstance(parent, ast.ClassDef))
        for name, typed in parsed.params:
            if name not in names:
                level = "warning" if has_kwargs else "error"
                hint = (" (fine only if it is a key accepted via **kwargs)"
                        if has_kwargs else "")
                self.add(line, level, "unknown-param", qual,
                         f"documents parameter `{name}` that is not in the "
                         f"signature{hint}")
            elif name == bound:
                self.add(line, "warning", "bound-param", qual,
                         f"`{name}` should not be documented")
            elif typed and name in annotated:
                self.add(line, "warning", "type-repeated", qual,
                         f"type of `{name}` repeats its annotation")
        documented = {name for name, _ in parsed.params}
        missing = [n for n in names if n != bound and n not in documented]
        if parsed.params and missing:
            self.add(line, "warning", "incomplete-params", qual,
                     "parameter list omits " + ", ".join(f"`{n}`" for n in missing)
                     + " (ruff D417 under the google convention; ignore if "
                     "the project lists only some parameters)")
        for name in parsed.typed_params & annotated:
            self.add(line, "warning", "type-repeated", qual,
                     f":type {name}: repeats its annotation")

        stub = is_stub(node)
        generator = is_generator(node)
        if parsed.yields and not generator and not stub:
            self.add(line, "error", "yields-without-yield", qual,
                     "documents Yields, but the function is not a generator")
        if parsed.returns and not generator and not stub \
                and not _returns_value(node):
            self.add(line, "warning", "returns-without-value", qual,
                     "documents Returns, but the function never returns a value")
        if parsed.raises:
            raised, opaque = self.index.raised(node)
            if not opaque:
                for exc in parsed.raises:
                    if exc.rsplit(".", 1)[-1] not in raised:
                        self.add(line, "warning", "raises-unverified", qual,
                                 f"documents {exc}, but no `raise {exc}` is found "
                                 "here or in same-file helpers; keep it only if "
                                 "you traced it to a call that raises it")
        if node.name == "__init__" and isinstance(parent, ast.ClassDef) \
                and parsed.params:
            parent_doc = ast.get_docstring(parent) or ""
            if parse_docstring(parent_doc).params:
                self.add(line, "warning", "init-documented-twice", qual,
                         "constructor parameters are documented in both the "
                         "class and __init__ docstrings")

    def _check_class(self, qual, node, line, parsed) -> None:
        if parsed.params:
            fields = _class_fields(node)
            if fields is not None:
                for name, _ in parsed.params:
                    if name not in fields:
                        self.add(line, "error", "unknown-param", qual,
                                 f"documents constructor parameter `{name}` "
                                 "that the class does not accept")
        if parsed.attributes:
            known = _class_attributes(node)
            for name in parsed.attributes:
                if name not in known:
                    self.add(line, "warning", "unknown-attribute", qual,
                             f"documents attribute `{name}` that is not set in "
                             "this class (inherited?)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--name", help="qualname or its dotted suffix")
    parser.add_argument("--max-doc-length", type=int, default=72,
                        help="max physical line length in docstrings (72)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    findings: list[Finding] = []
    unparsable = 0
    for path, wanted in parse_targets(args.paths, args.name):
        for f in iter_files([path]):
            try:
                tree, source = read_source(f)
            except (SyntaxError, UnicodeDecodeError, OSError) as exc:
                print(f"warning: cannot parse {f}: {exc}", file=sys.stderr)
                unparsable += 1
                continue
            findings += Checker(str(f), tree, source, args.max_doc_length).run(wanted)

    if args.json:
        json.dump([asdict(x) for x in findings], sys.stdout, indent=2)
        print()
    else:
        for x in findings:
            print(f"{x.path}:{x.line}  {x.level.upper():7}  {x.code}  "
                  f"{x.qualname}: {x.message}")
    errors = sum(x.level == "error" for x in findings)
    print(f"{errors} errors, {len(findings) - errors} warnings, "
          f"{unparsable} unparsable files", file=sys.stderr)
    return 1 if errors or unparsable else 0


if __name__ == "__main__":
    sys.exit(main())
