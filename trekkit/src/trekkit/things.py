"""What's in the way: a :class:`Kind` of thing, described, and a :class:`Thing` standing.

One description does for them all, by what's said of it::

    BOULDER = Kind("#", "Boulder")                                    # never breaks
    CACHE = Kind("c", "Cache", 2, leaves=Leaves(BREAD, 1 / 3))        # bash it open
    CHEST = Kind("C", "Chest", locked=True, worth=20, leaves=Leaves(FEAST))
    KEY = Kind("k", "Key", solid=False, keys=1)                       # walked over
    VINES = Kind("~", "Vines", solid=False, slows=4)
    WOLF = Kind("w", "Wolf", 1, worth=1, walk=Wander, every=45)       # gets about
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from arcadekit.paths import Cell
from trekkit.pickups import Pickup
from trekkit.walks import Walk


@dataclass(frozen=True)
class Leaves:
    """What something may leave where it stood."""

    pickup: Pickup
    chance: float = 1.0


@dataclass(frozen=True)
class Kind:
    """A kind of thing."""

    mark: str  # what stands for it on a map: one character
    name: str
    health: int | None = None  # the damage it takes to break (``None``: it never does)
    toughness: int = 0  # a hit under this does it no harm
    solid: bool = True  # whether the party runs into it (it walks over the rest, and they're gone)
    locked: bool = False  # whether it's opened with a key, and never harms who bumps it
    worth: int = 0  # points for breaking or opening it
    leaves: Leaves | None = None
    keys: int = 0  # keys it gives, walked over
    slows: int = 0  # moves it slows the party for, walked over
    walk: Callable[[], Walk] | None = None  # how it gets about, if it does
    every: int = 0  # the steps between its moves

    def __post_init__(self) -> None:
        """Check it.

        Raises:
            ValueError: if it gets about, but how often isn't said.
        """
        if self.walk is not None and self.every < 1:
            raise ValueError(f"{self.name}: how often does it move?")

    @property
    def walks(self) -> bool:
        """Return whether it gets about."""
        return self.walk is not None


@dataclass
class Thing:
    """One of a kind, at ``cell``, with the health it has left and its own walk."""

    kind: Kind
    cell: Cell
    health: int = 0
    walk: Walk | None = field(default=None)

    def __post_init__(self) -> None:
        """Start whole, going about as its kind does, unless given."""
        self.health = self.health or self.kind.health or 0
        if self.walk is None and self.kind.walk is not None:
            self.walk = self.kind.walk()

    @property
    def resting(self) -> bool:
        """Return whether it has just bitten, and can't again yet."""
        return self.walk is not None and self.walk.rest > 0

    def harm(self, damage: int) -> bool:
        """Take a hit of ``damage``; return whether that broke it.

        One under its toughness does nothing; any other does at least 1.
        """
        if self.kind.health is None or damage < self.kind.toughness:
            return False
        self.health -= max(damage, 1)
        return self.health <= 0
