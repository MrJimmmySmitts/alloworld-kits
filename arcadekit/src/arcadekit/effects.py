"""Timed effects counted in a game's fixed steps: buffs, shields, stuns (no toolkit).

Each effect is known by a key of the game's own (an enum member, say) and lasts a
number of steps; :meth:`Effects.tick`, called once a step, counts every effect down
and ends those that run out. An effect may also carry charges (a shield's blocks):
:meth:`Effects.use` spends one, and the effect ends with the last, even with steps
left. Counting in steps, not seconds, keeps a game's replays exact.

It came from Expeditions' pickups (2026-12-09).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from typing import Generic, TypeVar

from arcadekit.core import STEPS_A_SECOND

K = TypeVar("K", bound=Hashable)


class Effects(Generic[K]):
    """The effects on something now, with the steps (and charges) each has left."""

    def __init__(self) -> None:
        """Start with none."""
        self.left: dict[K, int] = {}
        self.charges: dict[K, int] = {}

    def start(self, key: K, steps: int, charges: int = 0) -> None:
        """Start ``key``'s effect afresh for ``steps``, with ``charges`` to use (0: none)."""
        if steps <= 0:
            return
        self.left[key] = steps
        if charges > 0:
            self.charges[key] = charges
        else:
            self.charges.pop(key, None)

    def tick(self) -> None:
        """Count every effect down a step, ending those that run out."""
        for key in list(self.left):
            self.left[key] -= 1
            if self.left[key] <= 0:
                self.end(key)

    def on(self, key: K) -> bool:
        """Return whether ``key``'s effect is on now."""
        return key in self.left

    def use(self, key: K) -> bool:
        """Spend one of ``key``'s charges, if it's on; return whether it was on.

        An effect with no charges is only checked; one with charges ends with the last.
        """
        if not self.on(key):
            return False
        if key in self.charges:
            self.charges[key] -= 1
            if self.charges[key] <= 0:
                self.end(key)
        return True

    def charges_left(self, key: K) -> int:
        """Return the charges ``key``'s effect has left (0 if it's off or has none)."""
        return self.charges.get(key, 0)

    def seconds_left(self, key: K) -> int:
        """Return the whole seconds ``key``'s effect has left, rounded up (0 if it's off)."""
        return -(-self.left.get(key, 0) // STEPS_A_SECOND)

    def shown(self, order: Iterable[K]) -> list[tuple[K, int]]:
        """Return each effect on, in ``order``, with the whole seconds it has left."""
        return [(key, self.seconds_left(key)) for key in order if key in self.left]

    def end(self, key: K) -> None:
        """End ``key``'s effect now (nothing, if it's off)."""
        self.left.pop(key, None)
        self.charges.pop(key, None)
