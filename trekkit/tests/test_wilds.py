"""An endless world as a game changes it, the window that follows, and a trek into it."""

import unittest
from dataclasses import replace

import pytest
from test_land import BREAD, CAMP, LAND, LEGEND, ROCK, SIZE, WOLF

from arcadekit.core import Control, replay
from trekkit.land import START, Area, Place
from trekkit.maps import Rows, padded, read
from trekkit.things import Thing
from trekkit.trek import Party
from trekkit.ways import Way
from trekkit.wilds import WildGame, Wilds
from trekkit.window import Window
from trekkit.world import World


def world(maps: dict[Place, Rows], near: int = 2) -> World:
    """Return a world that's empty but for ``maps``."""

    def make(seed: int, place: Place) -> Area:
        del seed
        rows = maps.get(place, padded(SIZE))
        found = read(rows, SIZE, LEGEND, (place[0] * SIZE, place[1] * SIZE))
        return Area(place, {t.cell: t for t in found.things}, found.pickups, found.start)

    return World(1, SIZE, make, near)


class Worlds(unittest.TestCase):
    """What a game changes stays changed."""

    def test_where_a_cell_is(self) -> None:
        here = world({})
        for cell, place in (((9, 9), (0, 0)), ((10, 0), (1, 0)), ((-1, -11), (-1, -2))):
            assert here.place_of(cell) == place

    def test_an_area_is_made_once_and_keeps_its_changes(self) -> None:
        here = world({(1, 0): padded(SIZE, "a  #")})
        area = here.area((1, 0))
        assert here.area_at((12, 5)) is area
        assert here.pickup_at((10, 0)) == BREAD
        here.take((10, 0))
        rock = here.thing_at((13, 0))
        assert rock is not None
        assert rock.kind is ROCK
        here.remove(rock)
        here.leave((11, 0), BREAD)
        assert (area.things, area.pickups) == ({}, {(11, 0): BREAD})
        here.take((99, 99))
        here.remove(rock)

    def test_what_crosses_into_another_area_is_that_areas(self) -> None:
        here = world({})
        wolf = Thing(WOLF, (9, 3))
        here.put(wolf)
        here.move(wolf, (10, 3))
        assert here.thing_at((9, 3)) is None
        assert here.area((1, 0)).things == {(10, 3): wolf}

    def test_only_whats_near_is_listed_a_row_at_a_time(self) -> None:
        one = padded(SIZE, "  wa", "w#a")
        here = world({START: one, (1, 0): one, (2, 0): one, (0, -1): one}, near=1)
        cells = [(2, -10), (0, -9), (2, 0), (12, 0), (0, 1), (10, 1)]
        assert [thing.cell for thing in here.walkers((5, 5))] == cells
        assert here.pickups((5, 5)) == ((3, -10), (2, -9), (3, 0), (13, 0), (2, 1), (12, 1))
        assert len(here.areas) == 9

    def test_what_a_box_is_over_makes_nothing(self) -> None:
        here = world({})
        assert here.found_over((-4, -4), 24, 16) == []
        for place in ((1, 0), START, (5, 5), (2, 0)):
            here.area(place)
        found = here.found_over((-4, -4), 24, 14)
        assert [area.place for area in found] == [START, (1, 0)]
        assert len(here.found_over((-4, -4), 25, 14)) == 3
        assert len(here.areas) == 4
        here.area((0, 1))
        assert len(here.found_over((-4, -4), 24, 14)) == 2
        assert len(here.found_over((-4, -4), 24, 15)) == 3

    def test_each_seed_has_a_world_of_its_own(self) -> None:
        one, other = (World(seed, SIZE, LAND.area).area((2, 2)) for seed in (1, 2))
        assert one.things.keys() != other.things.keys()

    def test_it_starts_in_the_middle_unless_said(self) -> None:
        assert world({}).start == (5, 5)
        assert world({START: CAMP}).start == (4, 3)


