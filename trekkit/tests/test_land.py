"""Ground: maps read, areas made up from a recipe, landmarks, and a land that checks itself."""

import unittest
from collections import Counter
from dataclasses import replace
from random import Random
from typing import Any

import pytest

from arcadekit.goals import Amount
from arcadekit.paths import Cell
from trekkit.land import START, Land, Landmark, openable, ring_of
from trekkit.maps import Legend, Rows, joined, padded, read
from trekkit.pickups import Pickup
from trekkit.recipes import NONE, Cast, Clumps, Recipe, Scatter, made
from trekkit.things import Kind, Leaves, Thing
from trekkit.walks import Plod, Wander

SIZE = 10
BREAD = Pickup("a", "Bread", worth=1, grows=1)
ROCK = Kind("#", "Rock")
CRATE = Kind("c", "Crate", 2)
GATE = Kind("D", "Gate", locked=True)
CHEST = Kind("C", "Chest", locked=True, leaves=Leaves(BREAD))
KEY = Kind("k", "Key", solid=False, keys=1)
WOLF = Kind("w", "Wolf", 1, walk=Wander, every=6)
OX = Kind("e", "Ox", 3, walk=Plod, every=6)
LEGEND = Legend((ROCK, CRATE, GATE, CHEST, KEY, WOLF, OX), (BREAD,))
CAMP = padded(SIZE, "", "  a", "", "    S")
VAULT = padded(SIZE, "", " k", "  ####", "  #C D", "  ####", "", "      kw")
RECIPE = Recipe(
    Clumps(ROCK, Amount(2), extra=1),
    (Scatter(CRATE, extra=2), Cast(((WOLF, 1), (OX, 3)), Amount(2)), Scatter(BREAD)),
)
LAND = Land(SIZE, LEGEND, CAMP, RECIPE, (Landmark("The vault", 2, VAULT),), chance=0.3)


class Maps(unittest.TestCase):
    """Reading a map."""

    def test_it_reads_where_its_put(self) -> None:
        found = read(padded(SIZE, "#  w", " Sa"), SIZE, LEGEND, (20, -10))
        assert [(t.kind, t.cell) for t in found.things] == [(ROCK, (20, -10)), (WOLF, (23, -10))]
        assert (found.pickups, found.start) == ({(22, -9): BREAD}, (21, -9))
        assert read(padded(SIZE), SIZE, LEGEND).start is None

    def test_a_wrong_one_is_refused(self) -> None:
        for rows, why in (
            (("",) * 9, "9 rows"),
            (("",) * 11, "11 rows"),
            (padded(SIZE, " " * 11), "longer"),
            (padded(SIZE, "  ?"), r"'\?' at \(2, 0\)"),
            (padded(SIZE, "S", "S"), "2 starts"),
        ):
            with pytest.raises(ValueError, match=why):
                read(rows, SIZE, LEGEND)

    def test_each_mark_stands_for_one_thing(self) -> None:
        for mark, why in (
            ("a", "already"),
            ("S", "already"),
            (" ", "already"),
            ("ab", "one char"),
        ):
            with pytest.raises(ValueError, match=why):
                Legend((Kind(mark, "Odd"),), (BREAD,))
        with pytest.raises(ValueError, match="one char"):
            Legend((Kind("", "Odd"),))
        assert Legend((Kind("S", "Snail"),), start="@").kinds["S"].name == "Snail"

    def test_whats_cut_off_or_shut_at_the_edge_isnt_joined(self) -> None:
        ring = {(x, y) for x in range(2, 5) for y in range(2, 5)} - {(3, 3)}
        assert not joined(ring, SIZE)
        assert joined(ring - {(3, 2)}, SIZE)
        assert joined([(3, 3), (3, 3)], SIZE)
        for cell in ((0, 5), (9, 5), (5, 0), (5, 9)):
            assert not joined({cell}, SIZE)


def count(recipe: Recipe, ring: int, seeds: int = 80) -> list[Counter[str]]:
    """Return how many of each mark there are in areas made from ``recipe``."""
    maps = [made(recipe, SIZE, ring, Random(seed)) for seed in range(seeds)]
    return [Counter("".join(rows).replace(" ", "")) for rows in maps]


