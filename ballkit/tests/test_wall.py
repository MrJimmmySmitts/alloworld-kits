"""A wall of blocks: where they are, what a ball hits, breaking them, and what spreads."""

import unittest
from random import Random

from arcadekit.collide import Ball, Hit, Post, move
from arcadekit.vector import Vec
from ballkit.blocks import Block, Kind, Kinds
from ballkit.changing import Changes, WallRule
from ballkit.grid import WallGrid
from ballkit.maps import WallMap, read
from ballkit.spreading import Creeps, RunsOn
from ballkit.wall import Struck, Wall

STONE = Kind("s", "Stone", points=2)
HARD = Kind("h", "Hard", health=3)
STEEL = Kind("#", "Steel", health=None)
MUD = Kind("m", "Mud", optional=True)
CRACK = Kind("x", "Crack", optional=True)
MOSS = Kind("o", "Moss", optional=True)
KINDS = Kinds((STONE, HARD, STEEL, MUD, CRACK, MOSS))
GRID = WallGrid(6, 5, width=2.0, height=1.0, left=1.0, top=4.0)


def wall(*rows: str, rules: tuple[WallRule[Kind], ...] = (), seed: int = 1) -> Wall[Kind]:
    return Wall(GRID, read(WallMap("A test", rows), KINDS, GRID), Random(seed), rules)


def rows_of(standing: Wall[Kind]) -> list[str]:
    """Return ``standing`` as a map again, short rows and all."""
    rows = [[" "] * GRID.columns for _ in range(GRID.rows)]
    for (column, row), block in standing.blocks.items():
        rows[row][column] = block.kind.mark
    return ["".join(row).rstrip() for row in rows if "".join(row).strip()]


class GridTests(unittest.TestCase):
    def test_a_place_and_its_box(self) -> None:
        box = GRID.box((2, 3))
        self.assertEqual((box.left, box.top, box.right, box.bottom), (5, 7, 7, 8))
        self.assertEqual(GRID.at(box.centre), (2, 3))
        self.assertEqual(GRID.at(Vec(0.5, 3.5)), (-1, -1), "off the wall")

    def test_whats_near_reaches_every_way(self) -> None:
        near = set(GRID.near(Vec(6, 6.5), 0.4))
        self.assertEqual(near, {(2, 2)})
        self.assertEqual(set(GRID.near(Vec(6, 6.5), 0.6)), {(2, 1), (2, 2), (2, 3)})
        self.assertEqual(
            set(GRID.near(Vec(6, 6.5), 1.1)), {(c, r) for c in (1, 2, 3) for r in (1, 2, 3)}
        )


class BlockTests(unittest.TestCase):
    def test_a_block_breaks_when_its_health_is_gone(self) -> None:
        block = Block(HARD)
        self.assertEqual([block.harm(1), block.harm(0), block.harm(1)], [False, False, True])
        self.assertTrue(Block(HARD).harm(5))
        self.assertFalse(Block(HARD, 2).harm(1), "one may stand harmed already")
        self.assertTrue(Block(HARD, 1).harm(1))

    def test_one_with_no_health_never_breaks(self) -> None:
        self.assertFalse(Block(STEEL).harm(99))
        self.assertEqual((STEEL.breakable, STEEL.needed), (False, False))
        self.assertEqual((MUD.breakable, MUD.needed), (True, False))
        self.assertEqual((STONE.breakable, STONE.needed), (True, True))

    def test_kinds_are_found_by_their_marks(self) -> None:
        self.assertIs(KINDS.marked("h"), HARD)
        self.assertIsNone(KINDS.marked("?"))
        self.assertEqual((len(KINDS), next(iter(KINDS))), (6, STONE))

    def test_a_mark_is_one_character_and_one_kinds(self) -> None:
        for mark in ("", " ", "st", "s"):
            with self.subTest(mark), self.assertRaises(ValueError):
                Kinds((STONE, Kind(mark, "Other")))


class MapTests(unittest.TestCase):
    def test_a_map_is_read_by_its_marks(self) -> None:
        blocks = read(WallMap("A", ("s h", "", " #")), KINDS, GRID)
        kinds = {cell: block.kind for cell, block in blocks.items()}
        self.assertEqual(kinds, {(0, 0): STONE, (2, 0): HARD, (1, 2): STEEL})
        self.assertEqual(blocks[2, 0].health, 3)

    def test_a_wrong_one_is_refused_by_name(self) -> None:
        for rows, why in (
            (("s",) * 6, "6 rows"), (("s", "s" * 7), "row 1"), (("s?",), "'?'"),
            (("m#",), "break"), ((), "break"),
        ):  # fmt: skip
            with self.subTest(why), self.assertRaisesRegex(ValueError, "Gate: ") as caught:
                read(WallMap("Gate", rows), KINDS, GRID)
            self.assertIn(why, str(caught.exception))

    def test_a_full_one_fits(self) -> None:
        self.assertEqual(len(read(WallMap("A", ("ssssss",) * 5), KINDS, GRID)), 30)


