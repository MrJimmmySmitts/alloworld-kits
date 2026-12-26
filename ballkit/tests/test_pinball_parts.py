"""A pinball table's parts, each by itself: plunger, nudges, lights, holes, gates, flippers."""

import itertools
import math
import random
import unittest

import pytest

from arcadekit.collide import Ball, Box, Post, Wall
from arcadekit.core import STEP
from arcadekit.vector import Vec
from ballkit.angles import sent_off
from ballkit.holes import Hole
from ballkit.lights import Lights, Lit
from ballkit.nudging import Nudge, Nudged
from ballkit.plunger import Plunger
from ballkit.tables import Bank, Bumper, Gate, Pair, Sling, Table, curve


def ball(x: float, y: float, velocity: Vec | None = None) -> Ball:
    """Return a ball of radius a half, going at ``velocity`` units a second."""
    return Ball(Vec(x, y), (velocity or Vec()) * STEP, 0.5)


class SentOff(unittest.TestCase):
    """What a bumper does to how a ball goes."""

    def test_a_slow_ball_leaves_at_the_kick_and_keeps_going_across(self) -> None:
        sent = sent_off(Vec(3, 5) * STEP, Vec(0, 1), 30)
        assert (sent.x / STEP, sent.y / STEP) == pytest.approx((3, 30))

    def test_one_already_leaving_faster_is_left_alone(self) -> None:
        fast = Vec(3, 40) * STEP
        assert sent_off(fast, Vec(0, 1), 30) == fast


class Plungers(unittest.TestCase):
    """Pulling it, letting go, and a ball coming back to it."""

    plunger = Plunger(10, 12, 30, slowest=20, fastest=70, seconds=0.5, depth=2, bounce=0.3)

    def test_its_face_is_what_a_ball_lands_on(self) -> None:
        assert self.plunger.face == Wall(Vec(10, 30), Vec(12, 30), "plunger", 0.3)

    def test_the_ball_waits_on_it_and_goes_down_with_it(self) -> None:
        assert self.plunger.resting(0.5) == Vec(11, 29.5)
        assert self.plunger.resting(0.5, 0.5) == Vec(11, 30.5)

    def test_it_takes_its_seconds_to_pull_and_goes_no_further(self) -> None:
        pull = 0.0
        for _ in range(30):
            pull = self.plunger.drawn(pull)
        assert pull == pytest.approx(0.5)
        for _ in range(60):
            pull = self.plunger.drawn(pull)
        assert pull == 1.0

    def test_the_further_its_pulled_the_harder_it_launches(self) -> None:
        speeds = [self.plunger.launch(pull).y / STEP for pull in (0, 0.5, 1)]
        assert speeds == pytest.approx([-20, -45, -70])
        assert self.plunger.launch(1).x == 0

    def test_a_ball_come_to_rest_on_it_can_be_launched_again(self) -> None:
        assert self.plunger.holds(ball(11, 29.5))
        assert self.plunger.holds(ball(11, 29.46, Vec(0, 2.9)))

    def test_one_still_moving_or_elsewhere_cant(self) -> None:
        for other in (
            ball(11, 29.5, Vec(0, 3.1)),  # still rolling
            ball(11, 29.4),  # above it
            ball(9.9, 29.5),  # to its left
            ball(12.1, 29.5),  # and its right
        ):
            assert not self.plunger.holds(other)


class Nudges(unittest.TestCase):
    """Jolting the ball, the warning, and the tilt."""

    def setUp(self) -> None:
        self.table = Nudged(Nudge(up=8, sideways=3, warns_at=2, tilts_at=3, cools=2))
        self.ball = ball(5, 5)

    def nudge(self, times: int) -> None:
        """Nudge it ``times`` at once."""
        for _ in range(times):
            self.table.jolt(self.ball, random.Random(4))

    def test_a_nudge_jolts_the_ball_up_and_a_little_to_one_side(self) -> None:
        self.nudge(1)
        assert self.ball.velocity.y / STEP == pytest.approx(-8)
        sideways = random.Random(4).uniform(-3, 3)
        assert self.ball.velocity.x / STEP == pytest.approx(sideways)

    def test_two_at_once_warn_and_three_tilt(self) -> None:
        said = []
        for _ in range(3):
            self.nudge(1)
            said.append((self.table.warned, self.table.tilted))
        assert said == [(False, False), (True, False), (False, True)]

    def test_each_is_forgotten_with_time_but_a_tilt_isnt(self) -> None:
        self.nudge(2)
        for _ in range(121):  # half of one nudge, and a step
            self.table.cool()
        assert self.table.danger == pytest.approx(2 - 121 / 240)
        assert not self.table.warned
        self.nudge(2)
        for _ in range(2000):
            self.table.cool()
        assert self.table.danger == 0
        assert self.table.tilted

    def test_settling_forgives_it_all(self) -> None:
        self.nudge(3)
        self.table.settle()
        assert (self.table.danger, self.table.tilted) == (0, False)


class Lighting(unittest.TestCase):
    """Lighting things one by one."""

    def test_each_is_lit_once_and_the_last_puts_them_all_out(self) -> None:
        lights = Lights(3)
        assert [lights.hit(i) for i in (1, 1, 0)] == [Lit.NEW, Lit.AGAIN, Lit.NEW]
        assert lights.lit == {0, 1}
        assert lights.hit(2) is Lit.ALL
        assert lights.lit == set()
        assert lights.hit(2) is Lit.NEW

    def test_they_can_be_put_out(self) -> None:
        lights = Lights(2)
        lights.hit(0)
        lights.clear()
        assert lights.hit(1) is Lit.NEW


