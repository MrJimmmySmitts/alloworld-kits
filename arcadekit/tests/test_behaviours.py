"""Enemy movement: wandering, pacing, patrolling, chasing, fleeing, and hunting by sight."""

from __future__ import annotations

import random
import unittest
from itertools import pairwise

from arcadekit.behaviours import (
    Behaviour,
    Chase,
    Flee,
    Hunter,
    Mood,
    Pace,
    Patrol,
    Senses,
    Turn,
    Wander,
    World,
    velocity,
)
from arcadekit.core import steps
from arcadekit.element import Element
from arcadekit.loot import Pickup
from arcadekit.paths import Grid, cell_of
from arcadekit.vector import Vec

SPEED = 0.05  # units a step


def grid(*rows: str) -> Grid:
    blocked = {(x, y) for y, row in enumerate(rows) for x, mark in enumerate(row) if mark == "#"}
    return Grid.of(len(rows[0]), len(rows), blocked)


ROOM = grid(
    "#########",
    "#.......#",
    "#.#####.#",
    "#.......#",
    "#########",
)


def walk(
    behaviour: Behaviour,
    here: Vec,
    room: Grid = ROOM,
    target: Vec | None = None,
    count: int = 400,
    seed: int = 1,
) -> list[Vec]:
    """Follow ``behaviour`` for ``count`` steps; return where it was each step."""
    world = World(room, target, random.Random(seed))
    trail = []
    for _ in range(count):
        here = here + velocity(here, behaviour.aim(here, world), SPEED)
        trail.append(here)
    return trail


class Hop(Behaviour[tuple[int, int], int]):
    """On squares: along to the one it's told of, and there it stays."""

    def aim(self, here: tuple[int, int], world: int) -> tuple[int, int] | None:
        return (here[0] + 1, here[1]) if here[0] < world else None


class SquareTests(unittest.TestCase):
    def test_a_game_on_squares_has_behaviours_that_answer_in_squares(self) -> None:
        hop = Hop()
        self.assertIsInstance(hop, Behaviour)
        self.assertEqual(hop.aim((2, 5), 3), (3, 5))
        self.assertIsNone(hop.aim((3, 5), 3))


class VelocityTests(unittest.TestCase):
    def test_it_never_overshoots(self) -> None:
        self.assertEqual(velocity(Vec(0, 0), Vec(3, 4), 1.0), Vec(0.6, 0.8))
        self.assertEqual(velocity(Vec(0, 0), Vec(0.1, 0), 1.0), Vec(0.1, 0))
        self.assertEqual(velocity(Vec(1, 1), None, 1.0), Vec())
        self.assertEqual(velocity(Vec(1, 1), Vec(1, 1), 1.0), Vec())


def open_all_along(room: Grid, trail: list[Vec]) -> bool:
    return all(room.open(cell_of(spot)) for spot in trail)


class WanderTests(unittest.TestCase):
    def test_it_roams_the_open_cells_and_replays_the_same(self) -> None:
        trail = walk(Wander(), Vec(1.5, 1.5), count=3000)
        self.assertTrue(open_all_along(ROOM, trail))
        self.assertGreater(len({cell_of(spot) for spot in trail}), 8, "it gets about")
        self.assertEqual(trail, walk(Wander(), Vec(1.5, 1.5), count=3000), "seeded")
        hall = grid("#####", "#...#", "#...#", "#...#", "#####")
        one, two = (walk(Wander(), Vec(2.5, 2.5), room=hall, seed=n) for n in (1, 2))
        self.assertTrue(open_all_along(hall, one))
        self.assertNotEqual(one, two, "another seed, another way")

    def test_in_a_dead_end_it_doubles_back(self) -> None:
        dead_end = grid("###", "#.#", "#.#", "###")
        trail = walk(Wander(), Vec(1.5, 2.5), room=dead_end, count=300)
        self.assertEqual({cell_of(spot) for spot in trail}, {(1, 1), (1, 2)})

    def test_boxed_in_it_stands(self) -> None:
        self.assertIsNone(
            Wander().aim(Vec(1.5, 1.5), World(grid("###", "#.#", "###"), None, random.Random(1)))
        )

    def test_it_rests_now_and_then(self) -> None:
        trail = walk(Wander(rest=0.5, rest_chance=1.0), Vec(1.5, 1.5), count=200)
        still = sum(1 for a, b in pairwise(trail) if a == b)
        self.assertGreaterEqual(still, steps(0.5) - 1)

    def test_knocked_off_its_way_it_picks_again(self) -> None:
        wander = Wander()
        world = World(ROOM, None, random.Random(1))
        wander.aim(Vec(1.5, 1.5), world)
        spot = wander.aim(Vec(7.5, 3.5), world)  # knocked far across the room
        assert spot is not None
        self.assertLessEqual((spot - Vec(7.5, 3.5)).length, 1.5, "a cell beside where it is")