class BreakingTests(unittest.TestCase):
    def test_a_ball_hits_the_block_its_against(self) -> None:
        standing = wall("ss", " h")
        ball = Ball(Vec(4.0, 6.4), Vec(0, -0.2), 0.3)
        self.assertEqual(standing.solids(ball), (GRID.box((1, 1)),), "only those near")
        hits = move(ball, standing.solids(ball))
        self.assertEqual([standing.hit(hit) for hit in hits], [(1, 1)])

    def test_nothing_else_is_a_block(self) -> None:
        standing = wall("s")
        self.assertIsNone(standing.hit(Hit(Post(Vec(2, 4.5), 1), Vec(), 0)))
        other = GRID.box((0, 0))
        self.assertIsNone(standing.hit(Hit(type(other)(1, 4, 3, 5, "bat"), Vec(), 0)))
        standing.strike((0, 0))
        self.assertIsNone(standing.hit(Hit(other, Vec(), 0)), "it's gone")

    def test_a_strike_says_what_it_did(self) -> None:
        standing = wall("sh#m")
        self.assertEqual(standing.strike((0, 0)), Struck(STONE, broke=True))
        self.assertIsNone(standing.strike((0, 0)), "it's gone")
        self.assertIsNone(standing.strike((2, 0)), "it never breaks")
        self.assertEqual(standing.strike((1, 0), 2), Struck(HARD, broke=False))
        self.assertFalse(standing.cleared)
        self.assertEqual(standing.strike((1, 0)), Struck(HARD, broke=True))
        self.assertTrue(standing.cleared, "mud and steel may be left")
        self.assertEqual(rows_of(standing), ["  #m"])


class ChangingTests(unittest.TestCase):
    CLEAN = Changes(STONE, {MUD: HARD, MOSS: HARD})

    def test_one_broken_changes_those_beside_it_and_no_further(self) -> None:
        standing = wall("mmmm", "msom", "mxmm", rules=(self.CLEAN,))
        standing.strike((1, 1))
        self.assertEqual(rows_of(standing), ["mhmm", "h hm", "mxmm"], "not the crack")
        self.assertEqual(standing.blocks[1, 0], Block(HARD, 3), "and whole")

    def test_a_strike_that_doesnt_break_it_or_breaks_another_changes_nothing(self) -> None:
        standing = wall("mhm", "ss", rules=(Changes(HARD, {MUD: STONE}),))
        for _ in range(2):
            standing.strike((1, 0))
        standing.strike((0, 1))
        standing.strike((1, 1))
        self.assertEqual(rows_of(standing), ["mhm"])
        standing.strike((1, 0))
        self.assertEqual(rows_of(standing), ["s s"])

    def test_at_the_edge_there_is_nothing_to_change(self) -> None:
        standing = wall("s", rules=(self.CLEAN,))
        standing.strike((0, 0))
        self.assertEqual(standing.blocks, {})

    def test_what_was_spreading_stops_and_what_it_becomes_is_spread_into(self) -> None:
        standing = wall("oso", "  s", rules=(self.CLEAN, Creeps(MOSS, 0)))
        standing.strike((1, 0))
        self.assertEqual((rows_of(standing), standing.going), (["h h", "  s"], {}))
        near = wall("mso", " so", rules=(self.CLEAN, Creeps(MOSS, 0)))
        near.strike((1, 0))
        self.assertEqual(rows_of(near), ["h h", " so"])
        self.assertIn(near.going[2, 1], {(1, 1), (2, 0)}, "the one left goes on")

    def test_it_chooses_no_way_to_spread(self) -> None:
        standing = wall("ssss", rules=(self.CLEAN,))
        self.assertEqual(standing.going, {})


