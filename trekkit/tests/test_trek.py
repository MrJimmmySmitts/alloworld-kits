"""A whole trek: bumping, bashing, locks, pickups and creatures, on a small field."""

import unittest
from random import Random

import pytest

from arcadekit.core import Control, replay
from arcadekit.paths import Cell
from trekkit.filing import Fall
from trekkit.ground import EDGE, Field
from trekkit.pickups import Pickup
from trekkit.things import Kind, Leaves, Thing
from trekkit.trek import Party, TrekGame
from trekkit.walks import Chase, Forage, Patrol, Plod, Sight, Walk, Wander
from trekkit.ways import ARROWS, Way

BREAD = Pickup("a", "Bread", worth=1, grows=1, shared=True)
BERRY = Pickup("u", "Berry", grows=1)
TONIC = Pickup("p", "Tonic", worth=1, seconds=0.5, hits=2, braces=True)
SHIELD = Pickup("o", "Shield", worth=1, seconds=1, blocks=2)
CHARM = Pickup("z", "Charm", worth=1, seconds=1, calms=True)

ROCK = Kind("#", "Rock")
CRATE = Kind("c", "Crate", 2, worth=4, leaves=Leaves(BREAD))
SAFE = Kind("T", "Safe", 3, toughness=2, worth=10)
GATE = Kind("D", "Gate", locked=True)
CHEST = Kind("C", "Chest", locked=True, worth=20, leaves=Leaves(BERRY))
KEY = Kind("k", "Key", solid=False, keys=1)
VINES = Kind("~", "Vines", solid=False, slows=2)
WOLF = Kind("w", "Wolf", 1, worth=1, walk=Wander, every=6)
OX = Kind("e", "Ox", 3, walk=Plod, every=6)


class Trek(TrekGame):
    """A party of four from (4, 4), a move every 4 steps, on a field 20 by 12."""

    pace = 4

    def __init__(self, seed: int = 1, *things: Thing, party: Party | None = None, long: int = 4):
        party = party or Party(grace=6, drag=3, bite_rest=20)
        super().__init__(seed, Field(things, (20, 12)), (4, 4), long, party)
        self.been: list[Cell] = []

    def came_to(self, cell: Cell) -> None:
        self.been.append(cell)


def tap(game: TrekGame, control: Control) -> None:
    game.press(control)
    game.release(control)


def going(*things: Thing, party: Party | None = None, long: int = 4) -> Trek:
    game = Trek(1, *things, party=party, long=long)
    tap(game, Control.RIGHT)
    return game


def run(game: TrekGame, steps: int) -> None:
    for _ in range(steps):
        game.step()