class Recipes(unittest.TestCase):
    """Areas made up by chance."""

    def test_clumps_leave_every_area_joined_to_its_neighbours(self) -> None:
        busy = Recipe(Clumps(ROCK, Amount(6), shortest=3, longest=6, bends=0.8))
        rocks = 0
        for seed in range(150):
            rows = made(busy, SIZE, 1, Random(seed))
            blocked = {t.cell for t in read(rows, SIZE, LEGEND).things}
            assert joined(blocked, SIZE), rows
            rocks += len(blocked)
        assert rocks > 150 * 8

    def test_clumps_never_overlap_and_lie_both_ways(self) -> None:
        many = Recipe(Clumps(ROCK, Amount(8), shortest=3, longest=3, bends=0))
        assert all(found["#"] % 3 == 0 for found in count(many, 1))
        one = Recipe(Clumps(ROCK, shortest=3, longest=3, bends=0))
        rows = ["".join(made(one, SIZE, 1, Random(seed))) for seed in range(30)]
        assert 5 < sum("###" in row for row in rows) < 25

    def test_a_clump_is_as_long_as_it_says_and_may_bend(self) -> None:
        straight = count(Recipe(Clumps(ROCK, shortest=2, longest=4, bends=0)), 1)
        assert {found["#"] for found in straight} == {2, 3, 4}
        bent = count(Recipe(Clumps(ROCK, shortest=4, longest=4, bends=1)), 1)
        assert {found["#"] for found in bent} <= {0, 5}
        assert {found["#"] for found in bent} >= {5}

    def test_how_many_goes_by_the_ring_and_by_chance(self) -> None:
        less = Recipe(holds=(Scatter(BREAD, Amount(3, -1, every=2)),))
        assert [count(less, ring, 1)[0]["a"] for ring in (1, 2, 3, 4, 9)] == [3, 2, 2, 1, 1]
        extra = Recipe(holds=(Scatter(CRATE, NONE, extra=2),))
        assert {found["c"] for found in count(extra, 1)} == {0, 1, 2}

    def test_what_comes_in_further_out_does(self) -> None:
        later = Recipe(holds=(Scatter(CRATE, first=3),))
        assert [count(later, ring, 1)[0]["c"] for ring in (1, 2, 3, 4)] == [0, 0, 1, 1]
        some = count(Recipe(holds=(Scatter(CRATE, chance=0.5),)), 1, 200)
        assert 70 < sum(found["c"] for found in some) < 130

    def test_a_cast_is_of_those_found_this_far_out_and_no_more_than_its_most(self) -> None:
        cast = Recipe(holds=(Cast(((WOLF, 1), (OX, 3)), Amount(2), extra=4, most=3),))
        near, far = count(cast, 2), count(cast, 3)
        assert not any(found["e"] for found in near)
        assert any(found["e"] for found in far)
        assert any(found["w"] for found in far)
        assert {found["e"] + found["w"] for found in far} == {2, 3}
        nobody = Recipe(holds=(Cast(((OX, 3),), Amount(2)),))
        assert not count(nobody, 1, 1)[0]

    def test_it_never_runs_out_of_room(self) -> None:
        full = Recipe(holds=(Scatter(CRATE, Amount(95)), Scatter(BREAD, Amount(20))))
        assert count(full, 1, 1)[0] == {"c": 95, "a": 5}

    def test_the_same_chance_makes_the_same_area(self) -> None:
        assert made(RECIPE, SIZE, 4, Random(3)) == made(RECIPE, SIZE, 4, Random(3))


