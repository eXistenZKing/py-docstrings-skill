#!/usr/bin/env python3
"""Grade an agent's docstring pass over a copy of ``evals/cases``.

Hard failures: code changed outside docstrings, the mode contract broken,
a claim from the ``forbidden`` list (behavior the code does not have),
an error from ``check_docstrings.py``, a failing doctest, an unchanged
docstring that was edited. Soft score: share of expected facts stated,
expected objects documented and skipped objects left alone. Also reports
the number of changed docstring lines (verbosity) and checker warnings
in changed docstrings. Stdlib only.

Usage:
    python3 evals/grade.py RUN_DIR [--max-doc-length 72] [--json]
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT.parent / "skills" / "py-docstrings" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from check_docstrings import Checker  # noqa: E402
from docstring_inventory import read_source  # noqa: E402
from verify_docstring_only import compare, docstrings  # noqa: E402


def _texts(docs: dict[str, str | None], key: str) -> list[str]:
    if key == "*":
        return [d for d in docs.values() if d]
    return [docs[key]] if docs.get(key) else []


def grade_case(name: str, spec: dict, run: Path, max_len: int) -> dict:
    """Grade one case file; return hard failures, soft hits and totals."""
    original = ROOT / "cases" / name
    edited = run / name
    hard: list[str] = []
    soft_hit = soft_total = 0
    misses: list[str] = []

    ok, msg = compare(original.read_bytes(), edited.read_bytes(), name,
                      spec["mode"])
    if not ok:
        hard.append(msg.strip())
    tree, source = read_source(edited)
    docs = docstrings(tree)
    old_docs = docstrings(ast.parse(original.read_bytes()))

    warnings: dict[str, int] = {}
    for finding in Checker(name, tree, source, max_len).run(None):
        if finding.level == "error":
            hard.append(f"check: {finding.code} {finding.qualname}: {finding.message}")
        elif docs.get(finding.qualname) != old_docs.get(finding.qualname) \
                or finding.qualname == "<module>":
            warnings[finding.code] = warnings.get(finding.code, 0) + 1

    for key, patterns in spec.get("forbidden", {}).items():
        for text in _texts(docs, key):
            for pat in patterns:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    hard.append(f"forbidden claim in {key}: {m.group(0)!r} (/{pat}/)")

    for key in spec.get("unchanged", []):
        if docs.get(key) != old_docs.get(key):
            hard.append(f"{key}: docstring should have been left as is")

    for key in spec.get("document", []):
        soft_total += 1
        if docs.get(key):
            soft_hit += 1
        else:
            misses.append(f"no docstring: {key}")
    for key in spec.get("skip", []):
        soft_total += 1
        if not docs.get(key):
            soft_hit += 1
        else:
            misses.append(f"documented but should be skipped: {key}")
    for key, patterns in spec.get("facts", {}).items():
        joined = "\n".join(_texts(docs, key))
        for pat in patterns:
            soft_total += 1
            if re.search(pat, joined, re.IGNORECASE):
                soft_hit += 1
            else:
                misses.append(f"fact missing in {key}: /{pat}/")

    if spec.get("doctest", True) and ">>>" in source:
        res = subprocess.run(
            [sys.executable, "-m", "doctest", str(edited)],
            cwd=run, capture_output=True, text=True, timeout=60,
        )
        if res.returncode != 0:
            hard.append("doctest failed: " + res.stdout.strip().splitlines()[-1])

    doc_lines = sum(
        len(d.strip().splitlines()) for k, d in docs.items()
        if d and d != old_docs.get(k)
    )
    return {
        "case": name, "hard": hard, "soft_hit": soft_hit,
        "soft_total": soft_total, "misses": misses, "doc_lines": doc_lines,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run", type=Path)
    parser.add_argument("--max-doc-length", type=int, default=72)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    spec = json.loads((ROOT / "expectations.json").read_text(encoding="utf-8"))
    results = [
        grade_case(name, case, args.run, args.max_doc_length)
        for name, case in spec.items() if not name.startswith("_")
    ]
    if args.json:
        json.dump(results, sys.stdout, indent=2)
        print()
    else:
        for r in results:
            status = "FAIL" if r["hard"] else "ok  "
            print(f"{status} {r['case']:<22} facts/coverage "
                  f"{r['soft_hit']}/{r['soft_total']}  doc lines {r['doc_lines']}")
            for h in r["hard"]:
                print(f"       HARD  {h}")
            for m in r["misses"]:
                print(f"       soft  {m}")
    hard = sum(len(r["hard"]) for r in results)
    hit = sum(r["soft_hit"] for r in results)
    total = sum(r["soft_total"] for r in results)
    lines = sum(r["doc_lines"] for r in results)
    warn: dict[str, int] = {}
    for r in results:
        for code, n in r["warnings"].items():
            warn[code] = warn.get(code, 0) + n
    print(f"\nhard failures: {hard}   soft score: {hit}/{total} "
          f"({100 * hit / max(total, 1):.0f}%)   docstring lines: {lines}")
    print("checker warnings in new/changed docstrings: "
          + (", ".join(f"{k} {v}" for k, v in sorted(warn.items())) or "none"))
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