class PaceTests(unittest.TestCase):
    def test_it_turns_back_at_a_wall(self) -> None:
        trail = walk(Pace((1, 0)), Vec(1.5, 1.5), count=600)
        xs = [spot.x for spot in trail]
        self.assertAlmostEqual(max(xs), 7.5)
        self.assertLess(xs[-1], 7.5, "on its way back")
        self.assertTrue(all(spot.y == 1.5 for spot in trail))

    def test_turning_right_it_follows_the_walls_round(self) -> None:
        trail = walk(Pace((1, 0), Turn.RIGHT), Vec(1.5, 1.5), count=2000)
        self.assertTrue(open_all_along(ROOM, trail))
        self.assertIn((7, 3), {cell_of(spot) for spot in trail}, "round the corner and down")
        self.assertIn((1, 3), {cell_of(spot) for spot in trail}, "and all the way round")

    def test_boxed_in_it_stands(self) -> None:
        self.assertIsNone(
            Pace().aim(Vec(1.5, 1.5), World(grid("###", "#.#", "###"), None, random.Random(1)))
        )


class PatrolTests(unittest.TestCase):
    def test_it_loops_its_route_round_the_walls(self) -> None:
        route = [Vec(1.5, 1.5), Vec(7.5, 3.5)]
        trail = walk(Patrol(route), Vec(1.5, 1.5), count=1200)
        self.assertTrue(open_all_along(ROOM, trail))
        near = [min((spot - stop).length for spot in trail) for stop in route]
        self.assertTrue(all(gap < 0.06 for gap in near), near)

    def test_back_and_forth(self) -> None:
        patrol = Patrol([Vec(1.5, 1.5), Vec(3.5, 1.5), Vec(5.5, 1.5)], loop=False)
        world = World(ROOM, None, random.Random(1))
        visits = []
        here = Vec(1.5, 1.5)
        for _ in range(2000):
            before = patrol.next
            here = here + velocity(here, patrol.aim(here, world), SPEED)
            if patrol.next != before:
                visits.append(patrol.next)
        self.assertEqual(visits[:6], [1, 2, 1, 0, 1, 2])

    def test_an_empty_or_unreachable_route_stands(self) -> None:
        world = World(ROOM, None, random.Random(1))
        self.assertIsNone(Patrol([]).aim(Vec(1.5, 1.5), world))
        self.assertIsNone(Patrol([Vec(3.5, 2.5)]).aim(Vec(1.5, 1.5), world), "into a wall")
        one = Patrol([Vec(1.5, 1.5)], loop=False)
        self.assertEqual(one.aim(Vec(1.5, 1.5), world), Vec(1.5, 1.5))


class SteerTests(unittest.TestCase):
    def test_it_steers_any_entity_at_its_speed_and_never_past_the_spot(self) -> None:
        world = World(ROOM, Vec(3.5, 1.5), random.Random(1))
        gem = Pickup(Vec(1.5, 1.5), "gem")
        self.assertEqual(Chase().steer(gem, world, 0.5), Vec(0.5, 0))
        self.assertEqual(Chase().steer(gem, world, 9.0), Vec(1.0, 0), "the next cell")

    def test_a_behaviour_is_an_element_and_must_say_where_to_go(self) -> None:
        self.assertIsInstance(Wander(), Element)
        with self.assertRaises(TypeError):
            Behaviour()  # type: ignore[abstract]  # that's the point


