"""How a player's level comes from experience, and a game's stats grow with it (no dependencies).

:class:`Levels` is the curve every AlloWorld game uses: each level takes ``step``
more experience than the last (``step``, then ``2 * step`` more, then ``3 * step``
more...), up to a ``top`` level. :class:`Progress` is a player's place on it.

Level 1 gives the plain stats (all 0), which can play every level. Each level
above it raises one stat, in turn (:func:`raise_in_turn`), skipping a stat
already at its most. Nothing is bought, picked within a run or used up, so the
same level always plays the same.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Levels:
    """A level curve: level 2 takes ``step`` experience, each next ``step`` more than the last."""

    step: int
    top: int
    """The highest level (more would change nothing)."""

    def xp_for(self, level: int) -> int:
        """Return the experience it takes to reach ``level`` (none for level 1 or below)."""
        steps = max(min(level, self.top) - 1, 0)
        return self.step * steps * (steps + 1) // 2

    def level_for(self, xp: int) -> int:
        """Return the level ``xp`` experience reaches."""
        level = 1
        while level < self.top and xp >= self.xp_for(level + 1):
            level += 1
        return level


@dataclass(frozen=True)
class Progress:
    """Where a player is on ``levels``: their experience, level, and how far into the next."""

    levels: Levels
    xp: int

    @property
    def level(self) -> int:
        """Return the level the experience reaches."""
        return self.levels.level_for(self.xp)

    @property
    def top(self) -> bool:
        """Return whether the player is at the highest level."""
        return self.level >= self.levels.top

    @property
    def into(self) -> tuple[int, int]:
        """Return (experience into this level, what the next takes); (0, 0) at the top."""
        if self.top:
            return 0, 0
        start = self.levels.xp_for(self.level)
        return self.xp - start, self.levels.xp_for(self.level + 1) - start


def raise_in_turn(level: int, order: Sequence[str], most: Mapping[str, int]) -> dict[str, int]:
    """Return each stat's points at ``level``, raised in ``order``, up to ``most``."""
    points = dict.fromkeys(order, 0)
    left = max(level - 1, 0)
    turn = 0
    while left and any(points[name] < most[name] for name in order):
        name = order[turn % len(order)]
        turn += 1
        if points[name] < most[name]:
            points[name] += 1
            left -= 1
    return points
