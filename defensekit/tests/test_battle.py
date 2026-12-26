"""Tests for a battle: towers described, what they do to a horde, what it pays, and traps."""

from __future__ import annotations

import random
import unittest
from dataclasses import dataclass, replace
from typing import Any

from arcadekit.actions import Action, Load
from arcadekit.core import STEPS_A_SECOND, steps
from arcadekit.vector import Vec
from defensekit.battle import LOOK_AGAIN, Battle, Field, Takings
from defensekit.foes import Ladder, Rank
from defensekit.placing import Blocked
from defensekit.stats import Stats, adds, sets, times
from defensekit.targeting import Aim
from defensekit.tiers import Paths, Shut, Tier
from defensekit.towers import Kind, Tower
from defensekit.track import Track
from defensekit.traps import Trap
from defensekit.working import Working

ROAD = Track.of([(0, 5), (20, 5)])
LADDER = Ladder(
    [
        Rank("page", 1.0),
        Rank("knight", 1.0, toughness=2, becomes=("page",)),
        Rank("plate", 1.0, shrugs=frozenset({"fire"})),
        Rank("spy", 1.0, hidden=True),
        Rank("post", 0.0, toughness=1000),
    ]
)


@dataclass(frozen=True)
class Numbers(Stats):
    """A game's own number, beside every tower's."""

    shots: int = 1


class Poke(Action[Working[Any], str]):
    """Strike the foe aimed at."""

    def ready(self, by: Working[Any]) -> bool:
        """Return whether there's one."""
        return by.aimed

    def land(self, by: Working[Any]) -> None:
        """Strike it."""
        by.tower.facing = by.way
        by.strike([by.target] if by.target else [])


POKE = Poke(key="poke", name="Poke")
PATHS = Paths(
    (
        (Tier("Quick", 50, "", (times(wait=0.5),)), Tier("Both", 100, "", (sets(shots=2),))),
        (Tier("Far", 30, "", (adds(reach=1.0), sets(keen=True))), Tier("Rich", 70)),
    )
)
POKER = Kind("poker", "Poker", 100, Numbers(reach=3.0), does=POKE, paths=PATHS)


def battle(*kinds: tuple[Kind[Any], Vec]) -> Battle[Any]:
    """Return a battle with a tower of each of ``kinds`` at its spot."""
    fight: Battle[Any] = Battle(Field(ROAD, (0, 0, 20, 10)), LADDER, random.Random(1))
    for kind, spot in kinds:
        fight.place(kind, spot)
    return fight


def run(fight: Battle[Any], count: int) -> None:
    for _ in range(count):
        fight.step()


class KindTests(unittest.TestCase):
    def test_each_tier_changes_its_numbers_in_turn(self) -> None:
        self.assertEqual(POKER.stats((0, 0)), Numbers(3.0))
        self.assertEqual(POKER.stats((1, 0)), Numbers(3.0, wait=0.5))
        self.assertEqual(POKER.stats((2, 1)), Numbers(4.0, wait=0.5, keen=True, shots=2))

    def test_a_tier_for_a_number_it_hasnt_got_is_refused_at_once(self) -> None:
        for change in (sets(shotz=2), adds(shotz=1), times(shotz=2)):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "poker"):
                paths = Paths(((Tier("First", 1), Tier("Typo", 1, "", (change,))),))
                replace(POKER, paths=paths)

    def test_selling_brings_back_a_share_of_it_all(self) -> None:
        tower = Tower(POKER, Vec())
        self.assertEqual(tower.worth, 70)
        tower.buy(0)
        tower.buy(1)
        self.assertEqual((tower.levels, tower.tiers, tower.worth), ((1, 1), 2, 125))  # 70% of 180
        self.assertEqual(replace(POKER, back=1.0).worth((1, 1)), 180)

    def test_only_one_path_goes_far(self) -> None:
        tower = Tower(POKER, Vec(), levels=(2, 1))
        self.assertEqual((tower.shut(0), tower.shut(1)), (Shut.TOP, Shut.OTHER_PATH))
        self.assertIsNone(tower.next(1))
        with self.assertRaises(ValueError):
            tower.buy(1)
        self.assertEqual(tower.stats.reach, 4.0)

    def test_an_aim_turns_only_if_it_has_one(self) -> None:
        tower, ring = Tower(POKER, Vec()), Tower(replace(POKER, aims=False), Vec())
        tower.turn()
        ring.turn()
        self.assertEqual((tower.aim, ring.aim), (Aim.LAST, Aim.FIRST))