class Windows(unittest.TestCase):
    """What's on screen."""

    def setUp(self) -> None:
        self.window = Window(12, 8, (3, 2))

    def test_it_shows_its_cells_and_no_others(self) -> None:
        self.window.centre((20, 20))
        assert self.window.corner == (14, 16)
        for cell, shown in (((14, 16), 1), ((25, 23), 1), ((26, 23), 0), ((25, 24), 0)):
            assert self.window.shows(cell) == bool(shown)
        assert not self.window.shows((13, 16))
        assert not self.window.shows((14, 15))

    def test_it_moves_just_enough_to_keep_them_in_its_margins(self) -> None:
        for cell, corner in (
            ((3, 2), (0, 0)),
            ((8, 5), (0, 0)),
            ((9, 5), (1, 0)),
            ((3, 5), (0, 0)),
            ((3, 7), (0, 2)),
            ((3, 3), (0, 1)),
        ):
            self.window.follow(cell)
            assert self.window.corner == corner, cell

    def test_margins_leave_somewhere_to_be(self) -> None:
        Window(3, 3, (1, 1))
        for margins in ((6, 2), (3, 4), (-1, 0), (0, -1)):
            with pytest.raises(ValueError, match="nowhere"):
                Window(12, 8, margins)


WILDS = Wilds(LAND, 4, slowest=5, fastest=3, points=7, window=(12, 8), margins=(3, 2))


class Trek(WildGame):
    """A party of four, out into the test land."""

    wilds = WILDS


class Treks(unittest.TestCase):
    """A trek out into it."""

    def setUp(self) -> None:
        self.game = Trek(1, maker=world({START: CAMP}).maker)
        self.game.start()

    def go(self, way: Way, cells: int) -> None:
        self.game.line.turn(way)
        for _ in range(cells):
            self.game.move()

    def test_it_starts_in_the_first_area_with_whats_near_made(self) -> None:
        game = self.game
        assert (game.line.head, game.line.length, game.ring, game.score) == ((4, 3), 4, 0, 0)
        assert game.window.corner == (-2, -1)
        assert len(game.world.areas) == 25

    def test_a_new_ring_scores_and_quickens_it_once(self) -> None:
        game = self.game
        paces = []
        for cells in (5, 1, 10, 10):
            self.go(Way.RIGHT, cells)
            paces.append((game.ring, game.score, game.pace))
        assert paces == [(0, 0, 5), (1, 7, 4), (2, 14, 3), (3, 21, 3)]
        self.go(Way.DOWN, 2)
        self.go(Way.LEFT, 12)
        assert (game.ring, game.score, game.pace) == (1, 21, 3), "nothing lost going back"
        self.go(Way.UP, 1)
        self.go(Way.RIGHT, 12)
        assert (game.ring, game.score, game.furthest) == (3, 21, 3)

    def test_the_window_follows_and_whats_near_is_made(self) -> None:
        self.go(Way.RIGHT, 30)
        game = self.game
        assert game.line.head == (34, 3)
        assert game.window.corner == (34 - 8, -1)
        assert (5, 0) in game.world.areas

    def test_what_a_party_can_do_is_its_own(self) -> None:
        assert Trek(1, Party(damage=4)).party.damage == 4

    def test_a_window_past_whats_near_is_refused(self) -> None:
        for window in ((25, 8), (12, 24)):
            with pytest.raises(ValueError, match="further"):
                replace(WILDS, window=window)
        replace(WILDS, window=(24, 23))

    def test_a_trek_replays_exactly(self) -> None:
        game = Trek(9)
        for tick in range(900):
            if tick % 37 == 0:
                control = (Control.RIGHT, Control.DOWN)[tick // 37 % 2]
                game.press(control)
                game.release(control)
            game.step()
        again = replay(Trek, 9, game.inputs, game.ticks)
        assert game.ticks > 100
        assert (again.line.cells, again.score, again.fell, again.window.corner) == (
            game.line.cells, game.score, game.fell, game.window.corner)  # fmt: skip
