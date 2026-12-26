"""What a player has just done, for goals to count and combos to watch for (no toolkit).

A :class:`Deed` is its kind (``"monster"``) and which one (the second: 1). The kinds are the
game's own. The game says each as it happens, to its :mod:`~arcadekit.goals` and its
:mod:`~arcadekit.combos` alike, and neither needs to know what a monster is.
"""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass


@dataclass(frozen=True)
class Deed:
    """One thing done: struck, lit, jumped, cast."""

    kind: str
    which: Hashable = None  # of its kind, where there are several

    def matches(self, wanted: str | Deed) -> bool:
        """Return whether it's what's ``wanted``: any of a kind, or one deed exactly."""
        return self == wanted if isinstance(wanted, Deed) else self.kind == wanted
