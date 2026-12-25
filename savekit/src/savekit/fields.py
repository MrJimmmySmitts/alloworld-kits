"""What a save holds, a :class:`Field` each: how it starts, and how it's checked (no dependencies).

A save (:class:`savekit.kept.Kept`) is made of these, so an app says what it keeps and never
writes the reading or the checking of it. A field missing from the file starts fresh, so an app
can keep more in its next version. One with a check of its own is a class with ``read``.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from savekit import check
from savekit.check import DamagedError

T = TypeVar("T")

MOST = 10**12
"""The biggest number a field takes: far beyond any count, score or experience."""


@dataclass(frozen=True)
class Field(Generic[T]):
    """One thing a save holds, under its ``key``."""

    key: str

    def fresh(self) -> T:
        """Return what it is in a new save."""
        raise NotImplementedError

    def read(self, data: Mapping[str, Any]) -> T:
        """Return its value from the whole save's ``data``, checked (fresh, if it's not there).

        Raises:
            DamagedError: if it isn't right.
        """
        return self.checked(data[self.key]) if self.key in data else self.fresh()

    def checked(self, value: object) -> T:
        """Return ``value``, read from a file, if it's right.

        Raises:
            DamagedError: if it isn't.
        """
        raise NotImplementedError

    def written(self, value: T) -> object:
        """Return ``value`` as JSON can hold it."""
        return value


@dataclass(frozen=True)
class Whole(Field[int]):
    """A whole number, 0 at first."""

    most: int = MOST

    def fresh(self) -> int:
        """Return 0."""
        return 0

    def checked(self, value: object) -> int:
        """Return a whole number from 0 to ``most``."""
        return check.whole(value, self.key, self.most)


@dataclass(frozen=True)
class Flag(Field[bool]):
    """Something that's so or not, not at first."""

    def fresh(self) -> bool:
        """Return that it isn't."""
        return False

    def checked(self, value: object) -> bool:
        """Return true or false."""
        if not isinstance(value, bool):
            raise DamagedError(f"{self.key} isn't true or false")
        return value


@dataclass(frozen=True)
class OneOf(Field[str]):
    """One of the keys ``allowed``: ``first``, until another's picked."""

    allowed: Collection[str]
    first: str

    def fresh(self) -> str:
        """Return the first."""
        return self.first

    def checked(self, value: object) -> str:
        """Return one of them."""
        return check.choice(value, self.key, self.allowed)


@dataclass(frozen=True)
class SomeOf(Field[set[str]]):
    """Any of the keys ``allowed`` (what's been found, say), none at first."""

    allowed: Collection[str]

    def fresh(self) -> set[str]:
        """Return none."""
        return set()

    def checked(self, value: object) -> set[str]:
        """Return a set of them."""
        listed = check.items({self.key: value}, self.key, len(self.allowed))
        return {check.choice(each, self.key, self.allowed) for each in listed}

    def written(self, value: set[str]) -> object:
        """Return them as a list, in order."""
        return sorted(value)


@dataclass(frozen=True)
class Counts(Field[dict[str, int]]):
    """A whole number for each of the keys ``allowed``, those not there being 0."""

    allowed: Collection[str]
    most: int = MOST

    def fresh(self) -> dict[str, int]:
        """Return an empty table."""
        return {}

    def checked(self, value: object) -> dict[str, int]:
        """Return a table of them."""
        found = check.counts({self.key: value}, self.key, len(self.allowed), self.most)
        for name in found:
            check.choice(name, self.key, self.allowed)
        return found

    def written(self, value: dict[str, int]) -> object:
        """Return a table of its own (not the one in use)."""
        return dict(value)
