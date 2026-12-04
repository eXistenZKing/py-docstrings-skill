"""Tests for the skill package: metadata, references, examples, ZIP layout."""

from __future__ import annotations

import ast
import doctest
import re
import shutil
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "py-docstrings"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(SKILL / "scripts"))

import package_skill  # noqa: E402
import validate_skill  # noqa: E402
from check_docstrings import Checker  # noqa: E402

FENCE = re.compile(r"^([ \t]*)```python\n(.*?)^[ \t]*```", re.S | re.M)
BAD_LABEL = re.compile(r"^(Before|Bad)\b")


def python_blocks(md: Path, with_labels: bool = False) -> list:
    """Python code blocks of a Markdown file, dedented.

    With ``with_labels``, pairs each block with the last non-empty line
    before it ("Before:", "Bad (...):", ...).
    """
    text = md.read_text(encoding="utf-8")
    out = []
    for m in FENCE.finditer(text):
        before = [ln for ln in text[:m.start()].splitlines() if ln.strip()]
        label = before[-1].strip() if before else ""
        code = textwrap.dedent(m.group(2))
        out.append((label, code) if with_labels else code)
    return out


class ValidateTest(unittest.TestCase):
    def test_skill_is_valid(self) -> None:
        errors, warnings = validate_skill.validate(SKILL)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(validate_skill.validate_plugin("py-docstrings"), [])

    def test_frontmatter_rules(self) -> None:
        meta, body = validate_skill.parse_frontmatter(
            (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(meta["name"], "py-docstrings")
        self.assertLessEqual(len(meta["description"]), 1024)
        self.assertTrue(set(meta) <= validate_skill.ALLOWED_KEYS)
        self.assertIn("$ARGUMENTS", body)

    def test_rejects_unknown_key_and_bad_name(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        try:
            bad = tmp / "Bad_Name"
            bad.mkdir()
            (bad / "SKILL.md").write_text(
                "---\nname: Bad_Name\ndescription: x\nargument-hint: y\n---\nBody\n",
                encoding="utf-8")
            errors, _ = validate_skill.validate(bad)
            text = "\n".join(errors)
            self.assertIn("argument-hint", text)
            self.assertIn("invalid name", text)
        finally:
            shutil.rmtree(tmp)

    def test_slug(self) -> None:
        self.assertEqual(validate_skill.github_slug(" Click / Typer"), "click--typer")
        self.assertEqual(
            validate_skill.github_slug("Telegram bots (aiogram, python-telegram-bot)"),
            "telegram-bots-aiogram-python-telegram-bot")


class ExamplesTest(unittest.TestCase):
    """Code in the docs must parse and must not contradict its own docstrings."""

    def test_reference_code_blocks(self) -> None:
        mds = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]
        checked = 0
        for md in mds:
            for label, code in python_blocks(md, with_labels=True):
                if BAD_LABEL.match(label):
                    continue  # deliberately wrong "before" examples
                with self.subTest(md=md.name, code=code[:60]):
                    try:
                        tree = ast.parse(code)
                    except SyntaxError:
                        # Docstring-only fragments shown at method indentation.
                        tree = ast.parse("def _():\n" + textwrap.indent(code, "    "))
                        code = "def _():\n" + textwrap.indent(code, "    ")
                    errors = [f for f in Checker(md.name, tree, code, 80).run(None)
                              if f.level == "error"]
                    self.assertEqual(errors, [])
                    checked += 1
        self.assertGreater(checked, 20)

    def test_bad_example_is_caught(self) -> None:
        blocks = python_blocks(SKILL / "references" / "examples.md", with_labels=True)
        label, code = next(b for b in blocks if b[0].startswith("Before"))
        found = Checker("examples.md", ast.parse(code), code, 80).run(None)
        self.assertIn("unknown-param", {f.code for f in found})
        self.assertIn("raises-unverified", {f.code for f in found})

    def test_doctests_in_references_pass(self) -> None:
        ran = 0
        for md in sorted((SKILL / "references").glob("*.md")):
            for code in python_blocks(md):
                if ">>>" not in code:
                    continue
                namespace: dict = {}
                exec(compile(code, md.name, "exec"), namespace)
                for obj in namespace.values():
                    if callable(obj) and getattr(obj, "__doc__", None) \
                            and ">>>" in obj.__doc__:
                        runner = doctest.DocTestRunner()
                        for test in doctest.DocTestFinder().find(obj, globs=namespace):
                            runner.run(test)
                        self.assertEqual(runner.failures, 0)
                        ran += 1
        self.assertGreater(ran, 0)


class PackageTest(unittest.TestCase):
    def test_zip_layout(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        try:
            (SKILL / "scripts" / "__pycache__").mkdir(exist_ok=True)
            target = package_skill.build(SKILL, tmp)
            with zipfile.ZipFile(target) as zf:
                names = zf.namelist()
                self.assertIsNone(zf.testzip())
            self.assertIn("py-docstrings/SKILL.md", names)
            self.assertIn("py-docstrings/LICENSE", names)
            self.assertIn("py-docstrings/scripts/check_docstrings.py", names)
            self.assertTrue(all(n.startswith("py-docstrings/") for n in names))
            self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".pyc")])
            again = package_skill.build(SKILL, tmp / "again")
            self.assertEqual(target.read_bytes(), again.read_bytes())
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
