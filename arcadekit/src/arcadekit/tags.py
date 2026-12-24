"""What a thing's tags are for: finding it, and raising all of a kind at once (no toolkit).

A tag says something of a thing (it's *Fire*, it's *Ranged*); which there are is each game's own,
an enum as a rule. A :class:`Gain` (an item's, a card's) gives more tags to everything that has all
of those it's for, among its own: so the order gains come in never matters. What raises a tag then
raises whatever has gained it.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T", bound=Hashable)


@dataclass(frozen=True)
class Gain(Generic[T]):
    """Tags given to everything with all of ``on`` among its own."""

    on: tuple[T, ...]
    tags: tuple[T, ...]

    def suits(self, tags: Iterable[T]) -> bool:
        """Return whether something with ``tags`` of its own gains by it."""
        return set(self.on) <= set(tags)


def gained(tags: tuple[T, ...], gains: Iterable[Gain[T]]) -> tuple[T, ...]:
    """Return ``tags``, then those ``gains`` add, each once."""
    more = (tag for gain in gains if gain.suits(tags) for tag in gain.tags)
    return tuple(dict.fromkeys((*tags, *more)))
