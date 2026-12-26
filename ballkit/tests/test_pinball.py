"""A whole game of pinball: the plunger, the flippers, kicks, tilting, holes, balls saved."""

import unittest
from collections.abc import Sequence

import pytest

from arcadekit.collide import Hit, Post, Solid, Wall
from arcadekit.core import STEP, STEPS_A_SECOND, Control, replay
from arcadekit.vector import Vec
from ballkit.holes import Hole
from ballkit.lights import Lit
from ballkit.pinball import PinballGame
from ballkit.plunger import Plunger
from ballkit.tables import Bank, Bumper, Gate, Pair, Sling, Table

TABLE = Table(
    20,
    36,
    walls=(
        Wall(Vec(0, 0), Vec(0, 36), "left"),
        Wall(Vec(0, 0), Vec(20, 0), "top"),
        Wall(Vec(20, 0), Vec(20, 36), "right"),
        Wall(Vec(18, 9), Vec(18, 36), "lane"),
    ),
    plunger=Plunger(18, 20, 34),
    pairs=(Pair(Vec(9, 30), 4, 3),),
    bumpers=(Bumper(Vec(5, 10), 1), Bumper(Vec(12, 10), 1, kick=50)),
    slings=(Sling(Vec(2, 20), Vec(2, 25), Vec(4, 27)),),
    banks=(Bank.column(0, (14, 16), 0.5, 1.5),),
    gates=(Gate(Vec(18, 9), Vec(20, 9)),),
)
HOLE = Hole(Vec(9, 5), 1, seconds=0.5)


class Noting(PinballGame):
    """A game that notes all it's told of."""

    def __init__(self, seed: int = 1, balls: int = 3) -> None:
        super().__init__(seed, TABLE, balls=balls)
        self.told: list[object] = []
        self.open = False
        self.saves = 0.0

    def bumped(self, index: int) -> None:
        self.told.append(("bumped", index))
        self.gain(100)

    def slung(self, index: int) -> None:
        self.told.append(("slung", index))

    def target_hit(self, bank: int, index: int, lit: Lit) -> None:
        self.told.append((bank, index, lit))

    def touched(self, hit: Hit) -> None:
        self.told.append(hit.solid.tag)

    def extras(self) -> Sequence[Solid]:
        return () if self.open else (Post(HOLE.centre, HOLE.radius, "door"),)

    def holes(self) -> Sequence[Hole]:
        return (HOLE,) if self.open else ()

    def fell(self, hole: Hole) -> None:
        self.told.append(hole)

    def launched(self) -> None:
        self.told.append("launched")
        self.save_for(self.saves)

    def drained(self) -> None:
        self.told.append(("drained", self.tilted_over))

    def given_back(self) -> None:
        self.told.append("given back")


def run(game: PinballGame, seconds: float) -> None:
    """Play ``seconds`` on."""
    for _ in range(round(seconds * STEPS_A_SECOND)):
        game.step()


def place(game: PinballGame, at: Vec, velocity: Vec) -> None:
    """Put the ball in play at ``at``, going at ``velocity`` units a second."""
    game.start()
    game.serving = False
    game.ball.position, game.ball.velocity = at, velocity * STEP


def launch(game: PinballGame, seconds: float) -> None:
    """Hold the plunger ``seconds``, and let go."""
    game.press(Control.ACTION)
    run(game, seconds)
    game.release(Control.ACTION)