class PlaceTests(unittest.TestCase):
    def test_a_tower_goes_only_where_theres_room(self) -> None:
        field = Field(ROAD, (0, 0, 20, 10), road=2.0, stands=((Vec(20, 8), 1.0),))
        fight: Battle[Any] = Battle(field, LADDER, random.Random(1))
        fight.place(POKER, Vec(5, 2))
        for spot, why in {
            Vec(5, 3.0): Blocked.CROWDED,
            Vec(8, 3.6): Blocked.ROAD,
            Vec(8, 0.2): Blocked.OUTSIDE,
            Vec(19, 8): Blocked.CROWDED,
            Vec(8, 2): None,
        }.items():
            with self.subTest(spot=spot):
                self.assertIs(fight.blocked(POKER, spot), why)

    def test_a_tower_is_found_where_it_stands(self) -> None:
        fight = battle((POKER, Vec(5, 2)), (POKER, Vec(6.5, 2)))
        first, second = fight.towers
        self.assertEqual((first.number, second.number), (1, 2))
        self.assertIs(fight.tower_at(Vec(5.6, 2)), first)
        self.assertIsNone(fight.tower_at(Vec(5, 2.7)))
        self.assertIs(fight.tower_at(Vec(5, 2.7), 0.2), first)

    def test_the_road_in_its_reach_grows_with_it(self) -> None:
        tower = Tower(POKER, Vec(10, 5))
        road = tower.road(ROAD)
        self.assertEqual((road[0], road[-1], len(road)), (7.0, 13.0, 25))
        tower.buy(1)
        self.assertEqual(tower.road(ROAD)[0], 6.0)
        self.assertEqual(ROAD.within(Vec(20, 5), 0.5), (19.5, 19.75, 20.0))  # (its very end too)


class StepTests(unittest.TestCase):
    def test_it_strikes_as_often_as_its_wait_says(self) -> None:
        fight = battle((POKER, Vec(5, 3)))
        post = fight.horde.add("post", 5.0)
        run(fight, 1)
        self.assertEqual(post.health, 999)
        run(fight, STEPS_A_SECOND)
        self.assertEqual(post.health, 999)
        run(fight, 1)
        self.assertEqual(post.health, 998)
        self.assertEqual(fight.towers[0].facing, Vec(0, 1))

    def test_an_actions_load_changes_the_wait(self) -> None:
        slow = replace(POKER, does=Poke(key="slow", name="Slow", load=Load(wait=2.0)))
        fight = battle((slow, Vec(5, 3)))
        fight.horde.add("post", 5.0)
        run(fight, 1)
        self.assertEqual(fight.towers[0].waiting, steps(2.0))

    def test_with_nothing_to_do_it_looks_again_soon(self) -> None:
        fight = battle((POKER, Vec(5, 3)), (replace(POKER, does=None), Vec(9, 3)))
        run(fight, 1)
        self.assertEqual([tower.waiting for tower in fight.towers], [LOOK_AGAIN] * 2)

    def test_between_waves_nobody_fights(self) -> None:
        fight = battle((POKER, Vec(5, 3)))
        post = fight.horde.add("post", 5.0)
        fight.step(fighting=False)
        self.assertEqual(post.health, 1000)

    def test_only_the_keen_aim_at_the_hidden_but_all_can_hurt_them(self) -> None:
        fight = battle((POKER, Vec(5, 3)))
        spy = fight.horde.add("spy", 5.0)
        self.assertIsNone(Working(fight, fight.towers[0]).target)
        self.assertEqual(Working(fight, fight.towers[0]).near, [spy])
        fight.towers[0].buy(1)
        self.assertIs(Working(fight, fight.towers[0]).target, spy)
        self.assertEqual(fight.strike(spy, 1), 1)

    def test_who_gets_through_is_told(self) -> None:
        fight = battle()
        page = fight.horde.add("page", 19.999)
        self.assertEqual(fight.step(), [page])
        self.assertTrue(fight.horde.clear)


class StrikeTests(unittest.TestCase):
    def test_a_layer_beaten_pays_and_is_counted_once(self) -> None:
        fight = battle((POKER, Vec(5, 3)))
        knight = fight.horde.add("knight", 5.0)
        self.assertEqual(fight.strike(knight, 3, by=fight.towers[0]), 2)
        self.assertEqual(fight.towers[0].beaten, 2)
        self.assertEqual(fight.takings(), Takings(coin=2, layers=2))
        self.assertEqual(fight.takings(), Takings())

    def test_some_harm_is_shrugged_off(self) -> None:
        fight = battle()
        plate = fight.horde.add("plate", 5.0)
        self.assertEqual(fight.strike(plate, 9, harm="fire"), 0)
        self.assertEqual(fight.strike(plate, 9, harm="white fire"), 1)

    def test_what_a_blow_does_nothing_to_isnt_beaten(self) -> None:
        fight = battle()
        page = fight.horde.add("page", 5.0)
        self.assertEqual((fight.strike(page, 0), fight.strike(page, -3)), (0, 0))
        self.assertFalse(fight.horde.clear)

    def test_the_best_payer_near_pays_and_two_dont_add_up(self) -> None:
        rich = replace(POKER, base=Numbers(reach=2.5, pays=3), does=None)
        richer = replace(rich, base=Numbers(reach=2.5, pays=4))
        fight = battle((rich, Vec(5, 3)), (richer, Vec(6, 3)))
        for distance, coin in ((6.0, 4), (3.6, 3), (12.0, 1)):
            with self.subTest(distance=distance):
                fight.strike(fight.horde.add("page", distance), 1)
                self.assertEqual(fight.takings(), Takings(coin, 1))


