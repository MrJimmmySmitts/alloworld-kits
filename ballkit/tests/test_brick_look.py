"""How a game of bricks is drawn, what it's dressed in, and what flashes as blocks break."""

import unittest
from typing import Any

from arcadekit.core import Control
from arcadekit.vector import Vec
from ballkit.blocks import Kind, Kinds
from ballkit.bricks import BREAK, BrickGame, Court
from ballkit.grid import WallGrid
from ballkit.look import BrickLook
from ballkit.maps import WallMap, read
from ballkit.spreading import RunsOn
from ballkit.wall import Wall
from ballkit.worn import Worn
from hudkit.place import Box, Place
from hudkit.showing import Words
from sketchkit.palette import Palette, mix

STONE = Kind("s", "Stone")
HARD = Kind("h", "Hard", health=3)
CRACK = Kind("c", "Crack")
STEEL = Kind("#", "Steel", health=None)
KINDS = Kinds((STONE, HARD, CRACK, STEEL))
GRID = WallGrid(4, 2, width=4.0, height=2.0, top=4.0)
COURT = Court(16.0, 30.0, GRID, 27.0, 4.0, speeds=(24.0,))
COLOURS = Palette(
    "test", *(f"#{n:02X}{n * 2:02X}{n * 3:02X}" for n in range(1, 20))
)  # each colour its own
WORN = Worn("#AA0001", "#AA0002", "#AA0003", "#AA0004", "#AA0005", "#AA0006")


class Game(BrickGame[Kind]):
    """One wall, of each kind."""

    def __init__(self, *rows: str) -> None:
        super().__init__(1, COURT)
        self.rows = rows or ("sh c", "#   ")
        self.next_wall()

    def build(self, number: int) -> Wall[Kind] | None:
        if number > 1:
            return None
        return Wall(
            GRID, read(WallMap("W", self.rows), KINDS, GRID), self.random, (RunsOn(CRACK),)
        )


class Notes:
    """A sketch that notes what's asked of it, in order."""

    def __init__(self) -> None:
        self.colours = COLOURS
        self.marks: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        def note(*args: Any, **how: Any) -> None:
            self.marks.append((name, args, how))

        return note

    def points(self, units: float) -> float:
        return units

    pixels = points

    def fills(self, name: str) -> list[str]:
        return [how["fill"] for kind, _, how in self.marks if kind == name and how.get("fill")]

    def said(self) -> list[str]:
        return [args[2] for name, args, _ in self.marks if name == "text"]

    def of(self, name: str) -> list[tuple[tuple[Any, ...], dict[str, Any]]]:
        return [(args, how) for kind, args, how in self.marks if kind == name]


def drawn(game: Game, look: BrickLook | None = None) -> Notes:
    sketch: Any = Notes()
    (look or BrickLook(KINDS)).draw(sketch, game)
    notes: Notes = sketch
    return notes


def flying(game: Game) -> Game:
    """Serve ``game``'s ball."""
    game.press(Control.UP)
    return game


