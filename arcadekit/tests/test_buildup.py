"""Something that builds up, level by level, until it's let go."""

import unittest

from arcadekit.buildup import Buildup


def built(steps: int, vents: int = 0) -> Buildup:
    heat = Buildup(0.5, 3, vents=vents)
    for _ in range(steps):
        heat.step()
    return heat


class BuildupTests(unittest.TestCase):
    def test_it_rises_a_level_each_wait_to_its_most(self) -> None:
        levels = [built(steps).level for steps in (0, 59, 60, 119, 120, 180, 900)]
        self.assertEqual(levels, [0, 0, 1, 1, 2, 3, 3])

    def test_its_share_is_how_far_it_is(self) -> None:
        self.assertEqual(
            [built(steps).share for steps in (0, 45, 90, 180, 999)], [0, 0.25, 0.5, 1, 1]
        )
        self.assertEqual(Buildup(1, 0).share, 1, "nowhere to go")

    def test_let_go_it_starts_again(self) -> None:
        heat = built(130)
        heat.clear()
        self.assertEqual((heat.level, heat.share), (0, 0))
        for _ in range(60):
            heat.step()
        self.assertEqual(heat.level, 1)

    def test_it_can_be_let_off_early_so_many_times(self) -> None:
        heat = built(130, vents=1)
        self.assertTrue(heat.vent())
        self.assertEqual((heat.level, heat.held, heat.vents), (0, 0, 0))
        for _ in range(60):
            heat.step()
        self.assertFalse(heat.vent(), "none left")
        self.assertEqual(heat.level, 1)

    def test_none_is_wasted_before_its_risen(self) -> None:
        heat = built(59, vents=1)
        self.assertFalse(heat.vent())
        self.assertEqual((heat.vents, heat.held), (1, 59))

    def test_no_wait_is_a_step_a_level(self) -> None:
        heat = Buildup(0, 2)
        heat.step()
        self.assertEqual(heat.level, 1)


if __name__ == "__main__":
    unittest.main()