class ChaseFleeTests(unittest.TestCase):
    def test_a_chase_told_to_keep_off_stands_once_it_s_near_enough(self) -> None:
        target = Vec(7.5, 1.5)
        end = walk(Chase(keep=2.0), Vec(1.5, 1.5), target=target)[-1]
        self.assertAlmostEqual((target - end).length, 2.0, delta=SPEED)

    def test_it_chases_round_the_walls_to_the_target(self) -> None:
        target = Vec(1.5, 3.5)
        trail = walk(Chase(), Vec(1.6, 1.5), target=target, count=400)
        self.assertTrue(open_all_along(ROOM, trail))
        self.assertLess((trail[-1] - target).length, 0.01)
        self.assertIsNone(Chase().aim(Vec(1.5, 1.5), World(ROOM, None, random.Random(1))))

    def test_it_flees_to_the_far_end(self) -> None:
        trail = walk(Flee(), Vec(2.5, 1.5), target=Vec(1.5, 1.5), count=1500)
        self.assertTrue(open_all_along(ROOM, trail))
        self.assertEqual(cell_of(trail[-1]), (7, 3), "the farthest cell round the loop")
        self.assertIsNone(Flee().aim(Vec(1.5, 1.5), World(ROOM, None, random.Random(1))))


class HunterTests(unittest.TestCase):
    HALL = grid(
        "##########",
        "#........#",
        "####.#####",
        "#........#",
        "##########",
    )

    def test_it_notices_by_sight_and_range(self) -> None:
        senses = Senses(sight=4)
        here = Vec(1.5, 1.5)
        self.assertTrue(senses.notice(here, Vec(4.5, 1.5), self.HALL))
        self.assertFalse(senses.notice(here, Vec(7.5, 1.5), self.HALL), "too far")
        self.assertFalse(senses.notice(here, Vec(1.5, 3.5), self.HALL), "behind a wall")
        self.assertTrue(Senses(4, through_walls=True).notice(here, Vec(1.5, 3.5), self.HALL))
        self.assertFalse(senses.notice(here, None, self.HALL))

    def test_idle_then_hunting_then_searching_then_idle(self) -> None:
        hunter = Hunter(Pace((1, 0)), Senses(sight=3, memory=1.0))
        rng = random.Random(1)
        here = Vec(8.5, 1.5)
        hunter.aim(here, World(self.HALL, Vec(1.5, 3.5), rng))
        self.assertIs(hunter.mood, Mood.IDLE)
        seen = Vec(6.5, 1.5)
        hunter.aim(here, World(self.HALL, seen, rng))
        self.assertIs(hunter.mood, Mood.HUNTING)
        hidden = Vec(1.5, 3.5)
        for _ in range(steps(0.2)):
            here = here + velocity(here, hunter.aim(here, World(self.HALL, hidden, rng)), SPEED)
        self.assertIs(hunter.mood, Mood.SEARCHING)
        self.assertLess(here.x, 8.5, "towards where it was last seen")
        for _ in range(steps(1.0)):
            here = here + velocity(here, hunter.aim(here, World(self.HALL, hidden, rng)), SPEED)
        self.assertIs(hunter.mood, Mood.IDLE)
        self.assertIsNone(hunter.last_seen)

    def test_it_keeps_its_distance(self) -> None:
        hunter = Hunter(Wander(), Senses(sight=6), keep=3.0)
        trail = walk(hunter, Vec(8.5, 1.5), room=self.HALL, target=Vec(2.5, 1.5), count=300)
        self.assertAlmostEqual((trail[-1] - Vec(2.5, 1.5)).length, 3.0, delta=SPEED)

    def test_it_backs_off_from_a_target_too_close_and_holds_once_far_enough(self) -> None:
        hunter = Hunter(Wander(), Senses(sight=8), keep=4.0, back_off=3.0)
        trail = walk(hunter, Vec(3.5, 1.5), room=self.HALL, target=Vec(2.5, 1.5), count=300)
        self.assertGreater(trail[10].x, 3.5, "away from it")
        self.assertGreaterEqual((trail[-1] - Vec(2.5, 1.5)).length, 3.0 - SPEED)
        self.assertEqual(hunter.mood, Mood.HUNTING)
        self.assertEqual(trail[-1], trail[-2], "far enough: it holds")


if __name__ == "__main__":
    unittest.main()
