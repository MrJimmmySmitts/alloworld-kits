"""A game left partway, as a save holds it: a :class:`LeftOff` (no dependencies).

What's kept is what was done, not how it stood: the seed it started from, and which of the things
that could be done was, each time. The game plays them again to get back, so it's small, and what
it comes back to is always somewhere the rules could have got to::

    LEFT = LeftOff("left", ("easy", "hard"))
    save[LEFT] = Unfinished("easy", seed=7, moves=(0, 3, 1))
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from savekit import check
from savekit.check import DamagedError
from savekit.fields import MOST, Field

MOST_MOVES = 20_000


@dataclass(frozen=True)
class Unfinished:
    """A game that isn't over: what it was, and all that's been done in it."""

    variant: str
    seed: int
    moves: tuple[int, ...] = ()


@dataclass(frozen=True)
class LeftOff(Field[Unfinished | None]):
    """The game left partway, at one of the variants ``allowed`` (``None``: there isn't one)."""

    allowed: Collection[str] = ("",)
    most_moves: int = MOST_MOVES

    def fresh(self) -> None:
        """Return that there isn't one."""

    def checked(self, value: object) -> Unfinished | None:
        """Return it, its moves whole numbers and no more than there may be."""
        if value is None:
            return None
        if not isinstance(value, dict):
            raise DamagedError(f"{self.key} isn't a game")
        moves = check.items(value, "moves", self.most_moves)
        return Unfinished(
            check.choice(value.get("variant"), "variant", self.allowed),
            check.whole(value.get("seed"), "seed", MOST),
            tuple(check.whole(move, "moves", MOST) for move in moves),
        )

    def written(self, value: Unfinished | None) -> object:
        """Return it as JSON can hold it."""
        if value is None:
            return None
        return {"variant": value.variant, "seed": value.seed, "moves": list(value.moves)}
