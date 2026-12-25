"""The play recorder: what it says differs, what it leaves out, and a game's folder recorded."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path

from alloengine import recording
from alloengine.recording import Look

SECOND = 120  # steps, as every game plays

GAME = """
from alloengine.recording import Look

def ball(speed):
    at = 0
    for step in range(200):
        at += speed
        yield f"at {at}"
        yield Look("COLOUR")

SCENES = {"slow": lambda: ball(1), "quick": lambda: ball(SPEED)}
"""


def line(*, play: str = "walks", look: str = "blue", home: Path | None = None) -> str:
    """Two seconds of the same thing, but for its last step."""

    def scene() -> Iterator[str | Look]:
        for step in range(SECOND * 2):
            last = step == SECOND * 2 - 1
            yield Look(look if last else "blue")
            yield play if last else "walks"

    return recording.fingerprints(scene, home)


class DifferenceTests(unittest.TestCase):
    def test_the_same_play_is_the_same(self) -> None:
        self.assertEqual(recording.difference(line(), line()), "")

    def test_it_says_what_differs_and_from_when(self) -> None:
        self.assertEqual(
            recording.difference(line(), line(play="runs")), "plays differently in second 2"
        )
        self.assertEqual(
            recording.difference(line(), line(look="red")), "looks differently in second 2"
        )

    def test_a_scene_new_or_gone_is_told_of(self) -> None:
        found = recording.compared(
            {"old": line(), "kept": line()}, {"kept": line(), "new": line()}
        )
        self.assertEqual(found, ["old: gone", "new: new"])

    def test_where_the_game_is_kept_makes_no_difference(self) -> None:
        one, other = Path("one", "game"), Path("other", "place")
        self.assertEqual(
            line(look=repr(str(one / "art.png")), home=one),
            line(look=repr(str(other / "art.png")), home=other),
        )


class GameTests(unittest.TestCase):
    """A game's folder, recorded and checked as a game does it."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def write(self, *, speed: int = 2, colour: str = "blue") -> None:
        (self.home / "tools").mkdir(exist_ok=True)
        text = GAME.replace("SPEED", str(speed)).replace("COLOUR", colour)
        (self.home / recording.SCENES).write_text(text, "utf-8")

    def run_it(self, *arguments: str) -> tuple[int, str]:
        done = subprocess.run(
            [sys.executable, "-B", "-m", "alloengine.recording", *arguments],
            cwd=self.home, capture_output=True, text=True, check=False, timeout=60,
            env={**os.environ, "PYTHONUTF8": "1"},
        )  # fmt: skip
        return done.returncode, done.stdout.strip() + done.stderr.strip()

    def test_a_change_in_the_play_or_the_look_is_found_and_no_other(self) -> None:
        self.write()
        code, said = self.run_it()
        self.assertEqual((code, said[:18]), (0, "Recorded 2 scenes "))
        code, said = self.run_it("check")
        self.assertEqual(
            (code, said[:39]), (0, "All 2 scenes play and look the same (0 "[:39]), said
        )
        self.write(speed=3)
        self.assertEqual(self.run_it("check"), (1, "quick: plays differently in second 1"))
        self.write(colour="red")
        self.assertEqual(
            self.run_it("check"),
            (1, "slow: looks differently in second 1\nquick: looks differently in second 1"),
        )

    def test_it_says_what_is_missing(self) -> None:
        self.assertIn("no tools/scenes.py here", self.run_it()[1])
        self.write()
        self.assertEqual(self.run_it("check")[0], 2, "nothing recorded to go by")
        self.assertEqual(self.run_it("chekc")[0], 2, "never records over a good recording")
        self.assertFalse((self.home / recording.KEPT).exists())


if __name__ == "__main__":
    unittest.main()