class Stone:
    """Something in the air for so many steps, that may leave another as it lands."""

    def __init__(self, steps: int, leaves: Stone | None = None) -> None:
        self.steps, self.leaves = steps, leaves

    def fly(self, battle: Battle[Any]) -> bool:
        """Go on a step."""
        self.steps -= 1
        if self.steps <= 0 and self.leaves:
            battle.flying.append(self.leaves)
        return self.steps <= 0


class FlyingTests(unittest.TestCase):
    def test_it_flies_until_its_spent_and_can_leave_another(self) -> None:
        fight, second = battle(), Stone(2)
        fight.flying.append(Stone(2, leaves=second))
        run(fight, 1)
        self.assertEqual(len(fight.flying), 1)
        run(fight, 1)
        self.assertEqual((fight.flying, second.steps), ([second], 2))
        run(fight, 2)
        self.assertEqual(fight.flying, [])


class TrapTests(unittest.TestCase):
    def test_it_catches_each_foe_once_until_its_spent(self) -> None:
        fight = battle((POKER, Vec(5, 0)))
        posts = [fight.horde.add("post", 5.0) for _ in range(3)]
        fight.lay(Trap(5.0, Vec(5, 5), foes=2, by=fight.towers[0]))
        run(fight, 5)
        self.assertEqual([post.health for post in posts], [999, 999, 1000])
        self.assertEqual(fight.traps, [])

    def test_a_foe_standing_on_it_is_caught_once(self) -> None:
        fight = battle()
        post = fight.horde.add("post", 5.0)
        fight.lay(Trap(5.0, Vec(5, 5), foes=9))
        run(fight, 5)
        self.assertEqual((post.health, fight.traps[0].foes), (999, 8))

    def test_only_those_who_come_to_it(self) -> None:
        fight = battle()
        near, far = fight.horde.add("post", 5.3), fight.horde.add("post", 5.6)
        fight.lay(Trap(5.0, Vec(5, 5), foes=9))
        run(fight, 1)
        self.assertEqual((near.health, far.health), (999, 1000))

    def test_what_a_beaten_foe_becomes_is_slowed_too(self) -> None:
        fight = battle()
        fight.horde.add("knight", 5.0)
        fight.lay(Trap(5.0, Vec(5, 5), foes=1, damage=2, slow=0.5, slow_for=60))
        run(fight, 1)
        page = fight.horde.foes[0]
        self.assertEqual((page.key, page.slow), ("page", 0.5))

    def test_it_withers_or_lasts_till_the_wave_is_held(self) -> None:
        fight = battle()
        lasting = Trap(5.0, Vec(5, 5), foes=1)
        fight.lay(Trap(5.0, Vec(5, 5), foes=1, life=3))
        fight.lay(lasting)
        run(fight, 2)
        self.assertEqual(len(fight.traps), 2)
        run(fight, 1)
        self.assertEqual(fight.traps, [lasting])
        run(fight, 1000)
        self.assertEqual(fight.traps, [lasting])
        fight.calm()
        self.assertEqual(fight.traps, [])

    def test_its_harm_can_be_shrugged_off(self) -> None:
        fight = battle()
        fight.horde.add("plate", 5.0)
        fight.lay(Trap(5.0, Vec(5, 5), foes=1, harm="fire"))
        run(fight, 1)
        self.assertFalse(fight.horde.clear)

    def test_past_the_most_the_towers_own_oldest_goes(self) -> None:
        fight = battle((POKER, Vec(5, 0)), (POKER, Vec(9, 0)))
        mine, other = fight.towers
        traps = [Trap(float(n), ROAD.at(n), 1, by=mine) for n in range(4)]
        theirs = Trap(9.0, ROAD.at(9), 1, by=other)
        for trap in (theirs, *traps):
            fight.lay(trap, most=3)
        self.assertEqual(fight.traps, [theirs, *traps[1:]])

    def test_a_tower_taken_away_takes_its_traps(self) -> None:
        fight = battle((POKER, Vec(5, 0)), (POKER, Vec(9, 0)))
        mine, other = fight.towers
        kept = [Trap(1.0, ROAD.at(1), 1, by=other), Trap(2.0, ROAD.at(2), 1)]
        for trap in (Trap(3.0, ROAD.at(3), 1, by=mine), *kept):
            fight.lay(trap)
        fight.remove(mine)
        self.assertEqual((fight.traps, fight.towers), (kept, [other]))


if __name__ == "__main__":
    unittest.main()
