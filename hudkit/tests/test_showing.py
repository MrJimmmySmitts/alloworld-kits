"""Tests for the pieces that only show something: words, a bar and a row of dots."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any

from hudkit.pieces import Page, Piece
from hudkit.place import Box, Place
from hudkit.showing import Bar, Dots, Words
from sketchkit.sketch import XY

BOX = Box(10, 20, 30, 4)
PLACE = Place.fixed(BOX)


class Notes:
    """A sketch that notes what's asked of it; each of its colours is its own name."""

    def __init__(self) -> None:
        """Note nothing yet."""
        self.colours = SimpleNamespace(text="text", track="track", primary="primary", muted="dim")
        self.marks: list[tuple[Any, ...]] = []

    def box(self, *sides: float, **how: Any) -> None:
        """Note a box."""
        self.marks.append((sides, how["fill"], how["radius"]))

    def circle(self, centre: Any, radius: float, **how: Any) -> None:
        """Note a circle."""
        self.marks.append((tuple(centre), radius, how["fill"]))

    def text(self, x: float, y: float, words: str, **how: Any) -> None:
        """Note words."""
        self.marks.append((x, y, words, how["colour"], how["points"], how["bold"]))

    def points(self, units: float) -> float:
        """Return ``units`` as they are."""
        return units


def drawn(piece: Piece[Any], game: Any = None) -> list[tuple[Any, ...]]:
    """Return what ``piece`` draws in :data:`BOX`."""
    sketch: Any = Notes()
    piece.draw(sketch, BOX, game)
    marks: list[tuple[Any, ...]] = sketch.marks
    return marks


class ShowingTests(unittest.TestCase):
    def test_words_are_in_the_middle_and_as_tall_as_their_place(self) -> None:
        said = Words[str]("said", PLACE, lambda game: game)
        self.assertEqual(drawn(said, "Hot"), [(25, 22, "Hot", "text", 4, False)])
        self.assertEqual(drawn(said, ""), [])
        loud = Words[str]("said", PLACE, lambda g: g, lambda g, c: g + c.text, bold=True)
        self.assertEqual(drawn(loud, "Hot"), [(25, 22, "Hot", "Hottext", 4, True)])

    def test_a_bar_fills_by_how_much_there_is_and_no_further(self) -> None:
        bar = Bar[float]("bar", PLACE, lambda game: game)
        track = ((10, 20, 30, 4), "track", 2)
        self.assertEqual(drawn(bar, 0.5), [track, ((10, 20, 15, 4), "primary", 2)])
        self.assertEqual(drawn(bar, 7), [track, ((10, 20, 30, 4), "primary", 2)])
        self.assertEqual((drawn(bar, 0), drawn(bar, -1)), ([track], [track]))
        red = Bar[float]("bar", PLACE, lambda game: game, lambda game, colours: "red")
        self.assertEqual(drawn(red, 1)[1][1], "red")

    def test_dots_go_from_either_end(self) -> None:
        dots = Dots[int]("dots", PLACE, lambda game: game)
        self.assertEqual(drawn(dots, 2), [((12, 22), 2, "dim"), ((18, 22), 2, "dim")])
        self.assertEqual(drawn(dots, 0), [])
        right = Dots[int]("dots", PLACE, lambda g: g, lambda g, c: "red", from_right=True)
        self.assertEqual(drawn(right, 2), [((38, 22), 2, "red"), ((32, 22), 2, "red")])
        close = Dots[int]("dots", PLACE, lambda game: game, apart=1)
        self.assertEqual(drawn(close, 2), [((12, 22), 2, "dim"), ((16, 22), 2, "dim")])

    def test_the_pointer_goes_through_and_they_show_only_when_theyre_to(self) -> None:
        under = Piece[bool]("under", PLACE, lambda *_: None)
        for over in (
            Words[bool]("over", PLACE, lambda _: "a", shown=lambda game: game),
            Bar[bool]("over", PLACE, lambda _: 1, shown=lambda game: game),
            Dots[bool]("over", PLACE, lambda _: 1, shown=lambda game: game),
        ):
            page = Page((under, over))
            found = page.find(XY(25, 22), Box(0, 0, 100, 100), True)
            assert found is not None
            self.assertIs(found[0], under)
            self.assertEqual([piece.key for piece in page.showing(False)], ["under"])


if __name__ == "__main__":
    unittest.main()
