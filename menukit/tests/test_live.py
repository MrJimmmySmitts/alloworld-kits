"""Tests for a menu that keeps up with what it's about."""

from __future__ import annotations

import unittest
from typing import cast

from menukit.live import LiveMenu
from menukit.menu import Item
from menukit.screen import Quit, Stage
from sketchkit.sketch import Sketch


class Silent:
    """A sketch that keeps the words."""

    def __init__(self) -> None:
        self.words: list[str] = []

    def button(self, _sketch: object, _box: object, label: str, **_looks: object) -> None:
        self.words.append(label)

    def heading(self, _sketch: object, _stage: object, *words: object) -> None:
        self.words += map(str, words[:2])


class LiveMenuTests(unittest.TestCase):
    def test_it_is_drawn_as_things_are_now(self) -> None:
        items = [Item("Continue", Quit), Item("Play", Quit)]
        said = ["one"]
        menu = LiveMenu("Game", lambda: tuple(items), lambda: said[0], behind=lambda: said[0])
        look = Silent()
        menu.look = look  # type: ignore[assignment]  # what's asked of a look, and no more
        menu.focus = 1
        menu.draw(cast(Sketch, None), Stage())
        self.assertEqual(look.words, ["Game", "one", "Continue", "Play"])
        del items[1]
        said[0] = "two"
        look.words.clear()
        menu.draw(cast(Sketch, None), Stage())
        self.assertEqual(look.words, ["Game", "two", "Continue"])
        self.assertEqual((menu.focus, menu.backdrop), (0, "two"))

    def test_the_focus_leaves_a_button_that_cannot_be_used_any_more(self) -> None:
        live = [True]
        menu = LiveMenu("Game", lambda: (Item("A", Quit, enabled=live[0]), Item("B", Quit)))
        menu.look = Silent()  # type: ignore[assignment]  # as above
        live[0] = False
        menu.draw(cast(Sketch, None), Stage())
        self.assertEqual(menu.focus, 1)


if __name__ == "__main__":
    unittest.main()