class Bumping(unittest.TestCase):
    """Running into things."""

    def test_it_stalls_loses_one_and_hits_again_when_the_grace_ends(self) -> None:
        game = going(Thing(CRATE, (5, 4)))
        run(game, 4)
        assert (game.line.length, game.stalled, game.bumped) == (3, True, (5, 4))
        assert game.line.head == (4, 4)
        run(game, 5)
        assert game.stalled
        run(game, 1)
        assert (game.line.length, game.stalled, game.bumped) == (2, False, None), "it broke"
        assert (game.score, game.beaten[CRATE]) == (4, 1)
        assert game.ground.thing_at((5, 4)) is None
        assert game.ground.pickup_at((5, 4)) is BREAD

    def test_pressing_on_hits_at_once(self) -> None:
        game = going(Thing(ROCK, (5, 4)))
        run(game, 4)
        tap(game, Control.RIGHT)
        run(game, 1)
        assert (game.line.length, game.stalled) == (2, True)
        run(game, 1)
        assert game.line.length == 2, "once a press"

    def test_turning_in_the_grace_moves_it_off(self) -> None:
        game = going(Thing(ROCK, (5, 4)))
        run(game, 4)
        tap(game, Control.LEFT)
        run(game, 1)
        assert game.line.head == (4, 4), "not back into its neck"
        tap(game, Control.UP)
        run(game, 1)
        assert (game.line.head, game.line.length, game.stalled) == ((4, 3), 3, False)

    def test_a_turn_queued_past_a_bump_isnt_made_into_its_neck(self) -> None:
        game = going(Thing(ROCK, (4, 3)))
        tap(game, Control.UP)
        tap(game, Control.LEFT)
        run(game, 5)
        assert (game.line.head, game.stalled) == ((4, 4), True)
        assert game.line.length == 3, "nor does it hit again at once"

    def test_a_hit_under_its_toughness_does_nothing(self) -> None:
        for damage, left in ((0, 3), (1, 3), (2, 1)):
            safe = Thing(SAFE, (5, 4))
            run(going(safe, party=Party(damage)), 4)
            assert safe.health == left

    def test_any_other_hit_does_at_least_one(self) -> None:
        crate = Thing(CRATE, (5, 4))
        assert not crate.harm(0)
        assert crate.harm(0)

    def test_the_edge_is_solid_and_never_breaks(self) -> None:
        game = Trek(long=9)
        game.line.face(Way.UP)
        game.start()
        run(game, 4 * 5)
        assert (game.line.head, game.bumped) == ((4, 0), (4, -1))
        for cell in ((-1, 0), (20, 0), (0, 12)):
            thing = game.ground.thing_at(cell)
            assert thing is not None and thing.kind is EDGE and not thing.harm(99)
        assert Field().thing_at((-5, 99)) is None, "open, unless it has a size"

    def test_no_one_left_ends_it(self) -> None:
        game = going(Thing(ROCK, (5, 4)), long=2)
        run(game, 10)
        assert game.fell == Fall((4, 4), "spent")
        assert not game.stalled or game.over

    def test_the_last_blow_that_ends_it_scores_nothing(self) -> None:
        game = going(Thing(WOLF, (5, 4)), long=1)
        run(game, 4)
        assert (game.over, game.score) == (True, 0)

    def test_its_leader_walking_into_it_ends_it(self) -> None:
        game = going(long=9)
        run(game, 4 * 6)
        for way in (Way.DOWN, Way.LEFT, Way.UP):
            game.line.turn(way)
            game.move()
        assert game.fell == Fall((9, 4), "self")

    def test_a_spared_party_loses_no_one(self) -> None:
        game = going(Thing(ROCK, (5, 4)), party=Party(spared=1.0))
        run(game, 100)
        assert game.line.length == 4

    def test_what_it_surely_leaves_asks_nothing_of_chance(self) -> None:
        game = going(Thing(Kind("c", "Crate", 1, leaves=Leaves(BREAD)), (5, 4)))
        game.had.start(TONIC, 100)
        before = game.random.getstate()
        run(game, 4)
        assert game.ground.pickup_at((5, 4)) is BREAD
        assert game.random.getstate() == before

    def test_chance_says_what_a_broken_thing_leaves(self) -> None:
        crate = Kind("c", "Crate", 1, leaves=Leaves(BREAD, 0.5))
        left = 0
        for seed in range(60):
            game = Trek(seed, Thing(crate, (5, 4)))
            tap(game, Control.RIGHT)
            run(game, 4)
            left += game.ground.pickup_at((5, 4)) is BREAD
        assert 18 < left < 42


