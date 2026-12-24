"""Tests for pieces and the pages made of them: what's seen is what can be pressed."""

from __future__ import annotations

import unittest
from dataclasses import dataclass, field

from test_hudkit import Recorder

from arcadekit.element import Element
from hudkit.pieces import Page, Piece
from hudkit.place import Anchor, Box, Place
from sketchkit.sketch import XY, Point, Sketch

SCREEN = Box(0, 0, 16, 10)


@dataclass
class Bag:
    """What a page shows: whether it's sealed, and what was pressed."""

    sealed: bool = False
    pressed: list[tuple[str, Box]] = field(default_factory=list)
    drawn: list[str] = field(default_factory=list)


class Button(Piece[Bag]):
    def draw(self, sketch: Sketch, box: Box, game: Bag) -> None:
        del sketch, box
        game.drawn.append(self.key)

    def press(self, at: Point, box: Box, game: Bag) -> str:
        del at
        game.pressed.append((self.key, box))
        return f"{self.key}!"


class Glass(Button):
    def takes(self, game: Bag) -> bool:
        return game.sealed


SMALL = Place(Anchor.TOP_LEFT, 2, 1)
INNER = Page([Button("in", SMALL)], key="inner", place=Place(Anchor.BOTTOM_RIGHT, 4, 4))
PAGE = Page([
    Button("done", SMALL),
    Button("seal", Place(Anchor.MIDDLE, 2, 2), shown=lambda game: not game.sealed),
    INNER,
    Glass("glass", None),
])  # fmt: skip


class PageTests(unittest.TestCase):
    def test_a_piece_and_a_page_are_elements(self) -> None:
        self.assertIsInstance(PAGE, Piece)
        self.assertTrue(issubclass(Piece, Element))

    def test_a_press_goes_to_what_shows_there(self) -> None:
        bag = Bag()
        self.assertEqual(PAGE.press(XY(1, 0.5), SCREEN, bag), "done!")
        self.assertEqual(PAGE.press(XY(8, 5), SCREEN, bag), "seal!")
        self.assertIsNone(PAGE.press(XY(8, 1), SCREEN, bag), "nothing's there")
        self.assertEqual([key for key, _box in bag.pressed], ["done", "seal"])

    def test_what_isn_t_shown_is_neither_drawn_nor_pressed(self) -> None:
        bag = Bag(sealed=True)
        PAGE.draw(Recorder(), SCREEN, bag)
        self.assertEqual(bag.drawn, ["done", "in", "glass"])
        self.assertEqual(PAGE.press(XY(8, 5), SCREEN, bag), "glass!", "it's over the rest")

    def test_a_page_on_a_page_presses_its_own_pieces_where_it_is(self) -> None:
        bag = Bag()
        self.assertEqual(PAGE.press(XY(12.5, 6.5), SCREEN, bag), "in!")
        self.assertEqual(bag.pressed, [("in", Box(12, 6, 2, 1))])

    def test_a_fixed_place_is_always_its_box(self) -> None:
        box = Box(3.3, 4.7, 2, 1)
        for on in (SCREEN, Box(0, 0, 5, 50)):
            self.assertEqual(on.put(Place.fixed(box)), box)

    def test_a_piece_from_a_function_ignores_a_press(self) -> None:
        plain: Piece[Bag] = Piece(
            "plain", None, lambda _sketch, _box, game: game.drawn.append("p")
        )
        bag = Bag()
        plain.draw(Recorder(), SCREEN, bag)
        self.assertEqual(bag.drawn, ["p"])
        self.assertIsNone(plain.press(XY(1, 1), SCREEN, bag))

    def test_a_piece_nobody_said_how_to_draw_says_so(self) -> None:
        with self.assertRaisesRegex(NotImplementedError, "blank"):
            Piece[Bag]("blank", None).draw(Recorder(), SCREEN, Bag())


if __name__ == "__main__":
    unittest.main()
