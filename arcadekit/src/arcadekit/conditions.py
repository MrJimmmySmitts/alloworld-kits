"""The usual effects of a fight: guarded, stunned, burning, slowed and shielded (no toolkit).

Each is an :class:`~arcadekit.effects.Effect` of a :class:`Status`, on a
:class:`~arcadekit.combat.Fighter` or anything else that has
:class:`~arcadekit.effects.Effects`. What a guard, a stun or a shield means is up to what looks
for it: :func:`arcadekit.combat.hurt` lands nothing on the guarded, and has a shield take the hit.

A game adds its own kinds beside these, each with a key of its own.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum

from arcadekit.core import steps
from arcadekit.effects import Effect, Effects, Host, Wearing

BURN_EVERY = 0.5
"""Seconds between the hurts of a burning fighter."""


class Status(Enum):
    """The kinds of effect here."""

    GUARD = "guarded"  # just hurt: nothing more lands for a moment
    STUNNED = "stunned"  # knocked back: it can't move of its own accord
    BURNING = "burning"  # hurt a little every BURN_EVERY until it's out
    SLOWED = "slowed"  # it goes at a share of its own speed
    SHIELDED = "shielded"  # the next hit does nothing


class Guard(Effect):
    """Nothing lands on them."""

    key = Status.GUARD


class Stun(Effect):
    """They can't move of their own accord."""

    key = Status.STUNNED


@dataclass
class Burn(Wearing):
    """They're alight: hurt every :data:`BURN_EVERY`, the first after one wait."""

    key = Status.BURNING

    by: object = None  # whose doing it is, for the game to credit

    def due(self) -> bool:
        """Return whether it hurts this step."""
        return self.left % steps(BURN_EVERY) == 1

    def harms(self, host: Host) -> Iterable[tuple[int, object]]:
        """Return what a burn takes from ``host``."""
        return ((host.burns, self.by),)


@dataclass
class Slow(Effect):
    """They go at a ``share`` (0 to 1) of their own speed."""

    key = Status.SLOWED

    share: float = 0.5

    def __post_init__(self) -> None:
        """Keep the share a share."""
        self.share = min(max(self.share, 0.0), 1.0)

    def meet(self, newer: Effect) -> Effect:
        """Return the stronger slow, or of two as strong, the one that lasts longer."""
        if isinstance(newer, Slow) and newer.share != self.share:
            return newer if newer.share < self.share else self
        return super().meet(newer)


class Shield(Effect):
    """It takes hits for them: as many as its charges."""

    key = Status.SHIELDED

    @classmethod
    def until_hit(cls, hits: int = 1) -> Shield:
        """Return one that lasts till it has taken ``hits``."""
        return cls(0, charges=hits, endless=True)


KINDS: Mapping[Hashable, Callable[[int], Effect]] = {
    Status.GUARD: Guard,
    Status.STUNNED: Stun,
    Status.BURNING: Burn,
    Status.SLOWED: Slow,
    Status.SHIELDED: Shield,
}
"""What each status is, started by its key (:meth:`~arcadekit.effects.Effects.start`)."""


def effects() -> Effects[Hashable]:
    """Return no effects yet, for someone these can be put on."""
    return Effects(KINDS)


def pace(on: Effects[Hashable]) -> float:
    """Return the share of their speed whoever these effects are ``on`` goes at."""
    slow = on.get(Status.SLOWED)
    return slow.share if isinstance(slow, Slow) else 1.0