class Holes(unittest.TestCase):
    """Catching a ball, and throwing it out."""

    def test_it_catches_a_ball_whose_middle_is_over_it(self) -> None:
        hole = Hole(Vec(5, 5), 1)
        assert hole.catches(ball(5.9, 5))
        assert not hole.catches(ball(6.1, 5))

    def test_it_throws_it_down_the_table_from_just_outside(self) -> None:
        thrown = ball(5, 5)
        Hole(Vec(5, 5), 1, speed=14, sideways=4).throw(thrown, random.Random(3))
        assert (thrown.position.x, thrown.position.y) == pytest.approx((5, 6.6))
        sideways = random.Random(3).uniform(-4, 4)
        velocity = thrown.velocity * (1 / STEP)
        assert (velocity.x, velocity.y) == pytest.approx((sideways, 14))

    def test_it_can_throw_another_way(self) -> None:
        thrown = ball(5, 5)
        Hole(Vec(5, 5), 1, way=Vec(1, 0), speed=10, sideways=4).throw(thrown, random.Random(3))
        assert (thrown.position.x, thrown.position.y) == pytest.approx((6.6, 5))
        assert thrown.velocity.x / STEP == pytest.approx(10)
        assert abs(thrown.velocity.y / STEP) == pytest.approx(abs(random.Random(3).uniform(-4, 4)))


class Gates(unittest.TestCase):
    """Going through one way only."""

    def test_its_open_from_below_and_shut_to_a_ball_coming_back(self) -> None:
        for a, b in ((0, 10), (10, 0)):  # whichever end is first
            gate = Gate(Vec(a, 5), Vec(b, 5))
            assert not gate.shut(ball(5, 6, Vec(0, -10)))  # on its way up to it
            assert not gate.shut(ball(5, 6, Vec(0, 10)))  # falling, before it got through
            assert not gate.shut(ball(5, 4, Vec(0, -10)))  # through, and going on
            assert gate.shut(ball(5, 4, Vec(0, 10)))  # coming back

    def test_it_may_let_a_ball_through_another_way(self) -> None:
        gate = Gate(Vec(5, 0), Vec(5, 10), way=Vec(1, 0))
        assert gate.shut(ball(6, 5, Vec(-10, 0)))
        assert not gate.shut(ball(4, 5, Vec(10, 0)))

    def test_shut_its_a_wall(self) -> None:
        gate = Gate(Vec(0, 5), Vec(10, 5), bounce=0.6)
        assert gate.wall == Wall(Vec(0, 5), Vec(10, 5), "gate", 0.6)


class Layout(unittest.TestCase):
    """Where everything on a table goes."""

    def test_a_curve_goes_round_a_corner_from_wall_to_wall(self) -> None:
        walls = curve(Vec(5, 5), 5, 180, 270, count=4, bounce=0.6)
        assert len(walls) == 4
        first, last = walls[0].a, walls[-1].b
        assert (first.x, first.y) == pytest.approx((0, 5))
        assert (last.x, last.y) == pytest.approx((5, 0))
        for one, following in itertools.pairwise(walls):
            assert one.b == following.a
        for wall in walls:
            assert (wall.a - Vec(5, 5)).length == pytest.approx(5)
            assert wall.bounce == 0.6

    def test_a_slingshot_mirrored_is_the_same_on_the_other_side(self) -> None:
        sling = Sling(Vec(2, 20), Vec(2, 25), Vec(4, 27), kick=20, fires=2, bounce=0.6)
        other = sling.mirrored(10)
        assert (other.top, other.bottom, other.inner) == (Vec(18, 20), Vec(18, 25), Vec(16, 27))
        assert (other.kick, other.fires, other.bounce) == (20, 2, 0.6)

    def test_a_pair_of_flippers_hang_either_side_and_swing_up_together(self) -> None:
        pair = Pair(Vec(10, 30), spread=4, length=3, rest=0.5, up=-0.4, swing=20, fall=10)
        left, right = pair.flippers()
        assert (left.pivot, right.pivot) == (Vec(6, 30), Vec(14, 30))
        assert left.tip.x - 6 == pytest.approx(14 - right.tip.x)
        assert left.tip.y == right.tip.y == pytest.approx(30 + 3 * math.sin(0.5))
        assert (left.up, left.swing, left.fall, left.radius) == (-0.4, 20, 10, 0.35)
        assert pair.flippers()[0] is not left  # a new pair for each game

    def test_every_part_is_solid_and_can_be_told_from_the_rest(self) -> None:
        sling = Sling(Vec(2, 20), Vec(2, 25), Vec(4, 27))
        table = Table(
            20,
            36,
            walls=(Wall(Vec(0, 0), Vec(20, 0)),),
            plunger=Plunger(18, 20, 34),
            pairs=(),
            bumpers=(Bumper(Vec(5, 5), 1), Bumper(Vec(9, 5), 2)),
            slings=(sling, sling.mirrored(10)),
            banks=(Bank.column(0, (10, 12), 0.5, 1.5, bounce=0.6), Bank((Box(8, 1, 9, 2),))),
            gates=(Gate(Vec(18, 9), Vec(20, 8)),),
        )
        solids = {solid.tag: solid for solid in table.solids}
        assert solids["bumper 1"] == Post(Vec(9, 5), 2, "bumper 1")
        assert solids["sling 1"] == Wall(Vec(18, 20), Vec(16, 27), "sling 1")
        assert solids["target 0.1"] == Box(0, 12, 0.5, 13.5, "target 0.1", 0.6)
        assert solids["target 1.0"] == Box(8, 1, 9, 2, "target 1.0")
        assert "plunger" in solids
        assert "gate" not in solids
        assert len(table.solids) == 1 + 1 + 2 + 6 + 3
        assert table.target_tags["target 1.0"] == (1, 0)


if __name__ == "__main__":
    unittest.main()
