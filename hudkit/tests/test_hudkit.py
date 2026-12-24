"""Tests for the HUD kit: places, pieces, and the world through a view."""

from __future__ import annotations

import unittest
from dataclasses import dataclass, field
from typing import Any

from hudkit.hud import Hud, Piece
from hudkit.place import Anchor, Box, Place, Screen
from hudkit.view import View
from sketchkit.palette import Palette
from sketchkit.sketch import XY, Sketch
from sketchkit.sprites import Frame

SCREEN = Screen(16, 11)
COLOURS = Palette("test", *(["#FFFFFF"] * 19))


class Recorder:
    """A sketch that notes each call; a unit is 10 pixels."""

    def __init__(self) -> None:
        self.colours = COLOURS
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        if name in {"pixels", "points"}:
            return lambda units: units * 10
        return lambda *args, **kwargs: self.calls.append((name, args, kwargs))


@dataclass
class Game:
    boss: bool = False
    drawn: list[tuple[str, Box]] = field(default_factory=list)


def noted(key: str) -> Any:
    def draw(sketch: Sketch, box: Box, game: Game) -> None:
        del sketch
        game.drawn.append((key, box))

    return draw


HEALTH = Place(Anchor.TOP_LEFT, 6, 1, 1, 0.5)
BOSS = Place(Anchor.BOTTOM, 8, 1, 0, 0.5)
HUD: Hud[Game] = Hud(
    (
        Piece("health", HEALTH, noted("health")),
        Piece("boss", BOSS, noted("boss"), shown=lambda game: game.boss),
        Piece("page", None, noted("page"), shown=lambda game: game.boss),
    )
)


class PlaceTests(unittest.TestCase):
    def test_a_place_goes_in_from_what_it_is_held_to(self) -> None:
        wanted = {
            Anchor.TOP_LEFT: (1, 0.5),
            Anchor.TOP: (8, 0.5),
            Anchor.TOP_RIGHT: (13, 0.5),
            Anchor.LEFT: (1, 5.5),
            Anchor.MIDDLE: (8, 5.5),
            Anchor.RIGHT: (13, 5.5),
            Anchor.BOTTOM_LEFT: (1, 9.5),
            Anchor.BOTTOM: (8, 9.5),
            Anchor.BOTTOM_RIGHT: (13, 9.5),
        }
        for anchor, (x, y) in wanted.items():
            with self.subTest(anchor=anchor):
                box = SCREEN.put(Place(anchor, 2, 1, 1, 0.5))
                self.assertEqual(box, Box(x, y, 2, 1))

    def test_a_wider_screen_moves_only_what_is_held_to_its_right(self) -> None:
        wide = Screen(20, 11)
        self.assertEqual(wide.put(HEALTH), SCREEN.put(HEALTH))
        corner = Place(Anchor.TOP_RIGHT, 2, 1)
        self.assertEqual(wide.put(corner).x - SCREEN.put(corner).x, 4)

    def test_a_box_s_sides_and_what_it_holds(self) -> None:
        box = Box(1, 2, 3, 4)
        self.assertEqual((box.area, box.sides), ((1, 2, 4, 6), (1, 2, 3, 4)))
        self.assertEqual(box.centre, (2.5, 4))
        for at, held in (((1, 2), True), ((4, 6), True), ((4.1, 3), False), ((2, 1.9), False)):
            with self.subTest(at=at):
                self.assertEqual(box.holds(XY(*at)), held)


class HudTests(unittest.TestCase):
    def test_it_draws_the_pieces_that_show_in_their_boxes_from_the_bottom_up(self) -> None:
        game = Game()
        HUD.draw(Recorder(), SCREEN, game)
        self.assertEqual(game.drawn, [("health", Box(1, 0.5, 6, 1))])
        game = Game(boss=True)
        HUD.draw(Recorder(), SCREEN, game)
        self.assertEqual([key for key, _box in game.drawn], ["health", "boss", "page"])
        self.assertEqual(game.drawn[-1][1], SCREEN.box, "no place: the whole screen")

    def test_the_pointer_finds_the_topmost_piece_showing(self) -> None:
        self.assertEqual(HUD.at(XY(2, 1), SCREEN, Game()), "health")
        self.assertIsNone(HUD.at(XY(8, 10), SCREEN, Game()), "the boss's isn't showing")
        self.assertEqual(HUD.at(XY(2, 1), SCREEN, Game(boss=True)), "page")

    def test_a_piece_s_box_is_known_shown_or_not(self) -> None:
        self.assertEqual(HUD.box("boss", SCREEN), Box(4, 9.5, 8, 1))

    def test_two_pieces_can_t_share_a_key(self) -> None:
        with self.assertRaises(ValueError):
            Hud((Piece("a", None, noted("a")), Piece("a", None, noted("a"))))


class ViewTests(unittest.TestCase):
    view = View(Box(2, 1, 8, 6), XY(10, 20), 2.0)

    def test_the_pointer_goes_to_the_world_and_back(self) -> None:
        self.assertEqual(self.view.to_screen(XY(11, 21)), (4, 3))
        self.assertEqual(self.view.to_world(XY(4, 3)), (11, 21))
        self.assertEqual(self.view.seen, (10, 20, 14, 23))

    def test_a_view_at_no_scale_is_refused(self) -> None:
        for scale in (0.0, -1.0):
            with self.subTest(scale=scale), self.assertRaises(ValueError):
                View(SCREEN.box, scale=scale)

    def test_all_that_is_drawn_through_it_is_moved_and_scaled(self) -> None:
        screen = Recorder()
        world: Sketch = self.view.through(screen)
        frame = Frame("sheet", 0, 0, 8, 8)
        world.box(11, 21, 1, 2, fill="#111111", radius=0.5)
        world.frame(11, 21, 1, 2)
        world.placeholder(11, 21, 1, 2, "chest")
        world.circle(XY(11, 21), 0.5, line="#222222")
        world.line(XY(10, 20), XY(11, 21), colour="#333333", width=3.0)
        world.shape([XY(10, 20), XY(11, 21), XY(10, 21)], fill="#444444", smooth=True)
        world.text(11, 21, "Hi", points=7.0, bold=True)
        world.sprite(frame, 11, 21, 1, 2, flip=True)
        sides = (4, 3, 2, 4)
        shape = {"line": None, "fill": "#444444", "width": 1.5, "smooth": True}
        self.assertEqual(
            screen.calls,
            [
                ("box", sides, {"line": None, "fill": "#111111", "radius": 1.0}),
                ("frame", sides, {}),
                ("placeholder", (*sides, "chest"), {}),
                ("circle", ((4, 3), 1.0), {"line": "#222222", "fill": None}),
                ("line", ((2, 1), (4, 3)), {"colour": "#333333", "width": 3.0}),
                ("shape", ([(2, 1), (4, 3), (2, 3)],), shape),
                ("text", (4, 3, "Hi"), {"colour": None, "points": 7.0, "bold": True}),
                ("sprite", (frame, *sides), {"flip": True, "smooth": False}),
            ],
        )

    def test_it_measures_in_the_world_s_units(self) -> None:
        world = self.view.through(Recorder())
        self.assertEqual((world.pixels(1), world.points(1)), (20, 20))
        self.assertEqual(world.seen(), self.view.seen)
        self.assertIs(world.colours, COLOURS)


if __name__ == "__main__":
    unittest.main()
