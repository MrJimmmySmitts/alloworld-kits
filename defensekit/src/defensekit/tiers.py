r"""A tower's upgrades: paths of tiers, bought in order, only one path taken far (no toolkit).

A tower has a few :class:`Paths`, each a row of :class:`Tier`\ s bought one after
another. Any path may be bought up to ``open`` tiers, but only ``deep`` of them
past that: so a tower that goes far down one path gives up the far end of the
others, and two towers of a kind can be made different. A tower's place on its
paths is a tuple of how many tiers it has on each (``(2, 1)``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any

Change = Callable[[Any], Any]
"""What a tier does to a tower's numbers: given them, it returns them changed."""


@dataclass(frozen=True)
class Tier:
    """One upgrade: its name, its price, what it does in a few words, and what it changes."""

    name: str
    cost: int
    words: str = ""
    changes: tuple[Change, ...] = ()  # to its tower's numbers (defensekit.towers writes them)


class Shut(Enum):
    """Why the next tier on a path can't be bought."""

    TOP = "top"  # the path has no more tiers
    OTHER_PATH = "other path"  # another path already went past the open tiers


Levels = tuple[int, ...]
"""How many tiers a tower has bought on each of its paths."""


@dataclass(frozen=True)
class Paths:
    """A tower's upgrade paths; any may go ``open`` tiers, only ``deep`` of them farther."""

    paths: tuple[tuple[Tier, ...], ...]
    open: int = 1
    deep: int = 1

    @property
    def start(self) -> Levels:
        """Return the place of a tower with nothing bought."""
        return (0,) * len(self.paths)

    def shut(self, levels: Levels, path: int) -> Shut | None:
        """Return why ``path``'s next tier can't be bought at ``levels`` (``None``: it can)."""
        if levels[path] >= len(self.paths[path]):
            return Shut.TOP
        if levels[path] >= self.open:
            deep = sum(1 for n, level in enumerate(levels) if n != path and level > self.open)
            if deep >= self.deep:
                return Shut.OTHER_PATH
        return None

    def next(self, levels: Levels, path: int) -> Tier | None:
        """Return ``path``'s next tier to buy (``None``: none can be)."""
        return None if self.shut(levels, path) else self.paths[path][levels[path]]

    def raised(self, levels: Levels, path: int) -> Levels:
        """Return ``levels`` with ``path``'s next tier bought.

        Raises:
            ValueError: if it can't be (:meth:`shut` says why).
        """
        why = self.shut(levels, path)
        if why is not None:
            raise ValueError(f"path {path} can't go further: {why.value}")
        return tuple(level + (n == path) for n, level in enumerate(levels))

    def spent(self, levels: Levels) -> int:
        """Return what every tier bought at ``levels`` cost, all told."""
        return sum(tier.cost for path, level in zip(self.paths, levels, strict=True)
                   for tier in path[:level])  # fmt: skip