class SpreadingTests(unittest.TestCase):
    def test_a_crack_runs_on_where_it_said_when_its_broken(self) -> None:
        for seed in range(8):
            standing = wall("sss", "sxs", "sss", rules=(RunsOn(CRACK),), seed=seed)
            (target,) = standing.next_for((CRACK,))
            self.assertIn(target, {(1, 0), (0, 1), (2, 1), (1, 2)}, "beside it")
            standing.strike((1, 1))
            self.assertEqual({c for c, b in standing.blocks.items() if b.kind == CRACK}, {target})
            self.assertEqual(len(standing.blocks), 8)

    def test_every_way_is_gone(self) -> None:
        ways: set[tuple[int, int]] = set()
        for seed in range(40):
            standing = wall("sss", "sxs", "sss", rules=(RunsOn(CRACK),), seed=seed)
            ways.update(standing.going.values())
        self.assertEqual(ways, {(1, 0), (0, 1), (2, 1), (1, 2)})

    def test_breaking_another_kind_sets_nothing_off(self) -> None:
        standing = wall("oxs", "sss", rules=(RunsOn(CRACK),))
        standing.strike((0, 0))
        self.assertEqual(rows_of(standing), [" xs", "sss"])
        both = wall("os", "", "xs", rules=(RunsOn(CRACK), Creeps(MOSS, 1)))
        both.strike((0, 0))
        self.assertEqual(rows_of(both), [" s", "xs"], "moss was going somewhere, and isn't")

    def test_moss_creeps_all_at_once_when_its_time(self) -> None:
        standing = wall("os so", rules=(Creeps(MOSS, 0.5),))
        for _ in range(59):
            standing.passed()
        self.assertEqual(rows_of(standing), ["os so"])
        standing.passed()
        self.assertEqual(rows_of(standing), ["oo oo"])

    def test_it_waits_as_long_again(self) -> None:
        standing = wall("oss", rules=(Creeps(MOSS, 0.5),))
        for _ in range(119):
            standing.passed()
        self.assertEqual(rows_of(standing), ["oos"])
        standing.passed()
        self.assertEqual(rows_of(standing), ["ooo"], "from the one it turned")

    def test_only_what_must_be_broken_is_turned(self) -> None:
        standing = wall("mx#", " o", "    s", rules=(RunsOn(CRACK), Creeps(MOSS, 0)))
        self.assertEqual(standing.going, {})
        standing.passed()
        standing.strike((1, 0))
        self.assertEqual(rows_of(standing), ["m #", " o", "    s"])

    def test_what_it_turns_is_whole(self) -> None:
        tough = Kind("t", "Tough", health=2, optional=True)
        standing = Wall(
            GRID, {(0, 0): Block(tough), (1, 0): Block(HARD, 1)}, Random(1), (Creeps(tough, 0),)
        )
        standing.passed()
        self.assertEqual(standing.blocks[1, 0], Block(tough, 2))

    def test_a_choice_stands_until_it_cant(self) -> None:
        standing = wall("ssssss", "ssxsss", "ssssss", rules=(RunsOn(CRACK),), seed=3)
        going = dict(standing.going)
        for row in range(3):
            for column in (0, 4, 5):
                standing.strike((column, row))
                self.assertEqual(standing.going, going, "nothing to do with it")
        (target,) = going.values()
        for _ in range(3):
            standing.strike(target)
            self.assertNotIn(target, standing.going.values())
            self.assertEqual(len(standing.going), 1)
            (target,) = standing.going.values()
        standing.strike(target)
        self.assertEqual(standing.going, {}, "nowhere left")

    def test_the_order_the_blocks_came_in_changes_nothing(self) -> None:
        there = read(WallMap("A", ("ssxsss", "sxssxs", "sssxss")), KINDS, GRID)
        for seed in range(10):
            ways = []
            for blocks in (there, dict(reversed(there.items()))):
                standing = Wall(GRID, dict(blocks), Random(seed), (RunsOn(CRACK),))
                ways.append(standing.going)
                shown = standing.next_for((CRACK,))
                self.assertEqual(shown, sorted(standing.going.values()))
            self.assertEqual(ways[0], ways[1])

    def test_a_game_can_turn_a_block_itself(self) -> None:
        standing = wall("sm#")
        for cell in ((0, 0), (1, 0), (2, 0), (3, 0), None):
            standing.turn(cell, CRACK)
        self.assertEqual(rows_of(standing), ["xm#"], "only what must be broken")

    def test_only_the_kinds_asked_for_are_shown(self) -> None:
        standing = wall("os  xs", rules=(RunsOn(CRACK), Creeps(MOSS, 1)))
        self.assertEqual(standing.next_for((MOSS,)), [(1, 0)])
        self.assertEqual(standing.next_for((CRACK,)), [(5, 0)])
        self.assertEqual(standing.next_for((MOSS, CRACK)), [(1, 0), (5, 0)])
        self.assertEqual(standing.next_for(()), [])


if __name__ == "__main__":
    unittest.main()
