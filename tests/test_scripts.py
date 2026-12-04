"""Tests for the skill's helper scripts. Run: python3 -m unittest discover tests"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "py-docstrings" / "scripts"
CASES = ROOT / "evals" / "cases"
sys.path.insert(0, str(SCRIPTS))

import check_docstrings as cd  # noqa: E402
import docstring_inventory as inv  # noqa: E402
import verify_docstring_only as vd  # noqa: E402


def run_script(name: str, *args: str, cwd: Path | None = None):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        capture_output=True, text=True, cwd=cwd, timeout=60,
    )


class TempDir(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name: str, source: str, encoding: str = "utf-8") -> Path:
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(source), encoding=encoding)
        return path


class InventoryTest(TempDir):
    SOURCE = '''
        import contextlib
        from abc import ABC, abstractmethod
        from functools import wraps


        class Base(ABC):
            def __init__(self):
                pass

            @abstractmethod
            def run(self): ...

            @property
            def size(self):
                return 1

            @size.setter
            def size(self, value):
                pass

            def _private(self):
                pass


        class Thing:
            def __init__(self, x):
                self.x = x

            def __repr__(self):
                return "Thing"


        class AppError(Exception):
            pass


        def gen():
            yield 1


        async def agen():
            yield 1


        def deco(func):
            @wraps(func)
            def wrapper(*a):
                return func(*a)
            return wrapper


        @contextlib.contextmanager
        def ctx():
            yield


        def outer():
            def inner():
                pass
            return 1
        '''

    def items(self, *args: str) -> dict[str, list[str]]:
        """Map qualname -> flags; a property and its setter share a key."""
        path = self.write("m.py", self.SOURCE)
        found = inv.collect(path)
        keep_all = "--all" in args
        name = next((a.split("=", 1)[1] for a in args if a.startswith("name=")), None)
        out: dict[str, list[str]] = {}
        for i in inv.select(found, name, keep_all):
            out[i.qualname] = sorted(set(out.get(i.qualname, [])) | set(i.flags))
        return out

    def test_flags(self) -> None:
        items = self.items("--all")
        self.assertIn("abstract", items["Base.run"])
        self.assertIn("stub", items["Base.run"])
        self.assertIn("property", items["Base.size"])
        self.assertIn("generator", items["gen"])
        self.assertEqual({"async", "generator"} & set(items["agen"]),
                         {"async", "generator"})
        self.assertIn("decorator", items["deco"])
        self.assertIn("contextmanager", items["ctx"])
        self.assertIn("exception", items["AppError"])
        self.assertIn("init", items["Thing.__init__"])
        self.assertIn("init-no-params", items["Base.__init__"])
        self.assertIn("nested", items["outer.inner"])

    def test_default_skip(self) -> None:
        items = self.items()
        for skipped in ("Base._private", "Base.__init__", "Thing.__repr__",
                        "outer.inner", "deco.wrapper"):
            self.assertNotIn(skipped, items)
        self.assertIn("Thing.__init__", items)
        # The setter shares the getter's qualname; only the getter remains.
        self.assertEqual(items["Base.size"], ["property"])
        self.assertIn("setter", self.items("--all")["Base.size"])

    def test_name_keeps_target_but_skips_private_members(self) -> None:
        items = self.items("name=Base")
        self.assertIn("Base", items)
        self.assertIn("Base.run", items)
        self.assertNotIn("Base._private", items)
        self.assertIn("Base._private", self.items("name=Base", "--all"))
        self.assertIn("Base._private", self.items("name=Base._private"))

    def test_per_path_names(self) -> None:
        a = self.write("a.py", "def f(): pass\ndef g(): pass\n")
        b = self.write("b.py", "def f(): pass\ndef h(): pass\n")
        res = run_script("docstring_inventory.py", f"{a}::g", f"{b}::h", "--json")
        names = {(Path(i["path"]).name, i["qualname"]) for i in json.loads(res.stdout)}
        self.assertEqual(names, {("a.py", "g"), ("b.py", "h")})

    def test_encodings_and_runtime_doc(self) -> None:
        self.write("latin.py", '# -*- coding: latin-1 -*-\n"""Caf\xe9."""\n'
                   'print(__doc__)\n', encoding="latin-1")
        self.write("ru.py", '"""Модуль."""\n\ndef f():\n    """Вернуть."""\n')
        res = run_script("docstring_inventory.py", str(self.tmp), "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = {i["qualname"]: i for i in json.loads(res.stdout)}
        self.assertIn("uses-__doc__", data["latin"]["flags"])
        self.assertTrue(data["f"]["has_docstring"])
        self.assertIn("0 unparsable", res.stderr)

    def test_skips_vendored_dirs(self) -> None:
        self.write(".venv/lib/x.py", "def f(): pass\n")
        self.write("pkg/y_pb2.py", "def f(): pass\n")
        self.write("pkg/z.py", "def f(): pass\n")
        files = [p.name for p in inv.iter_files([self.tmp])]
        self.assertEqual(files, ["z.py"])


class VerifyTest(TempDir):
    OLD = textwrap.dedent('''
        """Module."""


        def f(x):
            """Old."""
            return x


        def g():
            pass
        ''')

    def compare(self, new: str, mode: str | None = None) -> tuple[bool, str]:
        return vd.compare(self.OLD, new, "m", mode)

    def test_docstring_only_change_is_ok(self) -> None:
        ok, msg = self.compare(self.OLD.replace('"""Old."""', '"""New.\n\n    More.\n    """'))
        self.assertTrue(ok, msg)

    def test_placeholder_replaced_by_docstring_is_ok(self) -> None:
        ok, msg = self.compare(self.OLD.replace("pass", '"""Doc."""'))
        self.assertTrue(ok, msg)

    def test_code_change_is_reported(self) -> None:
        ok, msg = self.compare(self.OLD.replace("return x", "return x + 1"))
        self.assertFalse(ok)
        self.assertIn("CHANGED", msg)
        self.assertIn("f", msg)

    def test_add_mode_rejects_edited_docstring(self) -> None:
        ok, msg = self.compare(self.OLD.replace('"""Old."""', '"""New."""'), "add")
        self.assertFalse(ok)
        self.assertIn("MODE", msg)
        ok, msg = self.compare(self.OLD.replace("    pass", '    """Doc."""'), "add")
        self.assertTrue(ok, msg)

    def test_rewrite_mode_rejects_new_docstring(self) -> None:
        ok, msg = self.compare(self.OLD.replace("    pass", '    """Doc."""'), "rewrite")
        self.assertFalse(ok)
        self.assertIn("g", msg)
        ok, msg = self.compare(self.OLD.replace('"""Old."""', '"""New."""'), "rewrite")
        self.assertTrue(ok, msg)

    def test_unparsable_new_file(self) -> None:
        ok, msg = self.compare("def f(:\n")
        self.assertFalse(ok)
        self.assertIn("ERROR", msg)

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_git_baseline_with_non_ascii(self) -> None:
        path = self.write("m.py", 'def f():\n    """Вернуть."""\n    return 1\n')
        git = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)
        subprocess.run([*git, "add", "."], cwd=self.tmp, check=True)
        subprocess.run([*git, "commit", "-qm", "x"], cwd=self.tmp, check=True)
        path.write_text('def f():\n    """Вернуть единицу."""\n    return 1\n',
                        encoding="utf-8")
        res = run_script("verify_docstring_only.py", str(path), "--mode", "rewrite")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        path.write_text('def f():\n    """Вернуть."""\n    return 2\n', encoding="utf-8")
        res = run_script("verify_docstring_only.py", str(path))
        self.assertEqual(res.returncode, 1)
        self.assertIn("CHANGED", res.stdout)

    def test_missing_file(self) -> None:
        res = run_script("verify_docstring_only.py", str(self.tmp / "nope.py"))
        self.assertEqual(res.returncode, 1)
        self.assertIn("no such file", res.stdout)


class CheckTest(TempDir):
    def findings(self, source: str, max_len: int = 72) -> list[tuple[str, str, str]]:
        source = textwrap.dedent(source)
        tree = ast.parse(source)
        found = cd.Checker("m.py", tree, source, max_len).run(None)
        return [(f.level, f.code, f.qualname) for f in found]

    def codes(self, source: str, **kw) -> set[str]:
        return {c for _, c, _ in self.findings(source, **kw)}

    def test_unknown_param_google_numpy_sphinx(self) -> None:
        google = '''
            def f(a: int) -> int:
                """Do.

                Args:
                    a: Thing.
                    b: Ghost.
                """
                return a
            '''
        numpy = '''
            def f(a):
                """Do.

                Parameters
                ----------
                a, ghost : int
                    Things.
                """
                return a
            '''
        sphinx = '''
            def f(a):
                """Do.

                :param ghost: Ghost.
                """
                return a
            '''
        for src in (google, numpy, sphinx):
            self.assertIn(("error", "unknown-param", "f"), self.findings(src))

    def test_incomplete_params(self) -> None:
        src = '''
            def f(a, b, *, c=1):
                """Do.

                Args:
                    b: Thing.
                """
            '''
        found = cd.Checker("m.py", ast.parse(textwrap.dedent(src)),
                           textwrap.dedent(src), 72).run(None)
        self.assertEqual([(x.code, x.message.split(" (")[0]) for x in found],
                         [("incomplete-params", "parameter list omits `a`, `c`")])

    def test_kwargs_downgrades_unknown_param(self) -> None:
        src = '''
            def f(**kwargs):
                """Do.

                Keyword Args:
                    timeout: Passed on.
                """
            '''
        self.assertIn(("warning", "unknown-param", "f"), self.findings(src))

    def test_star_args_and_bound_param(self) -> None:
        src = '''
            class C:
                def m(self, *args, **kwargs):
                    """Do.

                    Args:
                        self: Me.
                        *args: Forwarded.
                        **kwargs: Forwarded.
                    """
            '''
        self.assertEqual(self.codes(src), {"bound-param"})

    def test_type_repeated(self) -> None:
        src = '''
            def f(a: int, b) -> None:
                """Do.

                Args:
                    a (int): Thing.
                    b (str): Other.
                """
            '''
        self.assertEqual(self.findings(src), [("warning", "type-repeated", "f")])

    def test_yields_and_returns(self) -> None:
        src = '''
            def g() -> None:
                """Do.

                Yields:
                    Nothing.

                Returns:
                    Nothing.
                """
                print("x")


            def h():
                """Do.

                Yields:
                    Items.
                """
                yield 1


            class P:
                def stub(self) -> int:
                    """Do.

                    Returns:
                        A number.
                    """
                    raise NotImplementedError
            '''
        found = self.findings(src)
        self.assertIn(("error", "yields-without-yield", "g"), found)
        self.assertIn(("warning", "returns-without-value", "g"), found)
        self.assertFalse([f for f in found if f[2] in ("h", "P.stub")])

    def test_raises_traced_through_helpers(self) -> None:
        src = '''
            class E(Exception):
                pass


            def _check(x):
                if x:
                    raise E()


            class S:
                def run(self, x):
                    """Do.

                    Raises:
                        E: Bad.
                        ValueError: Bad value.
                        KeyError: Missing.
                    """
                    try:
                        _check(x)
                        self._more(x)
                    except KeyError:
                        raise

                def _more(self, x):
                    if x < 0:
                        raise ValueError(x)
            '''
        self.assertEqual(self.codes(src), set())

    def test_raises_unverified_and_opaque(self) -> None:
        src = '''
            def f(x):
                """Do.

                Raises:
                    TimeoutError: Slow.
                """
                return x


            def g(err):
                """Do.

                Raises:
                    TimeoutError: Slow.
                """
                raise err
            '''
        found = self.findings(src)
        self.assertIn(("warning", "raises-unverified", "f"), found)
        self.assertNotIn(("warning", "raises-unverified", "g"), found)

    def test_reraise_of_handler_variable(self) -> None:
        src = '''
            def f():
                """Do.

                Raises:
                    OSError: Disk.
                """
                try:
                    pass
                except OSError as exc:
                    raise exc
            '''
        self.assertEqual(self.codes(src), set())

    def test_raw_control_marker(self) -> None:
        src = 'def f():\n    r"""Help.\n\n    \\f\n    Notes.\n    """\n'
        self.assertIn(("error", "raw-control-marker", "f"), self.findings(src))
        ok = 'def f():\n    """Help.\n\n    \\f\n    Notes.\n    """\n'
        self.assertEqual(self.codes(ok), set())

    def test_text_checks(self) -> None:
        src = '''
            def get_user():
                """Get user."""


            def f():
                """This function does things."""


            def g():
                """Return a value that is described with far too many words to fit."""
            '''
        found = self.findings(src)
        self.assertIn(("warning", "summary-restates-name", "get_user"), found)
        self.assertIn(("warning", "filler-summary", "f"), found)
        self.assertIn(("warning", "line-too-long", "g"), found)
        self.assertNotIn("line-too-long", self.codes(src, max_len=100))

    def test_mixed_styles(self) -> None:
        src = '''
            def f(a):
                """Do.

                Args:
                    a: Thing.

                :returns: Value.
                """
                return a


            def g(a):
                """Do.

                :param a: Thing.
                """
            '''
        codes = self.codes(src)
        self.assertIn("mixed-style", codes)
        self.assertIn("file-mixed-styles", codes)

    def test_class_params_and_attributes(self) -> None:
        src = '''
            from dataclasses import dataclass


            @dataclass
            class D:
                """Data.

                Attributes:
                    a: Known.
                    ghost: Unknown.
                """

                a: int


            class C:
                """Thing.

                Args:
                    x: Known.
                    y: Unknown.
                """

                def __init__(self, x):
                    """Create.

                    Args:
                        x: Known.
                    """
                    self.x = x
            '''
        found = self.findings(src)
        self.assertIn(("warning", "unknown-attribute", "D"), found)
        self.assertIn(("error", "unknown-param", "C"), found)
        self.assertIn(("warning", "init-documented-twice", "C.__init__"), found)

    def test_inherited_init_is_not_checked(self) -> None:
        src = '''
            class C(Base):
                """Thing.

                Args:
                    anything: Passed to Base.
                """
            '''
        self.assertEqual(self.codes(src), set())

    def test_eval_cases(self) -> None:
        res = run_script("check_docstrings.py", str(CASES / "c15_good_docstrings.py"))
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(res.stdout, "")
        res = run_script("check_docstrings.py", str(CASES / "c12_existing.py"), "--json")
        self.assertEqual(res.returncode, 1)
        found = {(f["code"], f["qualname"]) for f in json.loads(res.stdout)}
        self.assertTrue({("unknown-param", "find_user"),
                         ("raises-unverified", "find_user"),
                         ("filler-summary", "find_user"),
                         ("type-repeated", "find_user"),
                         ("file-mixed-styles", "<module>")} <= found, found)


if __name__ == "__main__":
    unittest.main()
