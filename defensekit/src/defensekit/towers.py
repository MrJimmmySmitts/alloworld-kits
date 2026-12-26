"""Towers, described: a :class:`Kind` is what one costs and does, a :class:`Tower` one that stands.

A game writes its towers down and builds none of them::

    SPIT = Shoot(key="fireball", name="Fireball")
    EMBER = Kind("ember", "Ember", 200, ShotStats(reach=3.6, wait=0.6), does=SPIT, paths=Paths((
        (Tier("Quick spit", 140, "Spits faster", (times(wait=0.7),)),
         Tier("Twin flame", 320, "Two at once", (sets(shots=2),))),
        (Tier("Keen eyes", 120, "Further, and sees more", (adds(reach=1.0), sets(keen=True))),),
    )))

* What it does is its numbers (:mod:`defensekit.stats`) and the
  :class:`~arcadekit.actions.Action` it ``does`` with them each time it's ready: shooting, one
  of :mod:`defensekit.attacks`, or a game's own.
* Each :class:`~defensekit.tiers.Tier` says what buying it changes: numbers that become something
  (:func:`~defensekit.stats.sets`), go up (:func:`~defensekit.stats.adds`) or are multiplied
  (:func:`~defensekit.stats.times`). They're applied the first
  path's then the second's, each in the order it's bought.
* Its price, and all its tiers', come back in part when it's sold (:attr:`Tower.worth`).

A kind whose tiers change a number it hasn't got, or that does something its numbers don't do for,
is refused when it's made, not in the middle of a game. No toolkit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from arcadekit.actions import Action, Shoot
from arcadekit.entities import Entity
from arcadekit.vector import Vec
from defensekit.stats import ShotStats, Stats
from defensekit.targeting import Aim
from defensekit.tiers import Levels, Paths, Shut, Tier
from defensekit.track import Track

SELL_BACK = 0.7
"""The share of all a tower cost that selling it brings back, unless its kind says."""
DOWN = Vec(0.0, 1.0)
NO_PATHS = Paths(())


S = TypeVar("S", bound=Stats)
S_co = TypeVar("S_co", bound=Stats, covariant=True)


@dataclass(frozen=True)
class Kind(Generic[S_co]):
    """One kind of tower: its price, its numbers, what it does with them, and its upgrades."""

    key: str
    name: str
    cost: int
    base: S_co
    words: str = ""  # what it does, for its card
    does: Action[Any, Any] | None = None  # each time it's ready (nothing: it doesn't fight)
    paths: Paths = NO_PATHS
    level: int = 1  # the player's, it can be placed from
    radius: float = 0.6
    aims: bool = True  # at one foe, so its aim can be changed (else at all round it)
    back: float = SELL_BACK

    def __post_init__(self) -> None:
        """Try what it does, and every tier.

        Raises:
            ValueError: if it hasn't the numbers for what it does, or for what a tier changes.
        """
        needs = ShotStats if isinstance(self.does, Shoot) else getattr(self.does, "needs", Stats)
        if not isinstance(self.base, needs):
            why = f"{self.key!r} needs {needs.__name__} for what it does"
            raise ValueError(why)  # noqa: TRY004 - one error for whatever's wrong with a kind
        for path, tiers in enumerate(self.paths.paths):
            levels = tuple(len(tiers) if n == path else 0 for n in range(len(self.paths.paths)))
            try:
                self.stats(levels)
            except (AttributeError, TypeError) as error:
                raise ValueError(f"a tier of {self.key!r} can't be applied: {error}") from error

    def stats(self, levels: Levels) -> S_co:
        """Return its numbers with the tiers at ``levels`` bought."""
        stats = self.base
        for tiers, level in zip(self.paths.paths, levels, strict=True):
            for tier in tiers[:level]:
                for change in tier.changes:
                    stats = change(stats)
        return stats

    def worth(self, levels: Levels) -> int:
        """Return what selling one with ``levels`` bought brings back."""
        return int((self.cost + self.paths.spent(levels)) * self.back)


@dataclass(eq=False)
class Tower(Entity, Generic[S]):
    """One tower on the field: where it stands, what's been bought, and its aim."""

    kind: Kind[S]
    position: Vec
    number: int = 0  # in the order placed
    levels: Levels = ()
    aim: Aim = Aim.FIRST
    waiting: int = 0  # steps until it's ready
    facing: Vec = DOWN  # the way it last aimed, for the drawing
    beaten: int = 0  # the layers it has beaten
    aided: bool = False  # whether another is strengthening it
    stats: S = field(init=False)
    _road: tuple[Track, float, tuple[float, ...]] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        """Start with nothing bought, unless told otherwise."""
        self.radius = self.kind.radius
        self.levels = self.levels or self.kind.paths.start
        self.stats = self.kind.stats(self.levels)

    def shut(self, path: int) -> Shut | None:
        """Return why the next tier on ``path`` can't be bought (``None``: it can)."""
        return self.kind.paths.shut(self.levels, path)

    def next(self, path: int) -> Tier | None:
        """Return the next tier to buy on ``path`` (``None``: none can be)."""
        return self.kind.paths.next(self.levels, path)

    def buy(self, path: int) -> None:
        """Buy the next tier on ``path`` (its price is the caller's to take).

        (For one in a battle, :meth:`~defensekit.battle.Battle.upgrade`: its help changes too.)

        Raises:
            ValueError: if it can't be (:meth:`shut` says why).
        """
        self.levels = self.kind.paths.raised(self.levels, path)
        self.stats = self.kind.stats(self.levels)

    def turn(self) -> None:
        """Change its aim to the next, if it aims at one foe."""
        if self.kind.aims:
            self.aim = self.aim.next()

    @property
    def tiers(self) -> int:
        """Return how many tiers it has, all told."""
        return sum(self.levels)

    @property
    def worth(self) -> int:
        """Return what selling it brings back."""
        return self.kind.worth(self.levels)

    def road(self, track: Track) -> tuple[float, ...]:
        """Return how far along ``track`` each spot in its reach is, for leaving things on it."""
        kept, reach = self._road, self.stats.reach
        if kept is None or kept[0] is not track or kept[1] != reach:
            kept = self._road = (track, reach, track.within(self.position, reach))
        return kept[2]
