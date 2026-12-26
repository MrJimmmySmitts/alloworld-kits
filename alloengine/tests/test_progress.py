"""Tests for what a game keeps between games, by what its progression says."""

from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from functools import partial
from itertools import product
from pathlib import Path
from typing import Any

from alloengine.alone import GameSpec
from alloengine.keeper import Keeper, every_variant
from alloengine.play import ArcadeGame
from alloengine.progress import (
    Kinds,
    Most,
    PerVariant,
    Pick,
    Progression,
    Total,
    Unlock,
    Unlocks,
)
from alloengine.screen import Palette
from arcadekit.growth import Levels
from savekit.fields import Flag
from savekit.unfinished import Unfinished

COLOURS = Palette("dark", *["#000000"] * 19)


class Dig(ArcadeGame):
    """A game that's over: how deep, and what was found."""

    def __init__(
        self, score: int = 0, *, depth: int = 0, won: bool = False, gems: str = ""
    ) -> None:
        super().__init__(1)
        self.score, self.depth, self.won, self.gems = score, depth, won, gems


SPEC: GameSpec[Any] = GameSpec(
    "dig", "Dig", lambda _seed, _variant, _player: Dig(), lambda _sketch, _game: None,
    variants=(("hill", "The Hill"), ("mine", "The Mine")),
)  # fmt: skip
HATS = Unlocks(
    "hat", (Unlock("cap", "Cap"), Unlock("helm", "Helmet", 2), Unlock("crown", "Crown", 3))
)
HAT = Pick("hat", HATS)
DUG = Total("dug", lambda game: game.depth)
DEEPEST = Most("deepest", lambda game: game.depth)
PLAYED = PerVariant("played", lambda _game: 1)
WON = PerVariant("won", lambda game: game.won)
GEMS = Kinds("gems", lambda game: {each: game.gems.count(each) for each in "rg"}, ("r", "g"))
TOURED = Flag("toured")
DIGGER = Progression(
    (PLAYED, WON, DEEPEST, GEMS), xp=DUG, levels=Levels(step=5, top=3), picks=(HAT,),
    player=lambda keeper: (keeper.progress.level, HATS.picked(keeper.picked(HAT), 9).name),
    who="Digger", unit="metres", top="rock bottom", also=(TOURED,),
)  # fmt: skip


def _so(so: bool, _game: object) -> bool:
    return so


class ProgressTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.json"
        self.changes: list[bool] = []
        self.said: list[str] = []

    def keeper(self, progression: Progression = DIGGER, spec: GameSpec[Any] = SPEC) -> Keeper:
        """Return the save's keeper, reading it afresh."""
        return Keeper(spec, progression, self.path, COLOURS, self.said.append,
                      lambda: self.changes.append(self.path.exists()))  # fmt: skip

    def test_each_tally_counts_its_own_way(self) -> None:
        keeper = self.keeper()
        keeper.finished(SPEC, Dig(9, depth=3, gems="rrg", won=True), "mine")
        keeper.finished(SPEC, Dig(9, depth=1, gems="r"), "hill")
        self.assertEqual(self.changes, [True, True], "told once it's written")
        save = self.keeper().save  # (read back)
        self.assertEqual([each.total(save) for each in (DUG, DEEPEST, PLAYED, GEMS)], [4, 3, 2, 4])
        self.assertEqual((GEMS.at(save, "r"), GEMS.at(save, "g")), (3, 1))
        self.assertEqual((WON.at(save, "mine"), WON.at(save, "hill")), (1, 0))
        self.assertEqual(save.to_dict()["won"], {"mine": 1}, "nothing's written of none")

    def test_a_game_left_partway_is_kept_and_carried_on_once(self) -> None:
        keeping = replace(DIGGER, carries_on=True)
        keeper = self.keeper(keeping)
        keeper.carry_on()
        self.assertEqual((keeper.left, keeper.carried_on()), (None, None))
        keeper.leave_off(Unfinished("mine", 5, (1, 2)))
        keeper = self.keeper(keeping)
        self.assertEqual(keeper.left, Unfinished("mine", 5, (1, 2)))
        self.assertIsNone(keeper.carried_on(), "a new game's a new one")
        keeper.carry_on()
        self.assertEqual(keeper.variant(SPEC), "mine")
        self.assertEqual(keeper.carried_on(), Unfinished("mine", 5, (1, 2)))
        self.assertIsNone(keeper.carried_on())

    def test_a_game_that_is_over_is_not_carried_on(self) -> None:
        for counts in (True, False):
            keeping = replace(DIGGER, carries_on=True, counts=partial(_so, counts))
            keeper = self.keeper(keeping)
            keeper.leave_off(Unfinished("mine", 5))
            keeper.finished(SPEC, Dig(), "mine")
            self.assertIsNone(self.keeper(keeping).left)

    def test_one_that_does_not_carry_on_keeps_nothing(self) -> None:
        keeper = self.keeper()
        keeper.leave_off(Unfinished("mine", 5))
        self.assertIsNone(keeper.left)
        self.assertNotIn("left", keeper.save.to_dict())

    def test_the_level_comes_of_what_is_counted(self) -> None:
        keeper = self.keeper()
        self.assertEqual(keeper.level_text(), "Digger 1 · 0/5 metres")
        keeper.finished(SPEC, Dig(depth=7), "hill")
        self.assertEqual(keeper.level_text(), "Digger 2 · 2/10 metres")
        self.assertEqual(keeper.player(SPEC), (2, "Cap"))
        keeper.finished(SPEC, Dig(depth=70), "hill")
        self.assertEqual(keeper.level_text(), "Digger 3 · rock bottom")

    def test_a_table_can_raise_it_without_being_counted_twice(self) -> None:
        for tallies in ((), (WON,)):
            by_wins = Progression(tallies, xp=WON, levels=Levels(step=1, top=9))
            keeper = self.keeper(by_wins)
            self.assertEqual(by_wins.counted, (WON,))
            keeper.finished(SPEC, Dig(won=True), "hill")
            keeper.finished(SPEC, Dig(won=True), "mine")
            self.assertEqual(keeper.progress.xp, 2)
            self.path.unlink()

    def test_what_it_says_of_a_game(self) -> None:
        keeper = self.keeper()
        says = [
            keeper.finished(SPEC, game, "hill")
            for game in (Dig(), Dig(1500, depth=5), Dig(20), Dig(1600, depth=40))
        ]
        self.assertEqual(says, [
            "0",
            "1,500, your best yet. You reached level 2! New hat: Helmet.",
            "20. Your best is 1,500.",
            "1,600, your best yet. You reached level 3! New hat: Crown.",
        ])  # fmt: skip
        self.path.unlink()
        self.assertEqual(self.keeper().finished(SPEC, Dig(depth=5), "hill"),
                         "0. You reached level 2! New hat: Helmet.")  # fmt: skip

    def test_a_games_own_words_are_told_all_of_it(self) -> None:
        heard: list[Any] = []

        def says(noted: Any) -> str:
            heard.append(noted)
            return "Dug."

        keeper = self.keeper(replace(DIGGER, says=says))
        self.assertEqual(keeper.finished(SPEC, Dig(3, depth=6), "mine"), "Dug.")
        keeper.finished(SPEC, Dig(2), "mine")
        first, second = heard
        self.assertEqual((first.xp, first.before, first.level, first.place), (6, 1, 2, 1))
        self.assertTrue(first.levelled and first.best_yet and first.best is None)
        self.assertEqual(second.xp, 0)
        self.assertEqual((second.best.score, second.place, second.levelled), (3, 2, False))

    def test_a_game_that_does_not_count_changes_nothing(self) -> None:
        keeper = self.keeper(replace(DIGGER, counts=lambda game: game.won))
        self.assertEqual(keeper.finished(SPEC, Dig(9, depth=9), "hill"), "")
        self.assertEqual(self.keeper().finished(SPEC, Dig(9, depth=9), "poker"), "")
        self.assertEqual((self.changes, self.path.exists()), ([], False))

    def test_only_what_is_open_can_be_picked_and_it_is_kept(self) -> None:
        keeper = self.keeper()
        keeper.pick(HAT, "helm")
        self.assertEqual(keeper.picked(HAT), "cap")
        keeper.finished(SPEC, Dig(depth=5), "hill")
        keeper.pick(HAT, "helm")
        self.assertEqual(self.keeper().picked(HAT), "helm")
        self.assertEqual(self.keeper().player(SPEC), (2, "Helmet"))

    def test_best_scores_from_before_the_records_are_kept(self) -> None:
        self.path.write_text('{"version": 1, "best": {"mine": 40}}', "utf-8")
        keeper = self.keeper(Progression(older_bests="best"))
        self.assertEqual(keeper.lines(), ("The Hill: none yet", "The Mine: 40"))

    def test_a_save_from_before_the_variants_were_named_so_still_opens(self) -> None:
        dug = PerVariant("dug_at", lambda _game: 1)
        now = Progression((dug,), carries_on=True, renamed={"": "mine"})
        keeper = self.keeper(replace(now, renamed={}))
        keeper.remember_variant(SPEC, "mine")
        keeper.finished(SPEC, Dig(9), "mine")
        keeper.leave_off(Unfinished("mine", 7, (1, 2)))
        new = self.path.read_text("utf-8")
        old = new.replace('"mine"', '""')
        self.assertEqual(new.count('"mine"'), 4)
        self.path.write_text(old, "utf-8")
        keeper = self.keeper(now)
        self.assertFalse(keeper.save.damaged)
        self.assertEqual(keeper.variant(SPEC), "mine")
        self.assertEqual(keeper.left, Unfinished("mine", 7, (1, 2)))
        self.assertEqual(dug.at(keeper.save, "mine"), 1)
        self.assertEqual(len(keeper.records(SPEC, "mine").entries), 1)
        keeper.save.store()
        self.assertEqual(self.path.read_text("utf-8"), new, "and it's written as one is now")
        odd: tuple[Any, ...] = ([], {"variant": []}, {"variant": {}}, 7, "x" * 99, {"": {}})
        for hostile, key in product(odd, ("variant", "dug_at", "records", "left")):
            self.path.write_text(json.dumps({**json.loads(old), key: hostile}), "utf-8")
            self.assertTrue(self.keeper(now).save.damaged, (key, hostile))

    def test_the_games_own_fields_are_kept_too(self) -> None:
        save = self.keeper().save
        save[TOURED] = True
        save.store()
        self.assertTrue(self.keeper().save[TOURED])

    def test_the_lines_are_the_best_at_each_or_the_games_own(self) -> None:
        keeper = self.keeper()
        keeper.finished(SPEC, Dig(1500), "mine")
        self.assertEqual(keeper.lines(), ("The Hill: none yet", "The Mine: 1,500"))
        own = replace(DIGGER, lines=lambda keeper: [f"Dug: {DUG.total(keeper.save)}"])
        self.assertEqual(self.keeper(own).lines(), ("Dug: 0",))

    def test_each_mode_of_each_variant_is_kept_apart(self) -> None:
        modes = replace(SPEC, modes=(("", "Day"), ("night", "Night")))
        self.assertEqual(every_variant(modes), ("hill", "hill.night", "mine", "mine.night"))
        keeper = self.keeper(spec=modes)
        keeper.finished(modes, Dig(5), "mine.night")
        self.assertEqual(keeper.lines()[3], "The Mine, Night: 5")
        self.assertEqual(keeper.lines()[2], "The Mine, Day: none yet")
        only = replace(modes, variants=())
        self.path.unlink()
        self.assertEqual(self.keeper(spec=only).lines(), ("Day: none yet", "Night: none yet"))

    def test_a_game_with_no_levels_says_nothing_of_them(self) -> None:
        keeper = self.keeper(Progression())
        self.assertEqual((keeper.level_text(), keeper.progress.level), ("", 1))
        self.assertIsNone(keeper.player(SPEC))
        self.assertIsNone(keeper.prize_earned(SPEC))

    def test_a_progression_that_cannot_work_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "both"):
            Progression(xp=DUG)
        with self.assertRaisesRegex(ValueError, "both"):
            Progression(levels=Levels(1, 2))
        with self.assertRaisesRegex(ValueError, "by level"):
            Progression(picks=(HAT,))


if __name__ == "__main__":
    unittest.main()
