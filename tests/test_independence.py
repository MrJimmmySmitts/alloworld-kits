"""Each library stands alone: it imports only the standard library, itself, and what it declares.

An app that uses these libraries (Number Go Up, The Forge) must never be imported
from here, and one library may use another only by declaring it as a dependency
in its own ``pyproject.toml``, so each installs and works on its own.
"""

from __future__ import annotations

import ast
import re
import sys
import tempfile
import tomllib
import unittest
from collections.abc import Iterable
from pathlib import Path

from alloengine.design.survey import KITS

ROOT = Path(__file__).resolve().parent.parent
LIBRARIES = sorted(path.parent.name for path in ROOT.glob("*/pyproject.toml"))
# What a declared distribution is imported as, where the two names differ.
MODULE_OF = {
    "PySide6-Essentials": "PySide6",
    "cryptography": "cryptography",
    "flet-audio": "flet_audio",
    "markdown-it-py": "markdown_it",
    "pillow": "PIL",
}


def declared(library: str) -> set[str]:
    """Return the top-level modules ``library`` declares, its optional back ends included."""
    project = tomllib.loads((ROOT / library / "pyproject.toml").read_text("utf-8"))["project"]
    requirements = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        requirements += extra
    names = {re.split(r"[\s\[<>=!~;@]", item, maxsplit=1)[0] for item in requirements}
    return {MODULE_OF.get(name, name.replace("-", "_")) for name in names}


def imported(path: Path) -> set[str]:
    """Return the top-level modules the file at ``path`` imports (relative imports aside).

    ``typing_extensions`` for the type checker alone (it has its own copy) isn't one: under
    ``if TYPE_CHECKING`` it's never run, so nobody needs it installed.
    """
    return _named(ast.walk(ast.parse(path.read_text("utf-8")))) - _only_typed(path)


def _only_typed(path: Path) -> set[str]:
    """Return ``typing_extensions`` if the file at ``path`` never runs an import of it."""
    tree = ast.parse(path.read_text("utf-8"))
    typed = [
        node
        for block in ast.walk(tree)
        if isinstance(block, ast.If) and ast.unparse(block.test) == "TYPE_CHECKING"
        for line in block.body
        for node in ast.walk(line)
    ]
    run = _named(node for node in ast.walk(tree) if node not in typed)
    return {"typing_extensions"} - run


def _named(nodes: Iterable[ast.AST]) -> set[str]:
    found = set()
    for node in nodes:
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module.split(".")[0])
    return found


class IndependenceTests(unittest.TestCase):
    def test_the_libraries_are_here(self) -> None:
        expected = {"arcadekit", "sketchkit", "sealbox", "arcadeshell", "savekit", "soundkit"}
        expected |= {"recordkit", "settingskit", "menukit", "glitchkit", "defensekit", "cardkit"}
        expected |= {"hudkit", "ballkit", "trekkit", "alloengine"}
        self.assertTrue(expected <= set(LIBRARIES))

    def test_a_design_document_knows_them_all(self) -> None:
        self.assertEqual(sorted(KITS), LIBRARIES)

    def test_each_library_imports_only_what_it_declares(self) -> None:
        stdlib = set(sys.stdlib_module_names) | {"__future__"}
        for library in LIBRARIES:
            allowed = stdlib | {library} | declared(library)
            for path in sorted((ROOT / library / "src").rglob("*.py")):
                with self.subTest(path=path.relative_to(ROOT).as_posix()):
                    self.assertEqual(imported(path) - allowed, set())

    def test_only_a_type_checkers_import_is_let_off(self) -> None:
        typed = "if TYPE_CHECKING:\n    import typing_extensions, numbergoup\n"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "some.py"
            path.write_text(typed, "utf-8")
            self.assertEqual(imported(path), {"numbergoup"}, "no other module is")
            path.write_text(f"{typed}else:\n    import typing_extensions\n", "utf-8")
            self.assertIn("typing_extensions", imported(path), "nor that one, if it's run")

    def test_menukits_core_needs_no_toolkit(self) -> None:
        """Only its back ends (``menukit.qt``, ``menukit.flet``) import Qt or Flet."""
        source = ROOT / "menukit" / "src" / "menukit"
        for path in sorted(source.rglob("*.py")):
            if {"qt", "flet"} & set(path.relative_to(source).parts[:-1]):
                continue
            with self.subTest(path=path.name):
                self.assertFalse(imported(path) & {"PySide6", "flet"})

    def test_sketchkits_core_needs_no_toolkit(self) -> None:
        """Only its back ends (``sketchkit.qt``, ``sketchkit.flet``) import Qt or Flet."""
        source = ROOT / "sketchkit" / "src" / "sketchkit"
        for path in sorted(source.rglob("*.py")):
            if {"qt", "flet"} & set(path.relative_to(source).parts[:-1]):
                continue
            with self.subTest(path=path.name):
                self.assertFalse(imported(path) & {"PySide6", "flet"})


if __name__ == "__main__":
    unittest.main()
