"""Tests for goals: counting deeds, how much each stage asks, and drawing one."""

from __future__ import annotations

import unittest
from random import Random

import pytest

from arcadekit.deeds import Deed
from arcadekit.goals import Amount, Ask, Count, Each, Goal, drawn
from arcadekit.rules import Rules


def slay(need: int, random: Random) -> Goal:
    """Ask for ``need`` monsters."""
    del random
    return Count(need, f"Slay {need}", "monster")


class Deeds(unittest.TestCase):
    """Whether a deed is what's wanted."""

    def test_any_of_a_kind_or_one_exactly(self) -> None:
        deed = Deed("monster", 1)
        assert deed.matches("monster")
        assert not deed.matches("rune")
        assert deed.matches(Deed("monster", 1))
        assert not deed.matches(Deed("monster", 2))
        assert not deed.matches(Deed("rune", 1))


class Counting(unittest.TestCase):
    """How far a goal's got."""

    def test_a_count_is_done_after_so_many_and_goes_no_further(self) -> None:
        goal = Count(2, "Slay 2", "monster")
        seen = []
        for deed in (Deed("rune"), Deed("monster", 0), Deed("monster", 1), Deed("monster", 1)):
            goal.did(deed)
            seen.append((goal.got, goal.done))
        assert seen == [(0, False), (1, False), (2, True), (2, True)]
        assert goal.count == 3
        assert (goal.need, goal.text) == (2, "Slay 2")

    def test_it_may_want_one_exactly(self) -> None:
        goal = Count(1, "Smite", Deed("combo", "Smite"))
        goal.did(Deed("combo", "Ambush"))
        assert not goal.done
        goal.did(Deed("combo", "Smite"))
        assert goal.done

    def test_each_is_as_far_as_the_one_done_least(self) -> None:
        goal = Each(2, "Clear the lair", "monster", range(3))
        for which in (0, 0, 0, 1, 1, 2):
            goal.did(Deed("monster", which))
        assert (goal.got, goal.done) == (1, False)
        goal.did(Deed("rune", 2))
        goal.did(Deed("monster", 7))  # none of them
        assert not goal.done
        assert goal.times == {0: 3, 1: 2, 2: 1}
        goal.did(Deed("monster", 2))
        assert goal.done

    def test_each_of_nothing_is_refused(self) -> None:
        with pytest.raises(ValueError, match="at least one"):
            Each(1, "Clear it", "monster", ())

    def test_several_at_once_are_rules_told_together(self) -> None:
        goals = Rules[Goal]((Count(1, "One", "monster"), Count(1, "Other", "rune")))
        goals.tell(Goal.did, Deed("rune"))
        assert [goal.done for goal in goals] == [False, True]


class Amounts(unittest.TestCase):
    """How much each stage asks for."""

    def test_more_each_stage_up_to_the_most(self) -> None:
        amount = Amount(8, more=2, most=13)
        assert [amount.at(stage) for stage in (1, 2, 3, 4, 9)] == [8, 10, 12, 13, 13]

    def test_more_every_few_stages(self) -> None:
        amount = Amount(2, more=1, every=3)
        assert [amount.at(stage) for stage in range(1, 8)] == [2, 2, 2, 3, 3, 3, 4]

    def test_eased_after_the_most_and_never_under_the_least(self) -> None:
        amount = Amount(8, more=2, most=12, least=5, less=2)
        assert [amount.at(9, ease) for ease in range(5)] == [12, 10, 8, 6, 5]

    def test_eased_every_few_steps(self) -> None:
        amount = Amount(5, less=1, each=2)
        assert [amount.at(1, ease) for ease in range(5)] == [5, 5, 4, 4, 3]

    def test_once_unless_it_says(self) -> None:
        assert [Amount().at(stage, 9) for stage in (1, 50)] == [1, 1]


class Drawing(unittest.TestCase):
    """What a stage asks."""

    asks = (
        Ask(slay, Amount(3, more=1, less=1)),
        Ask(lambda need, random: Count(need, f"Rune {random.randrange(1000)}", "rune"), first=3),
    )

    def test_the_same_game_and_stage_ask_the_same(self) -> None:
        for stage in range(1, 20):
            first, second = (drawn(self.asks, seed=5, stage=stage) for _ in range(2))
            assert (first.text, first.need) == (second.text, second.need)
            assert first is not second

    def test_another_game_or_stage_may_ask_another(self) -> None:
        texts = {drawn(self.asks, seed=seed, stage=5).text for seed in range(20)}
        assert "Slay 7" in texts
        assert len(texts) > 5  # and the runes' own chance is each game's
        by_stage = {drawn(self.asks, seed=1, stage=stage).text[0] for stage in range(3, 30)}
        assert by_stage == {"S", "R"}

    def test_none_is_asked_before_its_first_stage(self) -> None:
        def kinds(stage: int) -> set[str]:
            return {drawn(self.asks, seed=seed, stage=stage).text[0] for seed in range(40)}

        assert (kinds(1), kinds(2), kinds(3)) == ({"S"}, {"S"}, {"S", "R"})

    def test_ease_asks_for_less(self) -> None:
        assert drawn(self.asks, seed=1, stage=2, ease=1).need == 3


if __name__ == "__main__":
    unittest.main()
