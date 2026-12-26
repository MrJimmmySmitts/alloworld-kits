"""How fast the ball goes, and what speeds it up (no toolkit).

A :class:`Pace` has the ball's speeds, slowest first. Each reason it's given to speed up takes it
one on, once only: so many hits (counted here), or whatever the game says, by name.
"""

from __future__ import annotations

from collections.abc import Sequence


class Pace:
    """A ball's speed, in units a second, from slowest to fastest as reasons come."""

    def __init__(self, speeds: Sequence[float], at_hits: Sequence[int] = ()) -> None:
        """Start at the first of ``speeds``, to go up one after each number of ``at_hits``.

        Raises:
            ValueError: if there are no speeds.
        """
        if not speeds:
            raise ValueError("A ball needs a speed")
        self.speeds = tuple(speeds)
        self.at_hits = tuple(at_hits)
        self.hits = 0
        self.reasons: set[str] = set()

    @property
    def speed(self) -> float:
        """Return the speed now, in units a second (the fastest, however many the reasons)."""
        return self.speeds[min(len(self.reasons), len(self.speeds) - 1)]

    def hit(self) -> None:
        """Count a hit, which may be one that speeds it up."""
        self.hits += 1
        for count in self.at_hits:
            if self.hits >= count:
                self.quicken(str(count))

    def quicken(self, reason: str) -> None:
        """Speed up one, unless ``reason`` already has."""
        self.reasons.add(reason)
