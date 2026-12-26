r"""What a wall is made of (no toolkit): kinds of block, and a block that stands.

A game describes its :class:`Kind`\ s, inheriting from it to say more of each (what breaking one
does), and gathers them into :class:`Kinds`, which a map of a wall is written with
(:mod:`ballkit.maps`).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Generic, TypeVar

EMPTY = " "
"""Where there's no block, on a map."""


@dataclass(frozen=True)
class Kind:
    """A kind of block."""

    mark: str  # what stands for it on a map: one character
    name: str
    health: int | None = 1  # the damage it takes to break (``None``: it never does)
    points: int = 0
    optional: bool = False  # may be left standing: the wall's cleared without it

    @property
    def breakable(self) -> bool:
        """Return whether it can be broken."""
        return self.health is not None

    @property
    def needed(self) -> bool:
        """Return whether the wall isn't cleared while one stands."""
        return self.breakable and not self.optional


K = TypeVar("K", bound=Kind)


@dataclass
class Block(Generic[K]):
    """A block standing: its kind, and the health it has left (0 for one that never breaks)."""

    kind: K
    health: int = 0

    def __post_init__(self) -> None:
        """Start whole, unless given."""
        if not self.health:
            self.health = self.kind.health or 0

    def harm(self, damage: int) -> bool:
        """Take ``damage`` (at least 1); return whether that broke it."""
        if not self.kind.breakable:
            return False
        self.health -= max(damage, 1)
        return self.health <= 0


class Kinds(Generic[K]):
    """A game's kinds of block, each with a mark of its own."""

    def __init__(self, kinds: Iterable[K]) -> None:
        """Gather ``kinds``.

        Raises:
            ValueError: if a mark isn't one character, is that of an empty place, or is two kinds'.
        """
        self._by_mark: dict[str, K] = {}
        for kind in kinds:
            if len(kind.mark) != 1 or kind.mark == EMPTY:
                raise ValueError(f"{kind.name}: {kind.mark!r} can't stand for a block")
            if kind.mark in self._by_mark:
                raise ValueError(f"{kind.name}: {kind.mark!r} is {self._by_mark[kind.mark].name}")
            self._by_mark[kind.mark] = kind

    def marked(self, mark: str) -> K | None:
        """Return the kind ``mark`` stands for, if any."""
        return self._by_mark.get(mark)

    def __iter__(self) -> Iterator[K]:
        """Yield each, in order."""
        return iter(self._by_mark.values())

    def __len__(self) -> int:
        """Return how many there are."""
        return len(self._by_mark)
