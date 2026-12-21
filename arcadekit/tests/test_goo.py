from __future__ import annotations

import math
import unittest

from arcadekit.goo import CONTACT, Goo, Jar, World, disc

R = 4.3


def furthest(jar: Jar, ident: int) -> float:
    cx, cy = jar.centre(ident)
    return max(math.hypot(jar.x[i] - cx, jar.y[i] - cy) for i in jar.blobs[ident].members)


def run(jar: Jar, steps: int) -> None:
    for _ in range(steps):
        jar.step()


def four() -> Jar:
    jar = Jar(R)
    for n in range(4):
        jar.pour(f"k{n}", R - 2.1 + n * 1.4, R * 1.6)
    return jar


class GooTests(unittest.TestCase):
    def test_a_disc_is_even_and_round(self) -> None:
        places = disc(36)
        self.assertEqual(len(places), 36)
        self.assertAlmostEqual(sum(p[0] for p in places) / 36, 0, delta=0.03)
        self.assertLess(max(math.hypot(*p) for p in places), 0.75)

    def test_it_settles_in_the_jar(self) -> None:
        jar = four()
        run(jar, 800)
        inside = (math.hypot(x - R, y - R) <= R for x, y in zip(jar.x, jar.y, strict=True))
        self.assertTrue(all(inside))
        self.assertLess(max(math.hypot(a, b) for a, b in zip(jar.vx, jar.vy, strict=True)), 0.05)
        self.assertGreater(min(jar.y), R, "resting in the bottom half")

    def test_goo_lying_still_stays_still(self) -> None:
        jar = Jar(3.2, World(drag=0.02), per_unit=24)
        calm = Goo(firmness=0.12, gloop=0.2, bounce=0.45)
        firm = Goo(weight=1.2, firmness=0.2, gloop=0.3, bounce=0.25, grip=0.2)
        jar.pour("a", 2.0, 1.0, calm)
        jar.pour("b", 4.4, 1.0, firm)
        for _ in range(5 * 120):
            jar.step()
        before = list(zip(jar.x, jar.y, strict=True))
        for _ in range(120):
            jar.step()
        moved = max(
            math.dist(p, q) for p, q in zip(before, zip(jar.x, jar.y, strict=True), strict=True)
        )
        self.assertLess(
            moved, 0.02, "resting on the wall and each other, they don't buzz or creep"
        )

    def test_drag_settles_a_shove_sooner(self) -> None:
        def still_after(world: World) -> int:
            jar = Jar(3.2, world, per_unit=24)
            blob = jar.pour("a", 3.2, 2.0, Goo(firmness=0.12, gloop=0.2, bounce=0.45))
            for step in range(8 * 120):
                if step < 6:
                    jar.shove = (0.15, 0.0)
                jar.step()
                speed = max(math.hypot(jar.vx[i], jar.vy[i]) for i in blob.members)
                if step > 6 and speed < 0.01:
                    return step
            return 8 * 120

        self.assertLess(still_after(World(drag=0.02)), still_after(World()))

    def test_a_blob_never_splits_however_hard_it_is_dragged(self) -> None:
        jar = four()
        run(jar, 120)
        blob = jar.blobs[0]
        jar.grabbed = 0
        for k in range(240):  # yanked about the jar, fast
            jar.grab = ((1, 1), (7, 2), (2, 7), (7, 7))[k // 20 % 4]
            jar.step()
            self.assertLess(furthest(jar, 0), blob.radius * 4)
        jar.grabbed = jar.grab = None
        run(jar, 360)
        self.assertLess(furthest(jar, 0), blob.radius * 1.5, "a ball again once let go")

    def test_blobs_dont_pass_through_each_other(self) -> None:
        jar = four()
        run(jar, 400)
        a, b = jar.blobs[1].members, jar.blobs[2].members
        nearest = min(math.hypot(jar.x[i] - jar.x[j], jar.y[i] - jar.y[j]) for i in a for j in b)
        self.assertGreater(nearest, CONTACT * 0.7)

    def test_bouncier_goo_bounces_higher(self) -> None:
        def peak(goo: Goo) -> float:
            jar = Jar(R)
            jar.pour("a", R, 1.5, goo)
            highest, landed = 9.0, False
            for _ in range(500):
                jar.step()
                cy = jar.centre(0)[1]
                if not landed and jar.vy[0] < 0:
                    landed = True
                if landed:
                    highest = min(highest, cy)
            return highest

        lively, dead = peak(Goo(bounce=0.9, firmness=0.5, gloop=0)), peak(Goo(bounce=0, gloop=0.3))
        self.assertLess(lively, dead - 1, "rebounds further up (smaller y)")

    def test_merging_draws_two_into_one_ball(self) -> None:
        jar = four()
        run(jar, 200)
        merged = jar.merge(0, 2)
        self.assertEqual(merged.kinds, ("k0", "k2"))
        self.assertEqual(merged.units, 2)
        self.assertEqual(sorted(jar.blobs), [0, 1, 3])
        self.assertEqual({jar.owner[i] for i in merged.members}, {0})
        run(jar, 480)
        self.assertLess(furthest(jar, 0), merged.radius * 1.4, "one ball, not a peanut")

    def test_a_merge_may_keep_one_ball_s_worth(self) -> None:
        jar = four()
        run(jar, 200)
        size = len(jar.blobs[0].members)
        merged = jar.merge(0, 2, keep=size)
        self.assertEqual((merged.units, merged.kinds), (2, ("k0", "k2")))
        self.assertEqual(len(merged.members), size)
        self.assertEqual(jar.count, 3 * jar.per_unit, "the rest let go")
        self.assertEqual(sum(len(blob.members) for blob in jar.blobs.values()), jar.count)
        for blob in jar.blobs.values():
            self.assertEqual({jar.owner[i] for i in blob.members}, {blob.ident})
        run(jar, 480)
        self.assertAlmostEqual(merged.radius, jar.blobs[1].radius)
        self.assertLess(furthest(jar, 0), merged.radius * 1.4, "one ball")
        again = jar.merge(0, 1, keep=size * 5)
        self.assertEqual(len(again.members), 2 * size, "keeping more than it has keeps it all")

    def test_merged_goo_is_mixed_by_units(self) -> None:
        jar = Jar(R)
        jar.pour("a", 3, 6, Goo(weight=1.0), units=2)
        jar.pour("b", 5, 6, Goo(weight=4.0))
        self.assertAlmostEqual(jar.merge(0, 1).goo.weight, 2.0)

    def test_merging_needs_two_blobs(self) -> None:
        jar = four()
        with self.assertRaises(ValueError):
            jar.merge(1, 1)
        with self.assertRaises(KeyError):
            jar.merge(1, 9)

    def test_removing_a_blob_keeps_the_rest_whole(self) -> None:
        jar = four()
        run(jar, 100)
        before = {i: jar.centre(i) for i in (0, 2, 3)}
        jar.grabbed = 1
        gone = jar.remove(1)
        self.assertEqual(gone.kinds, ("k1",))
        self.assertIsNone(jar.grabbed)
        self.assertEqual(jar.count, 3 * jar.per_unit)
        for ident, (cx, cy) in before.items():
            self.assertLessEqual(set(jar.blobs[ident].members), set(range(jar.count)))
            self.assertAlmostEqual(jar.centre(ident)[0], cx)
            self.assertAlmostEqual(jar.centre(ident)[1], cy)
        run(jar, 50)

    def test_the_goo_sloshes_against_the_jar_speeding_up(self) -> None:
        jar = Jar(R, World(gravity=0))
        jar.pour("a", R, R)
        jar.shove = (0.05, 0)
        jar.step()
        self.assertGreater(jar.centre(0)[0], R)
        self.assertEqual(jar.shove, (0.0, 0.0))
        jar.world.slosh = 0
        jar.shove = (0.05, 0)
        jar.step()
        self.assertGreater(jar.vx[0], 0)

    def test_blob_at(self) -> None:
        jar = four()
        cx, cy = jar.centre(3)
        self.assertEqual(jar.blob_at(cx, cy, reach=1), 3)
        self.assertIsNone(jar.blob_at(R, 0.5))

    def test_a_pour_past_the_wall_is_brought_inside(self) -> None:
        jar = Jar(R)
        jar.pour("a", 0.2, 0.2)
        self.assertTrue(
            all(math.hypot(x - R, y - R) <= R for x, y in zip(jar.x, jar.y, strict=True))
        )


if __name__ == "__main__":
    unittest.main()
