from __future__ import annotations

import itertools
import random
import unittest

from arcadekit.core import steps
from arcadekit.projectiles import Launcher
from arcadekit.routines import Move, Phase, Routine, Stage, ring
from arcadekit.vector import Vec

FAN = Move("fan", windup=0.5, recover=0.25)
CHARGE = Move("charge", windup=1.0, recover=0.5, weight=2)
RING = Move("ring", windup=0.75)
PHASES = (Phase(1.0, (FAN, CHARGE), rest=1.0), Phase(0.5, (FAN, CHARGE, RING), rest=0.5))


def run(routine: Routine, rng: random.Random, share: float, count: int) -> list[tuple[int, str]]:
    made = []
    for step in range(count):
        move = routine.tick(rng, share)
        if move is not None:
            made.append((step, move.name))
    return made


class RoutineTests(unittest.TestCase):
    def test_rest_wind_up_make_recover(self) -> None:
        routine = Routine((Phase(1.0, (FAN,), rest=1.0),))
        rng = random.Random(1)
        self.assertIs(routine.stage, Stage.RESTING)
        made = run(routine, rng, 1.0, steps(1.0))
        self.assertEqual((made, routine.winding), ([], FAN), "rested; now winding up")
        self.assertAlmostEqual(routine.progress, 0.0, delta=0.01)
        made = run(routine, rng, 1.0, steps(0.5))
        self.assertEqual(made, [(steps(0.5) - 1, "fan")], "made as the wind-up ends")
        self.assertEqual((routine.stage, routine.winding), (Stage.RECOVERING, None))
        run(routine, rng, 1.0, steps(0.25))
        self.assertIs(routine.stage, Stage.RESTING)
        made = run(routine, rng, 1.0, steps(1.5))
        self.assertEqual([name for _, name in made], ["fan"], "the only move, again")

    def test_never_the_same_move_twice_running_and_by_weight(self) -> None:
        routine = Routine(PHASES)
        run(routine, random.Random(3), 1.0, steps(200))
        made = routine.made
        self.assertGreater(len(made), 50)
        self.assertTrue(all(a != b for a, b in itertools.pairwise(made)))
        self.assertNotIn("ring", made, "not till it's weakened")

    def test_harder_below_half(self) -> None:
        routine = Routine(PHASES)
        rng = random.Random(5)
        self.assertEqual(routine.phase(1.0), PHASES[0])
        self.assertEqual((routine.phase(0.5), routine.phase(0.1)), (PHASES[1], PHASES[1]))
        run(routine, rng, 0.4, steps(100))
        self.assertIn("ring", routine.made)
        first = Routine(PHASES)
        self.assertLess(
            len(run(Routine(PHASES), random.Random(5), 1.0, steps(60))),
            len(run(first, random.Random(5), 0.4, steps(60))),
            "rests less",
        )

    def test_the_same_seed_the_same_moves(self) -> None:
        a, b = Routine(PHASES), Routine(PHASES)
        self.assertEqual(run(a, random.Random(9), 0.4, 5000), run(b, random.Random(9), 0.4, 5000))

    def test_bad_routines_and_phases(self) -> None:
        with self.assertRaises(ValueError):
            Routine(())
        with self.assertRaises(ValueError):
            Phase(1.0, ())
        with self.assertRaises(ValueError):
            Phase(1.0, (Move("x", 1.0, weight=0),))

    def test_a_ring_sends_shots_evenly_all_round(self) -> None:
        self.assertEqual((ring(1), ring(4)), (0.0, 270.0))
        shots = Launcher(5.0, count=8, spread=ring(8)).shots(Vec(), Vec(1, 0), "boss")
        ways = sorted(round(shot.way.x, 6) for shot in shots)
        self.assertEqual(len({(round(s.way.x, 3), round(s.way.y, 3)) for s in shots}), 8)
        self.assertAlmostEqual(sum(ways), 0.0, places=6)


if __name__ == "__main__":
    unittest.main()