class LookTests(unittest.TestCase):
    def test_each_kind_has_its_colour_and_its_mark(self) -> None:
        notes = drawn(Game())
        steel = mix(COLOURS.text, COLOURS.surface, 0.25)
        colours = [COLOURS.primary, COLOURS.purple, COLOURS.amber, steel]
        self.assertEqual(notes.fills("box"), [*colours, COLOURS.primary])  # and the paddle
        self.assertEqual(notes.said(), ["Wall 1", "S", "H", "C", "#"])
        look = BrickLook()
        self.assertEqual(look.colour(HARD, COLOURS), COLOURS.primary, "it wasn't told of any")

    def test_a_block_is_in_its_place_with_a_dot_for_each_hit_left(self) -> None:
        game = Game(" h  ")
        notes = drawn(game)
        self.assertEqual(notes.of("box")[0][0], (4.16, 4.16, 4 - 0.32, 2 - 0.32))
        (x, y, mark), _ = notes.of("text")[1]
        self.assertEqual((round(x, 6), y, mark), (5.1, 5.0, "H"), "moved over for its dots")
        pips = [args[0] for args, how in notes.of("circle") if how["fill"] == COLOURS.bg]
        self.assertEqual([(round(at.x, 6), at.y) for at in pips], [(7.4, 5), (6.84, 5), (6.28, 5)])
        game.wall.strike((1, 0), 2)
        notes = drawn(game)
        self.assertNotIn(COLOURS.bg, notes.fills("circle"), "its last hit needs no dot")
        self.assertEqual(notes.of("text")[1][0][0], 6.0)

    def test_a_block_with_no_mark_says_nothing(self) -> None:
        class Plain(BrickLook):
            def mark(self, kind: Kind) -> str:
                del kind
                return ""

        self.assertEqual(drawn(Game(), Plain(KINDS)).said(), ["Wall 1"])

    def test_where_a_crack_runs_next_is_outlined(self) -> None:
        lines = [args for args, how in drawn(Game("cs  ")).of("box") if how.get("line")]
        self.assertEqual(lines, [(4.0, 4.0, 4.0, 2.0)])

        class Blind(Game):
            def foreseen(self) -> list[tuple[int, int]]:
                return []

        blind = drawn(Blind("cs  ")).of("box")
        self.assertFalse([1 for _, how in blind if how.get("line")])

    def test_the_paddle_and_the_ball_are_where_they_are(self) -> None:
        game = Game()
        game.place(5.0)
        notes = drawn(game)
        self.assertEqual(notes.of("box")[-1][0], (3.0, 27.0, 4.0, 0.6))
        self.assertEqual(notes.marks[-1][1], (game.ball.position, 0.35))
        self.assertEqual(notes.marks[-1][2], {"fill": COLOURS.text, "line": None})

    def test_the_ball_is_over_the_pieces_and_gone_once_its_lost(self) -> None:
        said = Words[Any]("said", Place.fixed(Box(0, 0, 4, 1)), lambda _: "Hello")
        game = Game()
        look = BrickLook(KINDS, (said,))
        notes = drawn(game, look)
        order = [mark[0] for mark in notes.marks]
        self.assertEqual((order[0], order[1], order[-1]), ("frame", "text", "circle"))
        balls = len(notes.of("circle"))
        game.stop()
        self.assertEqual(len(drawn(game, look).of("circle")), balls - 1)
        game.won = True
        self.assertEqual(len(drawn(game, look).of("circle")), balls)

    def test_the_spare_balls_are_shown_at_the_right(self) -> None:
        spare = [args for args, how in drawn(Game()).of("circle") if how["fill"] == COLOURS.muted]
        self.assertEqual([(at.x, at.y) for at, _ in spare], [(15.0, 1.2), (14.25, 1.2)])


class WornTests(unittest.TestCase):
    def test_each_part_is_in_the_colour_worn(self) -> None:
        game = flying(Game())
        game.worn = WORN
        notes = drawn(game)
        fills = notes.fills("box")
        self.assertEqual(fills[0], mix("#AA0004", COLOURS.surface, 0.75))
        self.assertEqual(notes.of("box")[0][0], (0, 0, 16.0, 30.0))
        self.assertEqual(fills[1], mix(COLOURS.primary, "#AA0003", 0.3))
        self.assertEqual((fills[-1], notes.fills("circle")[-1]), ("#AA0002", "#AA0001"))

    def test_a_trail_is_behind_a_ball_that_moves(self) -> None:
        game = Game()
        game.worn = WORN
        self.assertEqual(drawn(game).of("line"), [], "it's waiting")
        flying(game)
        game.ball.velocity = Vec(0, -0.2)
        ((tail, at), how) = drawn(game).of("line")[0]
        self.assertEqual((at, how["colour"], how["width"]), (game.ball.position, "#AA0005", 0.3))
        self.assertAlmostEqual((tail - at).y, 1.6)
        game.worn = Worn()
        self.assertEqual(drawn(game).of("line"), [])
        game.worn = WORN
        game.end()
        self.assertEqual(drawn(game).of("line"), [])

    def test_a_block_that_breaks_leaves_a_ring_that_spreads_and_goes(self) -> None:
        game = flying(Game("s h "))
        game.worn = WORN

        def rings() -> list[float]:
            return [args[1] for args, how in drawn(game).of("circle") if how.get("line")]

        game.ball.position, game.ball.velocity = Vec(2, 6.4), Vec(0, -0.2)
        game.step()
        self.assertEqual(rings(), [0.2])
        self.assertEqual([(f.look, f.points) for f in game.flashes], [(BREAK, (Vec(2, 5),))])
        for _ in range(18):
            game.step()
        self.assertAlmostEqual(rings()[0], 0.2 + 0.9 * 0.5, places=1)
        game.worn = Worn()
        self.assertEqual(rings(), [], "only if one's worn")
        self.assertEqual(len(drawn(game).of("circle")), 3 + 2 + 1, "dots, spare balls, the ball")
        game.worn = WORN
        game.serving = True  # it goes on fading while the next ball waits
        for _ in range(20):
            game.step()
        self.assertEqual(rings(), [])

    def test_a_hit_that_doesnt_break_leaves_none(self) -> None:
        game = flying(Game("h   "))
        game.ball.position, game.ball.velocity = Vec(2, 6.4), Vec(0, -0.2)
        game.step()
        self.assertEqual(game.wall.blocks[0, 0].health, 2)
        self.assertEqual(list(game.flashes), [])


if __name__ == "__main__":
    unittest.main()