class Launching(unittest.TestCase):
    """The plunger, the gate, and a ball that comes back."""

    def test_holding_pulls_the_ball_down_and_letting_go_sends_it_up(self) -> None:
        game = Noting()
        assert game.ball.position == Vec(19, 33.5)
        game.press(Control.ACTION)
        run(game, 0.5)
        assert game.pull == pytest.approx(0.5)
        assert game.ball.position.y == pytest.approx(33.5 + 0.75)
        game.release(Control.ACTION)
        assert game.told == ["launched"]
        assert game.pull == 0
        assert game.ball.position == Vec(19, 33.5)
        assert game.ball.velocity.y / STEP == pytest.approx(-45)
        run(game, 0.1)
        assert game.ball.position.y < 30

    def test_nothing_launches_unpulled_or_twice(self) -> None:
        game = Noting()
        game.start()
        game.launch()
        assert game.serving
        launch(game, 0.5)
        velocity = game.ball.velocity
        game.pull = 0.5
        game.launch()
        assert game.ball.velocity == velocity
        assert game.told == ["launched"]

    def test_a_weak_launch_rolls_back_and_can_be_tried_again(self) -> None:
        game = Noting()
        launch(game, 0.05)
        assert not game.serving
        run(game, 5)
        assert game.serving
        assert game.balls == 3
        assert game.ball.position == Vec(19, 33.5)

    def test_the_gate_lets_it_out_and_not_back(self) -> None:
        game = Noting()
        place(game, Vec(19, 12), Vec(0, -40))
        run(game, 0.15)
        assert game.ball.position.y < 8
        place(game, Vec(19, 7), Vec(0, 10))
        run(game, 0.3)
        assert game.ball.position.y < 9
        assert "gate" in game.told


class Parts(unittest.TestCase):
    """What the ball strikes."""

    def test_bumpers_kick_each_as_hard_as_it_says_and_light_a_moment(self) -> None:
        for index, x, kick in ((0, 5, 30), (1, 12, 50)):
            game = Noting()
            place(game, Vec(x, 11.55), Vec(0, -10))
            game.step()
            assert game.told == [("bumped", index)]
            assert game.ball.velocity.y / STEP == pytest.approx(kick)
            assert [game.bumper_lit(i) for i in (0, 1)] == [index == 0, index == 1]
            run(game, 0.1)
            assert game.bumper_lit(index)
            run(game, 0.03)
            assert not game.bumper_lit(index)

    def test_a_ball_rattling_on_a_bumper_struck_it_once(self) -> None:
        class Tight(Noting):
            """A wall so close over the first bumper that a fast ball rattles between them."""

            def extras(self) -> Sequence[Solid]:
                return (Wall(Vec(0, 7.95), Vec(10, 7.95), "shelf"),)

        game = Tight()
        place(game, Vec(5, 8.47), Vec(0, 115))
        game.step()
        assert [hit.solid.tag for hit in game.ball.hits].count("bumper 0") > 1
        assert game.told.count(("bumped", 0)) == 1

    def test_a_slingshot_fires_on_a_real_hit_only(self) -> None:
        face = Vec(4, 27) - Vec(2, 20)
        off = Vec(face.y, -face.x).normalised()
        for speed, fired in ((20, [("slung", 0)]), (2, [])):
            game = Noting()
            place(game, Vec(3, 23.5) + off * 0.51, off * -speed)
            game.step()
            assert game.told == fired
            leaving = game.ball.velocity.dot(off) / STEP
            assert leaving == pytest.approx(26 if fired else 2, abs=0.3)

    def test_targets_light_one_by_one(self) -> None:
        game = Noting()
        for y in (14.7, 14.7, 16.7):
            place(game, Vec(1.05, y), Vec(-10, 0))
            game.step()
        assert game.told == [(0, 0, Lit.NEW), (0, 0, Lit.AGAIN), (0, 1, Lit.ALL)]

    def test_the_game_hears_of_its_own_solids_and_the_walls(self) -> None:
        game = Noting()
        place(game, Vec(9, 6.55), Vec(0, -10))
        game.step()
        place(game, Vec(0.55, 30), Vec(-10, 0))
        game.step()
        assert game.told == ["door", "left"]

    def test_each_flipper_is_up_while_its_key_is_held(self) -> None:
        for control, up in ((Control.LEFT, [True, False]), (Control.RIGHT, [False, True])):
            game = Noting()
            game.press(control)
            run(game, 0.2)
            assert [bar.raised for bar in game.flippers] == up
            game.release(control)
            run(game, 0.2)
            assert not any(bar.raised for bar in game.flippers)

    def test_scores_are_multiplied(self) -> None:
        game = Noting()
        game.times = 3
        game.gain(100)
        assert game.score == 300


class Saying(unittest.TestCase):
    """Words on the table for a moment."""

    def test_what_it_says_shows_a_moment_and_then_goes(self) -> None:
        game = Noting()
        place(game, Vec(9, 15), Vec())
        game.say("Ambush!")
        game.also("The door opens")
        assert game.shown == "Ambush! · The door opens"
        run(game, 1.4)
        assert game.shown
        run(game, 0.1)
        assert game.shown == ""


