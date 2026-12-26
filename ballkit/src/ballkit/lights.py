"""A set of things to light, one hit at a time, until they all are (no toolkit).

A bank of targets, a row of lanes, the letters of a word: :meth:`Lights.hit` lights one and says
what came of it (:class:`Lit`). When the last is lit they all go out, to be lit again.
"""

from __future__ import annotations

from enum import Enum, auto


class Lit(Enum):
    """What came of hitting one."""

    NEW = auto()  # it's lit now
    AGAIN = auto()  # it already was
    ALL = auto()  # it was the last: they were all lit, and have gone out


class Lights:
    """``count`` things to light."""

    def __init__(self, count: int) -> None:
        """Start with none lit."""
        self.count = count
        self.lit: set[int] = set()

    def hit(self, index: int) -> Lit:
        """Light the one at ``index``; return what came of it."""
        if index in self.lit:
            return Lit.AGAIN
        self.lit.add(index)
        if len(self.lit) < self.count:
            return Lit.NEW
        self.clear()
        return Lit.ALL

    def clear(self) -> None:
        """Put them all out."""
        self.lit.clear()