class Lands(unittest.TestCase):
    """The land they make up."""

    def test_rings_count_out_from_the_start(self) -> None:
        assert [ring_of(place) for place in (START, (2, -3), (-4, 1))] == [0, 3, 4]

    def test_the_start_is_its_map_whatever_the_seed(self) -> None:
        for seed in range(5):
            area = LAND.area(seed, START)
            assert (area.start, area.things, area.pickups) == ((4, 3), {}, {(2, 1): BREAD})

    def test_an_area_repeats_from_its_seed_and_place(self) -> None:
        def seen(seed: int) -> list[tuple[str, Cell, object]]:
            things = LAND.area(seed, (3, -2)).things.values()
            return [(t.kind.name, t.cell, t.walk and t.walk.way) for t in things]

        assert seen(5) == seen(5)
        assert len({str(seen(seed)) for seed in range(8)}) == 8
        assert all(30 <= x < 40 and -20 <= y < -10 for _, (x, y), _ in seen(5))

    def test_creatures_set_off_every_way_but_at_the_start(self) -> None:
        ways = set()
        for x in range(1, 40):
            things = LAND.area(1, (x, 0)).things.values()
            ways |= {thing.walk.way for thing in things if thing.walk}
        assert len(ways) == 4
        land = replace(LAND, start=padded(SIZE, " wS"))
        starts = [land.area(seed, START).things[1, 0].walk for seed in range(9)]
        assert len({walk.way for walk in starts if walk}) == 1

    def test_landmarks_turn_up_as_often_as_said_from_their_ring(self) -> None:
        found = [LAND.landmark(7, (x, 5)) for x in range(-300, 300)]
        assert 0.24 < sum(mark is not None for mark in found) / 600 < 0.36
        near = [(1, y) for y in (-1, 0, 1)]
        for seed in range(60):
            assert not any(LAND.landmark(seed, place) for place in (*near, START))
        place = next((x, 5) for x in range(99) if LAND.landmark(7, (x, 5)))
        kinds = Counter(t.kind.mark for t in LAND.area(7, place).things.values())
        assert kinds == Counter("".join(VAULT).replace(" ", ""))
        always = replace(LAND, chance=1.0, landmarks=(Landmark("The vault", 0, VAULT),))
        assert always.landmark(1, START) is None, "the start is always itself"

    def test_any_landmark_found_this_far_out_may_be_it(self) -> None:
        marks = tuple(Landmark(str(first), first, VAULT) for first in (1, 2, 3))
        land = replace(LAND, landmarks=marks, chance=1.0)
        for ring, names in ((1, {"1"}), (2, {"1", "2"}), (3, {"1", "2", "3"})):
            found = {land.landmark(seed, (ring, 0)) for seed in range(60)}
            assert {mark.name for mark in found if mark} == names


class Checks(unittest.TestCase):
    """What a land refuses."""

    def refused(self, why: str, **changes: Any) -> None:
        with pytest.raises(ValueError, match=why):
            replace(LAND, **changes)

    def test_a_bad_map(self) -> None:
        self.refused("no 'S'", start=padded(SIZE))
        self.refused("the start: ", start=("S",))
        for rows, why in (
            (padded(SIZE, "", "?"), "Odd: '\\?'"),
            (padded(SIZE, "", "#"), "Odd: something's cut off"),
            (padded(SIZE, "", "  ###", "  # #", "  ###"), "Odd: something's cut off"),
            (padded(SIZE, "", "  C"), "Odd: its keys"),
        ):
            self.refused(why, landmarks=(Landmark("Odd", 1, rows),))

    def test_a_recipe_that_doesnt_fit(self) -> None:
        self.refused(r"\['z'\]", recipe=Recipe(holds=(Scatter(Kind("z", "Odd")),)))
        self.refused(r"\['z'\]", recipe=Recipe(holds=(Cast(((Kind("z", "Odd"), 1),)),)))
        self.refused(r"\['z'\]", recipe=Recipe(Clumps(Kind("z", "Odd"))))
        for shortest, longest in ((0, 3), (4, 3), (2, 8)):
            self.refused("1 to 7", recipe=Recipe(Clumps(ROCK, Amount(1), 0, shortest, longest)))
        land = replace(LAND, recipe=Recipe(Clumps(ROCK, Amount(1), 0, 7, 7)))
        assert all(land.rows(seed, (1, 0)) for seed in range(50))

    def test_whats_worth_opening_opens_with_the_keys_there(self) -> None:
        def opens(*rows: str) -> bool:
            found = read(padded(SIZE, *rows), SIZE, LEGEND)
            return openable(found, SIZE)

        wall: Rows = ("", "  #####", "  #C kD", "  #####")
        assert not opens(*wall), "the key's behind the gate"
        assert opens(*wall, "k")
        assert not opens("", "  #####", "  #C  D", "  #####", "k"), "one key short"
        assert opens("", "  #####", "  #C cD", "  #####", "kk"), "a crate can be got past"
        assert opens("", "  ####", "  #  D", "  ####"), "a gate alone needn't open"
        two = ("", "  #####", "  D C D", "  #####", "kk")
        assert opens(*two), "if they're spent well"
        assert not opens("", " C C", "k")
        assert opens("", "  #####", "  DDDC#", "  #####", "kkkk"), "one behind another"
        assert openable(read(CAMP, SIZE, LEGEND), SIZE)


def test_a_thing_made_afresh_walks_its_own_walk() -> None:
    """Two of a kind never share a walk."""
    one, other = Thing(WOLF, (1, 1)), Thing(WOLF, (2, 2))
    assert one.walk is not other.walk
