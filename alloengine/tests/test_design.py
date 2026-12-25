"""The design document: the pattern, what's read from a game, the page and the command."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path

from alloengine.design.__main__ import main
from alloengine.design.facts import facts
from alloengine.design.pattern import TITLES, PatternError, unwritten, weave
from alloengine.design.survey import survey

GAME = {
    "__init__.py": '"""A game."""\n',
    "things.py": '''
"""Things."""
from dataclasses import dataclass

from alloengine.fight import Shield, Shoot
from alloengine.play import Vec
from alloengine.roles import Action as EngineAction, Behaviour, Entity, Page, Piece
from alloengine.shooter import Shooter


@dataclass
class Coin(Entity):
    position: Vec
    radius: float = 0.3


class Pirate(Shooter):
    """A pirate, after the ``coins`` of a :class:`~treasure.things.Coin` hoard:

    More that isn't wanted.
    """


class Captain(Pirate):
    """The worst of them."""


class _Hidden(Entity):
    """Not listed."""


class Action(EngineAction):
    """The game's own, named as the engine's."""


class Dig(Action):
    """Digs."""

    def land(self, by):
        pass


FIRE = Shoot(key="fire", name="Fire")
class DeepDive(Action):
    """Dives."""

    def land(self, by):
        pass


class Wave(Action):
    """Waves."""

    def land(self, by):
        pass


BOTH = (FIRE, Dig(key="dig", name="Dig"))
DIVES = (DeepDive(key="dive", name="Deep dive"), Wave(key="wave", name="A friendly wave"))
BAR = Page([Piece("purse", None), Piece("map", None)])
''',
    "spec.py": '''
"""Its spec."""
from alloengine.alone import GameSpec
from alloengine.play import Control

SPEC = GameSpec(
    "treasure", "Treasure <Island>", lambda *_: None, lambda *_: None,
    controls="arrows steer  ·  P pauses", pause_key="P", mouse_button=Control.ACTION,
    keys={"Left": Control.LEFT, "Return": Control.ACTION, "Enter": Control.ACTION},
    variants=(("calm", "Calm seas"),),
)
''',
    "phone.py": "import no_such_toolkit\n",
    "__main__.py": "raise SystemExit('the game was run')\n",
}


class DesignTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.package = self.folder / "treasure"
        self.package.mkdir()
        for name, code in GAME.items():
            (self.package / name).write_text(code, "utf-8")
        sys.path.insert(0, folder.name)
        self.addCleanup(self.forget)
        self.doc = self.folder / "docs" / "design.md"

    def forget(self) -> None:
        sys.path.remove(str(self.folder))
        for name in [name for name in sys.modules if name.partition(".")[0] == "treasure"]:
            del sys.modules[name]

    def run_it(self, *more: str) -> tuple[int, str]:
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            code = main(["treasure", "--doc", str(self.doc), *more])
        return code, said.getvalue()

    def test_every_element_is_listed_under_its_role_and_parent(self) -> None:
        roles = facts(survey("treasure"))["roles"]
        self.assertIn("- **Coin**\n", roles)
        self.assertIn(
            "- **Pirate** (a kind of `Shooter`): A pirate, after the `coins` of a Coin hoard\n"
            "  - **Captain**: The worst of them.",
            roles,
        )
        self.assertNotIn("_Hidden", roles)
        self.assertIn("Each a `Shoot`: Fire.", roles)
        self.assertIn("Each a `Piece`: purse, map.", roles)
        self.assertIn("The engine's own: `Shield`.", roles)
        self.assertIn("### Behaviour: where they go next\n\nNone of its own.", roles)

    def test_a_class_named_as_the_engines_keeps_its_own_kinds(self) -> None:
        roles = facts(survey("treasure"))["roles"]
        self.assertIn("- **Action**: The game's own, named as the engine's.\n  - **Dig**", roles)

    def test_one_made_and_named_as_its_class_isnt_said_twice(self) -> None:
        roles = facts(survey("treasure"))["roles"]
        self.assertNotIn("Each a `Dig`", roles)
        self.assertNotIn("Each a `DeepDive`", roles, "the same words, spaced")
        self.assertIn("Each a `Wave`: A friendly wave.", roles, "a name of its own is said")

    def test_the_controls_come_from_the_spec(self) -> None:
        controls = facts(survey("treasure"))["controls"]
        self.assertIn("- Arrows steer\n- P pauses", controls)
        self.assertIn("| Action | Enter, Left click |", controls)
        self.assertIn("| Pause | P |", controls)
        self.assertIn("Variants: Calm seas.", controls)

    def test_a_module_needing_something_not_installed_is_named(self) -> None:
        self.assertEqual(survey("treasure").unread, ("treasure.phone",))

    def test_a_games_own_broken_import_isnt_hidden(self) -> None:
        (self.package / "phone.py").write_text("import treasure.nowhere\n", "utf-8")
        with self.assertRaises(ModuleNotFoundError):
            survey("treasure")

    def test_the_makers_words_are_kept_and_the_games_are_renewed(self) -> None:
        self.assertEqual(self.run_it()[0], 0)
        first = self.doc.read_text("utf-8")
        self.assertEqual([line[3:] for line in first.splitlines() if line[:3] == "## "],
                         list(TITLES))  # fmt: skip
        asked = "*To write: who you are, where you are, and what's gone wrong there.*"
        mine = first.replace(asked, "An island.\n\n### Its map\n\n```\n## not a section\n```")
        self.doc.write_text(mine.replace("Captain", "Old name"), "utf-8", newline="\n")
        self.assertEqual(self.run_it("--check")[0], 1)
        self.assertIn("Old name", self.doc.read_text("utf-8"))  # (a check writes nothing)
        code, said = self.run_it()
        self.assertEqual(code, 0)
        self.assertNotIn("The world", said)
        self.assertIn("What's next", said)
        self.assertEqual(self.doc.read_text("utf-8"), mine)
        self.assertEqual(self.run_it("--check")[0], 0)

    def test_the_sections_are_put_in_the_patterns_order(self) -> None:
        found = {"controls": "c", "roles": "r", "kits": "k"}
        new = weave("# X\n\n## What's next\n\nMore.\n\n## The world\n\nHere.\n", "X", found)
        self.assertLess(new.index("Here."), new.index("More."))
        self.assertEqual(new, weave(new, "X", found))
        self.assertNotIn("The world", unwritten(new))

    def test_a_document_off_the_pattern_is_refused_and_left_alone(self) -> None:
        for bad, why in (
            ("## Enemies\n", "isn't one of the sections"),
            ("## The world\n\n## The world\n", "there twice"),
            ("## How it plays\n\n<!-- engine: controls -->\nmine\n", "lost its end"),
        ):
            with self.subTest(why):
                self.doc.parent.mkdir(exist_ok=True)
                self.doc.write_text(bad, "utf-8", newline="\n")
                code, said = self.run_it()
                self.assertEqual(code, 1)
                self.assertIn(why, said)
                self.assertEqual(self.doc.read_text("utf-8"), bad)
        with self.assertRaises(PatternError):
            weave("## Enemies", "X", {})

    @unittest.skipUnless(importlib.util.find_spec("markdown_it"), "the design extra's")
    def test_the_page_shows_it_all_and_runs_nothing(self) -> None:
        self.run_it()
        words = self.doc.read_text("utf-8")
        self.doc.write_text(words.replace("*To write: what comes next, and what's still"
                            " undecided.*", "<script>bad()</script>"), "utf-8")  # fmt: skip
        page = self.folder / "design.html"
        self.assertEqual(self.run_it("--page", str(page))[0], 0)
        shown = page.read_text("utf-8")
        self.assertIn("<title>Treasure &lt;Island&gt;: design document</title>", shown)
        self.assertIn("<strong>Captain</strong>", shown)
        self.assertNotIn("<script", shown)
        self.assertNotIn("engine: roles", shown)
        self.assertNotIn("http", shown)


if __name__ == "__main__":
    unittest.main()
