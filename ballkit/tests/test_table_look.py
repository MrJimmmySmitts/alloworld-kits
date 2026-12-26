"""How a table of pinball is drawn: its parts, what's lit, its words, and the ball over it all."""

import unittest
from collections.abc import Sequence
from typing import Any

import pytest

from arcadekit.collide import Box, Post, Solid, Wall
from arcadekit.vector import Vec
from ballkit.holes import Hole
from ballkit.pinball import PinballGame
from ballkit.plunger import Plunger
from ballkit.tablelook import TableLook, centred, spikes, usual
from ballkit.tables import Bank, Bumper, Gate, Pair, Sling, Table
from hudkit.place import Box as Area
from sketchkit.palette import Palette, mix

TABLE = Table(
    20,
    36,
    walls=(Wall(Vec(0, 0), Vec(0, 36)), Box(5, 0, 7, 1), Post(Vec(15, 2), 0.5)),
    plunger=Plunger(18, 20, 34, depth=1.5),
    pairs=(Pair(Vec(9, 30), 4, 3),),
    bumpers=(Bumper(Vec(5, 10), 1), Bumper(Vec(12, 10), 2)),
    slings=(Sling(Vec(2, 20), Vec(2, 25), Vec(4, 27)),),
    banks=(Bank.column(0, (14, 16), 0.5, 1.5),),
    gates=(Gate(Vec(18, 9), Vec(20, 8)),),
)
HOLE = Hole(Vec(9, 5), 1)
LIGHT = Palette("test", *(f"#{n:02X}{n * 2:02X}{n * 3:02X}" for n in range(1, 20)))


class Game(PinballGame):
    """A game whose hole is open or shut."""

    def __init__(self, balls: int = 3) -> None:
        super().__init__(1, TABLE, balls=balls)
        self.open = False

    def extras(self) -> Sequence[Solid]:
        return () if self.open else (Post(HOLE.centre, HOLE.radius, "door"),)

    def holes(self) -> Sequence[Hole]:
        return (HOLE,) if self.open else ()


class Notes:
    """A sketch that notes what's asked of it, in order."""

    def __init__(self, colours: Palette = LIGHT) -> None:
        self.colours = colours
        self.marks: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        def note(*args: Any, **how: Any) -> None:
            self.marks.append((name, args, how))

        return note

    def points(self, units: float) -> float:
        return units

    pixels = points

    def of(self, name: str) -> list[tuple[tuple[Any, ...], dict[str, Any]]]:
        return [(args, how) for kind, args, how in self.marks if kind == name]

    def circle_at(self, at: Vec) -> dict[str, Any] | None:
        """Return how the last circle at ``at`` was drawn (``None``: there's none)."""
        found = [how for args, how in self.of("circle") if (args[0].x, args[0].y) == (at.x, at.y)]
        return found[-1] if found else None

    def line_from(self, a: Vec, b: Vec) -> dict[str, Any]:
        """Return how the line from ``a`` to ``b`` was drawn."""
        return next(how for args, how in self.of("line") if args == (a, b))

    def said(self) -> list[str]:
        return [args[2] for args, _ in self.of("text")]


def drawn(game: PinballGame, look: TableLook | None = None) -> Notes:
    sketch: Any = Notes()
    (look or TableLook(usual(TABLE))).draw(sketch, game)
    notes: Notes = sketch
    return notes


class Parts(unittest.TestCase):
    """The table itself."""

    def test_every_sort_of_wall_is_drawn(self) -> None:
        sketch = drawn(Game())
        assert sketch.of("frame")[0][0] == (0, 0, 20, 36)
        plain = {"colour": LIGHT.muted, "width": 0.15}
        assert sketch.line_from(Vec(0, 0), Vec(0, 36)) == plain
        assert ((5, 0, 2, 1), {"fill": LIGHT.raised, "line": LIGHT.muted}) in sketch.of("box")
        assert sketch.circle_at(Vec(15, 2)) == {"fill": LIGHT.raised, "line": LIGHT.muted}
        assert sketch.line_from(Vec(18, 9), Vec(20, 8))["colour"] == LIGHT.faint

    def test_a_slingshots_kicking_face_is_twice_as_thick(self) -> None:
        sketch = drawn(Game())
        face = sketch.line_from(Vec(2, 20), Vec(4, 27))
        assert face == {"colour": LIGHT.amber, "width": 0.3}
        for a, b in ((Vec(2, 20), Vec(2, 25)), (Vec(2, 25), Vec(4, 27))):
            assert sketch.line_from(a, b) == {"colour": LIGHT.muted, "width": 0.15}

    def test_only_a_bumper_just_hit_is_lit(self) -> None:
        game = Game()
        game.start()
        game.serving = False
        game.ball.position, game.ball.velocity = Vec(12, 12.55), Vec(0, -0.1)
        game.step()
        sketch = drawn(game)
        lit = {"fill": LIGHT.primary, "line": LIGHT.primary}
        assert sketch.circle_at(Vec(12, 10)) == lit
        unlit = {"fill": mix(LIGHT.primary, LIGHT.surface, 0.7), "line": LIGHT.primary}
        assert sketch.circle_at(Vec(5, 10)) == unlit

    def test_a_target_lit_is_filled_and_the_rest_are_outlines(self) -> None:
        game = Game()
        game.lights[0].hit(1)
        boxes = drawn(game).of("box")
        assert ((0, 14, 0.5, 1.5), {"fill": None, "line": LIGHT.amber}) in boxes
        assert ((0, 16, 0.5, 1.5), {"fill": LIGHT.amber, "line": LIGHT.amber}) in boxes

    def test_a_door_shut_then_the_hole_open_and_dark_in_either_theme(self) -> None:
        game = Game()
        shut = drawn(game).circle_at(HOLE.centre)
        assert shut == {"fill": LIGHT.raised, "line": LIGHT.amber}
        game.open = True
        for text, shadow in (("#FFFFFF", "#0A0000"), ("#0A0000", "#FFFFFF")):
            colours = Palette(**{**LIGHT.__dict__, "text": text, "shadow": shadow})
            sketch: Any = Notes(colours)
            TableLook().draw(sketch, game)
            how = sketch.circle_at(HOLE.centre)
            assert how == {"fill": "#0A0000", "line": colours.primary}


