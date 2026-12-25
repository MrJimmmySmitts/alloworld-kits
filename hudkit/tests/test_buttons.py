"""Tests for a button: what it does, what it says, and how it looks when it can't."""

from __future__ import annotations

import unittest
from typing import Any, cast

from hudkit.buttons import Button
from hudkit.pieces import Page
from hudkit.place import Box, Place
from sketchkit.palette import Palette
from sketchkit.sketch import XY, Sketch

SCREEN = Box(0, 0, 100, 50)
PLACE = Place.fixed(Box(10, 10, 20, 10))
ON, OFF = XY(15, 15), XY(50, 15)


class Colours:
    """Each colour is its own name."""

    def __getattr__(self, name: str) -> str:
        """Return the name asked for."""
        return name


class Notes:
    """A sketch that notes what's asked of it."""

    def __init__(self) -> None:
        """Note nothing yet."""
        self.colours = cast(Palette, Colours())
        self.boxes: list[dict[str, Any]] = []
        self.words: list[tuple[str, float, float, str]] = []

    def box(self, *sides: float, **how: Any) -> None:
        """Note a box."""
        self.boxes.append({"sides": sides, **how})

    def text(self, x: float, y: float, words: str, **how: Any) -> None:
        """Note words, how big and in what colour."""
        del x
        self.words.append((words, y, how["points"], how["colour"]))

    def points(self, units: float) -> float:
        """Return ``units`` as they are."""
        return units


class Lamp:
    """A game with something to switch."""

    lit = False
    broken = False

    def switch(self) -> None:
        """Turn it on, or off."""
        self.lit = not self.lit


class Named(Button[Lamp]):
    """One whose words and look follow the lamp."""

    def says(self, game: Lamp) -> str:
        """Return what it would do."""
        return "Off" if game.lit else "On"

    def under(self, game: Lamp) -> str:
        """Return how it is."""
        return "lit" if game.lit else ""

    def strong(self, game: Lamp) -> bool:
        """Return whether it's dark."""
        return not game.lit


def drawn(button: Button[Lamp], lamp: Lamp) -> Notes:
    """Return what ``button`` draws."""
    notes = Notes()
    Page([button]).draw(cast(Sketch, notes), SCREEN, lamp)
    return notes


class ButtonTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lamp = Lamp()
        self.button = Button[Lamp](
            "lamp", PLACE, "Lamp", Lamp.switch, live=lambda lamp: not lamp.broken
        )
        self.page = Page([self.button])

    def test_a_press_on_it_does_what_it_is_for(self) -> None:
        self.assertIs(self.page.press(ON, SCREEN, self.lamp), True)
        self.assertTrue(self.lamp.lit)
        self.assertIsNone(self.page.press(OFF, SCREEN, self.lamp))
        self.assertTrue(self.lamp.lit)

    def test_one_that_can_do_nothing_is_dimmed_and_does_nothing(self) -> None:
        self.assertEqual(drawn(self.button, self.lamp).boxes[0]["fill"], "raised")
        self.lamp.broken = True
        self.assertIs(self.page.press(ON, SCREEN, self.lamp), True, "it still landed on it")
        self.assertFalse(self.lamp.lit)
        notes = drawn(self.button, self.lamp)
        self.assertEqual((notes.boxes[0]["fill"], notes.boxes[0]["line"]), ("surface", "border"))
        self.assertEqual(notes.words[0][3], "muted")

    def test_a_game_can_say_what_a_dead_one_is_filled_with(self) -> None:
        button = Button[Lamp](
            "lamp", PLACE, "Lamp", live=lambda lamp: lamp.lit, dims=lambda colours: colours.faint
        )
        self.assertEqual(drawn(button, self.lamp).boxes[0]["fill"], "faint")
        self.lamp.switch()
        self.assertEqual(drawn(button, self.lamp).boxes[0]["fill"], "raised")

    def test_one_of_its_own_class_changes_its_words_and_stands_out(self) -> None:
        button = Named("lamp", PLACE, does=Lamp.switch, size=2, radius=1)
        notes = drawn(button, self.lamp)
        self.assertEqual(notes.boxes[0]["fill"], "primary")
        self.assertEqual(notes.boxes[0]["radius"], 1)
        self.assertEqual(notes.words, [("On", 15, 2, "on_primary")])
        self.lamp.switch()
        notes = drawn(button, self.lamp)
        self.assertEqual([words[0] for words in notes.words], ["Off", "lit"])
        self.assertLess(notes.words[0][1], 15)
        self.assertGreater(notes.words[1][1], 15)

    def test_a_dead_one_never_stands_out(self) -> None:
        button = Named("lamp", PLACE, live=lambda lamp: not lamp.broken)
        self.lamp.broken = True
        self.assertEqual(drawn(button, self.lamp).boxes[0]["fill"], "surface")

    def test_its_words_and_corners_go_by_its_height(self) -> None:
        notes = drawn(self.button, self.lamp)
        self.assertAlmostEqual(notes.words[0][2], 3.4)
        self.assertAlmostEqual(notes.boxes[0]["radius"], 1.9)

    def test_one_with_nothing_to_do_does_nothing(self) -> None:
        self.assertIs(Button[Lamp]("lamp", PLACE).press(ON, SCREEN, self.lamp), True)


if __name__ == "__main__":
    unittest.main()