class Walking(unittest.TestCase):
    """Locks, what's walked over, and pickups."""

    def test_a_lock_only_stalls_without_a_key(self) -> None:
        for kind in (GATE, CHEST):
            game = going(Thing(kind, (5, 4)))
            run(game, 40)
            assert (game.line.length, game.bumped, game.score) == (4, (5, 4), 0)

    def test_a_key_opens_one(self) -> None:
        game = going(Thing(KEY, (5, 4)), Thing(CHEST, (6, 4)), Thing(GATE, (7, 4)))
        run(game, 4)
        assert (game.keys, game.ground.thing_at((5, 4))) == (1, None)
        run(game, 4)
        assert (game.keys, game.score, game.beaten[CHEST], game.stalled) == (0, 20, 1, False)
        assert game.ground.pickup_at((6, 4)) is BERRY
        run(game, 8)
        assert (game.bumped, game.stalled) == ((7, 4), True), "the key's used up"

    def test_vines_slow_it_a_few_moves(self) -> None:
        game = going(Thing(VINES, (5, 4)))
        run(game, 4 + 7 + 7 + 4)
        assert game.been == [(5, 4), (6, 4), (7, 4), (8, 4)]
        assert game.ground.thing_at((5, 4)) is None

    def test_a_key_on_the_way_through_vines_doesnt_free_it(self) -> None:
        game = going(Thing(VINES, (5, 4)), Thing(KEY, (6, 4)))
        run(game, 4 + 7 + 6)
        assert game.been == [(5, 4), (6, 4)]
        run(game, 1)
        assert game.been[-1] == (7, 4)

    def test_food_feeds_as_it_says(self) -> None:
        for pickup, more, longer in ((BREAD, 0, 1), (BREAD, 2, 3), (BERRY, 2, 1)):
            game = going(party=Party(more=more))
            game.ground.leave((5, 4), pickup)
            run(game, 4)
            assert (game.line.length, game.score) == (4 + longer, pickup.worth)
            assert game.ground.pickup_at((5, 4)) is None
            assert not game.had.left, "it only feeds"

    def test_a_tonic_hits_harder_and_costs_nothing_till_it_wears_off(self) -> None:
        crate = Thing(Kind("c", "Crate", 99), (6, 4))
        game = going(crate)
        game.ground.leave((5, 4), TONIC)
        run(game, 8)
        assert (crate.health, game.line.length) == (97, 4)
        run(game, 60)
        assert not game.had.on(TONIC)
        assert game.line.length < 4 or game.over

    def test_a_shield_blocks_so_many(self) -> None:
        game = going(Thing(ROCK, (6, 4)))
        game.ground.leave((5, 4), SHIELD)
        run(game, 8 + 6)
        assert (game.line.length, game.had.on(SHIELD)) == (4, False)
        run(game, 6)
        assert game.line.length == 3

    def test_a_braced_party_uses_no_block(self) -> None:
        game = going(Thing(ROCK, (5, 4)))
        for pickup in (SHIELD, TONIC):
            game.had.start(pickup, pickup.steps, pickup.blocks)
        run(game, 4)
        assert game.had.charges_left(SHIELD) == 2


def still(thing: Thing, *others: Thing, long: int = 4, party: Party | None = None) -> Trek:
    """Return a trek whose party all but stands, in cells (1 to 4, 4), with ``thing`` about."""
    game = Trek(3, thing, *others, party=party, long=long)
    game.party = party or Party(shown=9, bite_rest=20)
    game.line.advance((5, 4))
    game.start()
    game.since_move = -100_000
    return game


