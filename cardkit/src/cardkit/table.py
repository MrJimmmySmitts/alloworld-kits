"""Where cards lie: a :class:`Spot` for each pile, and every pile on the :class:`Table`.

A table is never changed: a move makes a new one, so taking it back is going back to the old.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import NamedTuple

from cardkit.piles import Pile

EMPTY = Pile()


class Spot(NamedTuple):
    """Where a pile is: its kind (``"column"``, ``"home"``), and which of them, from the left."""

    kind: str
    number: int = 0


@dataclass(frozen=True)
class Table:
    """Every pile, by its spot."""

    piles: Mapping[Spot, Pile]

    def __getitem__(self, spot: Spot) -> Pile:
        """Return the pile at ``spot`` (an empty one, if there's no such spot)."""
        return self.piles.get(spot, EMPTY)

    def __hash__(self) -> int:
        """Return a hash of what lies where."""
        return hash(frozenset(self.piles.items()))

    def spots(self, kind: str) -> list[Spot]:
        """Return the spots of ``kind``, from the left."""
        return [spot for spot in self.piles if spot.kind == kind]

    def empty(self, kind: str) -> list[Spot]:
        """Return those of ``kind`` with no cards."""
        return [spot for spot in self.piles if spot.kind == kind and not self.piles[spot]]

    def put(self, changed: Mapping[Spot, Pile]) -> Table:
        """Return it with the ``changed`` piles in place of their old ones."""
        return Table({**self.piles, **changed})
