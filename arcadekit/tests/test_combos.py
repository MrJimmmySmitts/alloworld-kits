"""Tests for combos: deeds one after another, soon enough, whatever comes between."""

from __future__ import annotations

import unittest
from collections.abc import Sequence

from arcadekit.combos import Chain, Combo, Different, InOrder, Same
from arcadekit.core import STEPS_A_SECOND
from arcadekit.deeds import Deed

M0, M1, M2 = (Deed("monster", i) for i in range(3))
R0, R1 = (Deed("rune", i) for i in range(2))
WALL, STAIRS = Deed("wall"), Deed("stairs")

AMBUSH = Different("Ambush", 3000, "monster", 3)
SMITE = Same("Smite", 1500, "monster", 3)
DESCENT = InOrder("Descent", 2000, ("rune", "stairs"))
CHARGE = InOrder("Charge", 1000, ("wall", "monster"), within=1)
COMBOS = (AMBUSH, SMITE, DESCENT, CHARGE)


def made(
    deeds: Sequence[Deed], combos: Sequence[Combo] = COMBOS, *, apart: float = 1.5
) -> list[str]:
    """Return the names of the combos made (``""``: none), a deed every ``apart`` seconds."""
    chain = Chain(combos, seconds=3, passing=("wall",))
    ticks = (round((i + 1) * apart * STEPS_A_SECOND) for i in range(len(deeds)))
    found = [chain.did(deed, tick) for deed, tick in zip(deeds, ticks, strict=True)]
    return [combo.name if combo else "" for combo in found]


class Sorts(unittest.TestCase):
    """The three sorts of combo."""

    def test_different_ones_in_any_order(self) -> None:
        assert made((M2, M0, M1)) == ["", "", "Ambush"]
        assert made((M2, M0, M2)) == ["", "", ""]
        assert made((M2, R0, M1)) == ["", "", ""]

    def test_the_same_one_again_and_again(self) -> None:
        assert made((M1, M1, M1)) == ["", "", "Smite"]
        assert made((M1, M1, M0)) == ["", "", ""]

    def test_only_the_last_so_many_count(self) -> None:
        assert made((M0, M0, M1, M2)) == ["", "", "", "Ambush"]
        assert made((M0, M1, M1, M1)) == ["", "", "", "Smite"]

    def test_in_order(self) -> None:
        assert made((R1, STAIRS)) == ["", "Descent"]
        assert made((STAIRS, R1)) == ["", ""]
        assert made((R1, M0, STAIRS)) == ["", "", ""]

    def test_in_order_may_want_one_exactly(self) -> None:
        combo = InOrder("Key", 1, (R1, "stairs"))
        assert combo.kinds == {"rune", "stairs"}
        assert made((R0, STAIRS), (combo,)) == ["", ""]
        assert made((R1, STAIRS), (combo,)) == ["", "Key"]

    def test_the_first_that_says_yes_is_the_one_made(self) -> None:
        easier = Different("Pair", 1, "monster", 2)
        assert made((M0, M1), (AMBUSH, easier)) == ["", "Pair"]
        both = InOrder("Rush", 1, ("monster", "monster"))
        assert made((M0, M1), (both, easier)) == ["", "Rush"]
        assert made((M0, M1), (easier, both)) == ["", "Pair"]


class Timing(unittest.TestCase):
    """How soon each deed must come."""

    def test_too_long_after_the_last_starts_again(self) -> None:
        assert made((R0, STAIRS), apart=3) == ["", "Descent"]
        assert made((R0, STAIRS), apart=3.01) == ["", ""]
        assert made((M0, M1, M2), apart=2.9)[-1] == "Ambush"  # each soon after the last

    def test_a_combo_may_want_them_sooner(self) -> None:
        assert made((WALL, M0), apart=1) == ["", "Charge"]
        assert made((WALL, M0), apart=1.01) == ["", ""]

    def test_every_gap_must_be_soon_enough(self) -> None:
        chain = Chain((InOrder("Three", 1, ("a", "b", "c"), within=1),))
        for kind, tick in (("a", 0), ("b", 200), ("c", 210)):
            assert chain.did(Deed(kind), tick) is None


class Chains(unittest.TestCase):
    """What a chain keeps."""

    def test_a_passing_kind_breaks_nothing_and_keeps_the_chain_going(self) -> None:
        assert made((M0, WALL, M1, WALL, M2))[-1] == "Ambush"
        assert made((R0, WALL, STAIRS), apart=2)[-1] == "Descent"

    def test_a_combo_that_names_it_sees_it(self) -> None:
        assert made((M0, WALL, M0), apart=0.5)[-1] == "Charge"
        assert made((WALL, R0, M0), apart=0.3)[-1] == ""

    def test_other_kinds_do_break_one(self) -> None:
        assert made((M0, R0, M1, M2)) == ["", "", "", ""]

    def test_a_combo_made_starts_it_again(self) -> None:
        assert made((M1, M1, M1, M1, M1, M1)) == ["", "", "Smite", "", "", "Smite"]

    def test_it_can_be_cleared(self) -> None:
        chain = Chain(COMBOS)
        chain.did(R0, 1)
        chain.clear()
        assert chain.did(STAIRS, 2) is None

    def test_the_combo_made_says_what_its_worth(self) -> None:
        chain = Chain(COMBOS)
        chain.did(R0, 1)
        combo = chain.did(STAIRS, 2)
        assert combo is DESCENT
        assert combo.worth == 2000


if __name__ == "__main__":
    unittest.main()
