"""Something dragged about the screen, and what it's dropped on (no toolkit).

:class:`Carried` is what's in hand, held where it was picked up. Let go, it goes to whichever
place it covers most of those that take it (:func:`landing`), so nobody has to aim.

arcadekit's game says when: :meth:`~arcadekit.core.ArcadeGame.grabbed`, ``aimed``, ``dropped``
and ``lost``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Generic, TypeVar

from arcadekit.vector import Vec
from hudkit.place import Box

T = TypeVar("T")
P = TypeVar("P")


@dataclass(frozen=True)
class Carried(Generic[T]):
    """``what`` is carried, ``held`` that far in from its top left corner."""

    what: T
    held: Vec

    def corner(self, pointer: Vec) -> Vec:
        """Return where its top left corner is, with the pointer there."""
        return pointer - self.held


def landing(box: Box, places: Iterable[tuple[P, Box]], takes: Callable[[P], bool]) -> P | None:
    """Return which of ``places`` what's in ``box`` goes to if it's let go (``None``: none).

    It's the one it covers most, of those it touches that take it (the first, if two are level).
    """
    best, most = None, 0.0
    for place, its in places:
        covered = box.shared(its)
        if covered > most and takes(place):
            best, most = place, covered
    return best
