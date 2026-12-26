"""What opens as a player's level rises, to pick from: :class:`Unlocks` (no dependencies)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar


@dataclass(frozen=True)
class Unlock:
    """Something to open: its key, its name, and the level it opens at."""

    key: str
    name: str
    level: int = 1


U = TypeVar("U", bound=Unlock)


@dataclass(frozen=True)
class Unlocks(Generic[U]):
    """Things of a kind (``name``, such as "card back"), in the order they're shown."""

    name: str
    each: tuple[U, ...]

    def __post_init__(self) -> None:
        """Refuse a first that isn't open from the start: there must be one to pick.

        Raises:
            ValueError: if there's none, or it opens later.
        """
        if not self.each or self.each[0].level > 1:
            raise ValueError(f"the first {self.name} must be open at level 1")

    def open(self, level: int) -> tuple[U, ...]:
        """Return those open at ``level`` (at any level, those of level 1)."""
        return tuple(each for each in self.each if each.level <= max(level, 1))

    def picked(self, key: str, level: int) -> U:
        """Return the one called ``key`` if it's open at ``level``, else the first."""
        return next((each for each in self.open(level) if each.key == key), self.each[0])

    def after(self, key: str, level: int) -> U:
        """Return the next open one after ``key``, round to the first."""
        found = self.open(level)
        return found[(found.index(self.picked(key, level)) + 1) % len(found)]

    def next_at(self, level: int) -> U | None:
        """Return the next to open above ``level`` (``None``: they all have)."""
        shut = [each for each in self.each if each.level > max(level, 1)]
        return min(shut, key=lambda each: each.level, default=None)

    def opened(self, before: int, now: int) -> tuple[U, ...]:
        """Return those that opened as the level rose from ``before`` to ``now``."""
        return tuple(each for each in self.each if max(before, 1) < each.level <= now)