class Tilting(unittest.TestCase):
    """Nudging too often."""

    def nudged(self, times: int) -> Noting:
        """Return a game with a ball among the bumpers, nudged ``times`` at once."""
        game = Noting()
        place(game, Vec(9, 15), Vec())
        game.press(Control.LEFT)
        for _ in range(times):
            game.press(Control.UP)
            game.release(Control.UP)
        return game

    def test_a_nudge_jolts_the_ball_and_the_danger_cools(self) -> None:
        game = self.nudged(1)
        assert game.ball.velocity.y / STEP == pytest.approx(-8)
        assert game.nudged.danger == 1
        run(game, 0.5)
        assert game.nudged.danger == pytest.approx(0.75)
        assert not game.tilted_over

    def test_a_ball_waiting_isnt_nudged(self) -> None:
        game = Noting()
        game.press(Control.UP)
        assert game.nudged.danger == 0

    def test_tilted_the_flippers_die_nothing_kicks_and_nothing_scores(self) -> None:
        game = self.nudged(3)
        assert game.tilted_over
        velocity = game.ball.velocity
        game.nudge()
        assert game.ball.velocity == velocity
        assert not game.flippers[0].held
        game.press(Control.RIGHT)
        assert not game.flippers[1].held
        place(game, Vec(5, 11.55), Vec(0, -10))
        game.step()
        assert game.told == [("bumped", 0)]
        assert game.ball.velocity.y / STEP == pytest.approx(10, abs=0.5)
        assert game.score == 0

    def test_its_level_again_once_that_balls_lost(self) -> None:
        game = self.nudged(3)
        game.save_for(60)  # which a tilt forfeits
        game.told = []
        place(game, Vec(9, 36.6), Vec(0, 10))
        game.step()
        assert game.told == [("drained", True)]
        assert (game.balls, game.tilted_over, game.nudged.danger) == (2, False, 0)


class Losing(unittest.TestCase):
    """A ball lost, or given back."""

    def lose(self, game: PinballGame) -> None:
        """Have the ball fall off the bottom."""
        place(game, Vec(9, 36.6), Vec(0, 10))
        game.step()

    def test_a_ball_lost_soon_after_its_launch_is_given_back_once(self) -> None:
        game = Noting()
        game.saves = 2
        launch(game, 0.5)
        assert game.saving
        self.lose(game)
        assert game.told == ["launched", "given back"]
        assert (game.balls, game.serving, game.saving) == (3, True, False)
        self.lose(game)
        assert game.balls == 2

    def test_not_once_its_time_is_up(self) -> None:
        game = Noting()
        place(game, Vec(9, 15), Vec())
        game.save_for(0.1)
        run(game, 0.09)
        assert game.saving
        run(game, 0.02)
        assert not game.saving

    def test_the_last_ends_the_game(self) -> None:
        game = Noting(balls=1)
        self.lose(game)
        assert game.over
        assert game.balls == 0


class Falling(unittest.TestCase):
    """A ball down a hole."""

    def test_an_open_hole_catches_it_keeps_it_and_throws_it_out(self) -> None:
        game = Noting()
        game.open = True
        place(game, Vec(9, 6.05), Vec(0, -12))
        game.step()
        assert game.told == [HOLE]
        assert game.caught is HOLE
        game.press(Control.LEFT)
        run(game, 0.49)
        assert game.ball.position == HOLE.centre
        assert game.flippers[0].raised  # they still work
        run(game, 0.05)
        assert game.caught is None
        assert game.ball.position.y > 6.5
        assert game.told == [HOLE]


class Replaying(unittest.TestCase):
    """The same seed and keys play the same game."""

    def test_a_replay_ends_up_the_same(self) -> None:
        game = Noting(7)
        launch(game, 0.8)
        for control in (Control.LEFT, Control.UP, Control.RIGHT) * 6:
            game.press(control)
            run(game, 0.4)
            game.release(control)
        again = replay(Noting, 7, game.inputs, game.ticks)
        assert (again.ball.position, again.score) == (game.ball.position, game.score)
        assert again.told == game.told


if __name__ == "__main__":
    unittest.main()