class Moving(unittest.TestCase):
    """The plunger, the flippers and the ball."""

    def test_the_plunger_goes_back_as_its_pulled(self) -> None:
        game = Game()
        game.pull = 0.5
        how = {"fill": LIGHT.track, "line": LIGHT.muted}
        assert ((18, 34.75, 2, 1.25), how) in drawn(game).of("box")

    def test_the_flippers_go_grey_on_a_tilted_table(self) -> None:
        game = Game()
        left = game.flippers[0]
        assert drawn(game).line_from(left.pivot, left.tip) == {
            "colour": LIGHT.primary,
            "width": 0.7,
        }
        game.nudged.tilted = True
        for bar in game.flippers:
            assert drawn(game).line_from(bar.pivot, bar.tip)["colour"] == LIGHT.faint

    def test_the_ball_is_drawn_last_so_nothing_hides_it(self) -> None:
        game = Game()
        name, args, how = drawn(game).marks[-1]
        assert (name, args) == ("circle", (game.ball.position, 0.5))
        assert how == {"fill": LIGHT.text}

    def test_no_ball_down_a_hole_or_once_its_over_but_the_flippers_stay(self) -> None:
        game = Game()
        game.ball.position = Vec(9, 20)
        game.caught = HOLE
        sketch = drawn(game)
        assert sketch.circle_at(Vec(9, 20)) is None
        left = game.flippers[0]
        assert sketch.line_from(left.pivot, left.tip)
        game.caught = None
        assert drawn(game).circle_at(Vec(9, 20))
        game.end()
        assert drawn(game).circle_at(Vec(9, 20)) is None


class News(unittest.TestCase):
    """The words, and the spare balls."""

    def test_the_worst_news_shows_by_itself(self) -> None:
        game = Game()
        assert drawn(game).said() == []
        game.say("Saved!")
        assert drawn(game).said() == ["Saved!"]
        game.nudged.danger = 2
        assert drawn(game).said() == ["Careful!"]
        game.nudged.tilted = True
        sketch = drawn(game)
        assert sketch.said() == ["TILT"]
        (x, y, _), how = sketch.of("text")[0]
        assert (x, y) == pytest.approx((9, 18))
        assert (how["colour"], how["points"]) == (LIGHT.red, pytest.approx(1.76))

    def test_it_goes_where_its_told_or_the_middle(self) -> None:
        game = Game()
        game.say("Saved!")
        (x, y, _), how = drawn(game, TableLook(usual(TABLE, 21))).of("text")[0]
        assert (x, y) == pytest.approx((9, 21))
        assert how["colour"] == LIGHT.primary
        plain = Table(20, 36, (), Plunger(18, 20, 34), pairs=())
        place = usual(plain)[2].place
        assert place is not None
        assert Area(0, 0, 20, 36).put(place).centre == pytest.approx((10, 18))

    def test_a_dot_for_each_spare_ball_in_the_corner(self) -> None:
        for balls in (1, 3):
            sketch = drawn(Game(balls))
            dots = [args for args, how in sketch.of("circle") if how["fill"] == LIGHT.muted]
            assert len(dots) == balls - 1
            assert all(at.x < 4 and 34 < at.y < 36 for at, _ in dots)

    def test_words_are_centred_where_theyre_put(self) -> None:
        box = Area(0, 0, 20, 36).put(centred(7, 9, 2, 6))
        assert box.sides == pytest.approx((4, 8, 6, 2))


class Spikes(unittest.TestCase):
    """Spikes along a slingshot's face."""

    def test_they_point_away_from_it_on_either_side(self) -> None:
        sling = Sling(Vec(2, 20), Vec(2, 25), Vec(4, 27))
        for one, way in ((sling, 1), (sling.mirrored(10), -1)):
            found = spikes(one, 4, 0.5)
            assert len(found) == 4
            face = one.inner - one.top
            for index, (root, point) in enumerate(found):
                assert (root - one.top).length == pytest.approx(face.length * (index + 0.5) / 4)
                assert (point - root).length == pytest.approx(0.5)
                assert (point - root).dot(face) == pytest.approx(0)
                assert (point.x - root.x) * way > 0


if __name__ == "__main__":
    unittest.main()