class Creatures(unittest.TestCase):
    """Those that get about."""

    def test_one_moves_once_in_so_many_steps(self) -> None:
        ox = Thing(OX, (8, 8))
        game = still(ox)
        run(game, 5)
        assert ox.cell == (8, 8)
        run(game, 1)
        assert ox.cell == (9, 8)
        assert game.ground.thing_at((9, 8)) is ox
        assert game.ground.thing_at((8, 8)) is None

    def test_one_that_comes_into_the_party_bites_and_keeps_off(self) -> None:
        ox = Thing(OX, (6, 4), walk=Plod(Way.LEFT))
        game = still(ox)
        before = game.line.length
        run(game, 6)
        assert (game.line.length, ox.cell, ox.resting) == (before - 1, (6, 4), True)
        assert ox.walk is not None and ox.walk.way is Way.RIGHT
        run(game, 20)
        assert not ox.resting

    def test_a_shield_blocks_a_bite(self) -> None:
        game = still(Thing(OX, (6, 4), walk=Plod(Way.LEFT)))
        before = game.line.length
        game.had.start(SHIELD, 100, 2)
        run(game, 6)
        assert (game.line.length, game.had.charges_left(SHIELD)) == (before, 1)

    def test_the_last_bitten_ends_it(self) -> None:
        game = still(Thing(OX, (6, 4), walk=Plod(Way.LEFT)), long=1)
        game.line.cells = type(game.line.cells)([(5, 4)])
        game.line.grow = 0
        run(game, 6)
        assert game.fell == Fall((5, 4), "spent")

    def test_only_those_that_take_pickups_take_them(self) -> None:
        for walk, taken in ((Plod, False), (Patrol, True), (Forage, True), (Wander, False)):
            kind = Kind("x", "One", 1, walk=walk, every=1)
            game = still(Thing(kind, (10, 9)))
            for cell in ((11, 9), (9, 9), (10, 8), (10, 10)):
                game.ground.leave(cell, BREAD)
            run(game, 1)
            assert (len(game.ground.pickups((0, 0))) == 3) is taken, walk

    def test_how_often_must_be_said(self) -> None:
        with pytest.raises(ValueError, match="Ghost"):
            Kind("g", "Ghost", walk=Wander)

    def test_a_trek_replays_exactly(self) -> None:
        def make(seed: int) -> Trek:
            things = [Thing(WOLF, (n, 9)) for n in range(5, 15, 2)]
            return Trek(seed, *things, Thing(CRATE, (9, 4)), long=9)

        game = make(5)
        for tick in range(500):
            if tick % 11 == 0:
                tap(game, list(ARROWS)[tick // 11 % 4])
            game.step()
        again = replay(make, 5, game.inputs, game.ticks)
        assert (again.line.cells, again.score, again.fell) == (
            game.line.cells, game.score, game.fell)  # fmt: skip
        assert [t.cell for t in again.ground.walkers((0, 0))] == [
            t.cell for t in game.ground.walkers((0, 0))]  # fmt: skip


def sight(
    *blocked: Cell,
    party: tuple[Cell, ...] = ((0, 0),),
    pickups: tuple[Cell, ...] = (),
    calm: bool = False,
) -> Sight:
    return Sight(frozenset(party), party[-1], pickups, 5, lambda c: c in blocked, Random(1), calm)


class Walks(unittest.TestCase):
    """Each way of getting about."""

    def ways(self, walk: Walk, seen: Sight, here: Cell = (5, 5)) -> set[Cell | None]:
        """Return everywhere it may go next."""
        found = set()
        for _ in range(60):
            walk.way = Way.RIGHT
            found.add(walk.aim(here, seen))
        return found

    def test_wandering_doubles_back_only_when_it_must(self) -> None:
        assert self.ways(Wander(), sight()) == {(6, 5), (5, 4), (5, 6)}
        assert self.ways(Wander(), sight((6, 5), (5, 4), (5, 6))) == {(4, 5)}
        assert self.ways(Wander(), sight((6, 5), (5, 4), (5, 6), (4, 5))) == {None}

    def test_plodding_goes_on_or_back(self) -> None:
        assert self.ways(Plod(), sight()) == {(6, 5)}
        assert self.ways(Plod(), sight((6, 5))) == {(4, 5)}
        assert self.ways(Plod(), sight((6, 5), (4, 5))) == {None}

    def test_patrolling_turns_right_then_left_then_back(self) -> None:
        for blocked, to in (
            ((), (6, 5)),
            (((6, 5),), (5, 6)),
            (((6, 5), (5, 6)), (5, 4)),
            (((6, 5), (5, 6), (5, 4)), (4, 5)),
        ):
            assert self.ways(Patrol(), sight(*blocked)) == {to}

    def test_foraging_makes_for_the_nearest(self) -> None:
        seen = sight(pickups=((5, 0), (3, 5)))
        assert self.ways(Forage(), seen) == {(4, 5)}
        assert self.ways(Forage(), sight()) == {(6, 5), (5, 4), (5, 6)}

    def test_chasing_goes_after_the_tail_once_near(self) -> None:
        near, far = ((9, 9), (5, 10)), ((9, 9), (5, 11))
        assert self.ways(Chase(), sight(party=near)) == {(5, 6)}
        assert self.ways(Chase(), sight(party=far)) == {(6, 5), (5, 4), (5, 6)}

    def test_one_thats_bitten_or_calmed_keeps_off(self) -> None:
        party = ((6, 5),)
        assert (6, 5) in self.ways(Chase(), sight(party=party))
        assert (6, 5) not in self.ways(Chase(rest=3), sight(party=party))
        assert (6, 5) not in self.ways(Chase(), sight(party=party, calm=True))
        assert (6, 5) not in self.ways(Forage(), sight(party=party, calm=True))
        assert (6, 5) in self.ways(Plod(), sight(party=party, calm=True)), "it can't be calmed"

    def test_a_charm_calms_them_in_a_trek(self) -> None:
        for charmed in (False, True):
            goblin = Thing(Kind("g", "Goblin", 1, walk=Chase, every=4), (7, 4))
            game = still(goblin)
            before = game.line.length
            if charmed:
                game.had.start(CHARM, 10_000)
            run(game, 200)
            assert (game.line.length == before) is charmed

    def test_a_field_lists_things_a_row_at_a_time(self) -> None:
        field = Field([Thing(WOLF, cell) for cell in ((9, 2), (3, 5), (1, 2))])
        assert [thing.cell for thing in field.walkers((0, 0))] == [(1, 2), (9, 2), (3, 5)]
        for cell in ((9, 2), (3, 5), (1, 2)):
            field.leave(cell, BREAD)
        assert field.pickups((0, 0)) == ((1, 2), (9, 2), (3, 5))
