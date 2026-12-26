"""Foes in layers, walking a road: :class:`Rank`, :class:`Ladder`, :class:`Foe` and :class:`Horde`.

A foe's :class:`Rank` says how fast it walks, how many hits it takes
(``toughness``) and what it ``becomes`` when they're spent: the ranks under it,
which walk on from where it fell. A rider unhorsed is a knight on foot; a knight
beaten is a squire. A :class:`Ladder` holds a game's ranks, checks every rank
named is one of them (and none becomes itself), and counts a rank's
:meth:`~Ladder.harm` (its layers: what it costs to let it through) and
:meth:`~Ladder.hits` (every hit it takes to beat it all).

A :class:`Horde` is the foes on a :class:`~defensekit.track.Track`: added at its
start, moved along it each step (slowed or stunned for a while), struck
(:meth:`Horde.hit`, a hit's extra damage carrying into the rank beneath), and let
through at its end. Each foe has a ``number``, in the order it came, so foes as
far along keep a steady order. No toolkit.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from dataclasses import dataclass, field, replace

from arcadekit.conditions import Slow, Status, Stun, effects, pace
from arcadekit.core import per_step
from arcadekit.effects import Effects
from arcadekit.entities import Entity, in_reach
from arcadekit.vector import Vec
from defensekit.following import Follow
from defensekit.track import Track

SPREAD = 0.35
"""How far behind each other, in units, the ranks a beaten foe becomes walk on."""


@dataclass(frozen=True)
class Rank:
    """One kind of foe: how fast it walks, how many hits it takes, and what it becomes."""

    key: str
    speed: float  # units a second
    toughness: int = 1  # hits it takes before it becomes what's under it
    becomes: tuple[str, ...] = ()  # the ranks left when it's beaten (none: it's gone)
    tags: frozenset[str] = frozenset()  # a game's own marks
    shrugs: frozenset[str] = frozenset()  # the kinds of harm that do nothing to it: fire, ...
    hidden: bool = False  # only a keen tower aims at it


class Ladder:
    """A game's ranks, by key, each checked to become only ranks that are here."""

    def __init__(self, ranks: Iterable[Rank]) -> None:
        """Hold ``ranks``.

        Raises:
            ValueError: if two share a key, one becomes a rank that isn't here, one
                becomes itself (by any way down), or one takes no hits.
        """
        self.ranks: dict[str, Rank] = {}
        for rank in ranks:
            if rank.key in self.ranks:
                raise ValueError(f"two ranks are called {rank.key!r}")
            if rank.toughness < 1:
                raise ValueError(f"{rank.key!r} must take a hit at least")
            self.ranks[rank.key] = rank
        for rank in self.ranks.values():
            for under in rank.becomes:
                if under not in self.ranks:
                    raise ValueError(f"{rank.key!r} becomes {under!r}, which isn't a rank")
        self._harm: dict[str, int] = {}
        self._hits: dict[str, int] = {}
        for key in self.ranks:
            self._count(key, ())

    def _count(self, key: str, above: tuple[str, ...]) -> None:
        if key in above:
            raise ValueError(f"{key!r} becomes itself")
        if key in self._harm:
            return
        rank = self.ranks[key]
        for under in rank.becomes:
            self._count(under, (*above, key))
        self._harm[key] = 1 + sum(self._harm[under] for under in rank.becomes)
        self._hits[key] = rank.toughness + sum(self._hits[under] for under in rank.becomes)

    def __getitem__(self, key: str) -> Rank:
        """Return the rank called ``key``."""
        return self.ranks[key]

    def __contains__(self, key: object) -> bool:
        """Return whether ``key`` is one of the ranks."""
        return key in self.ranks

    def harm(self, key: str) -> int:
        """Return the layers in rank ``key``: itself and every rank beneath it."""
        return self._harm[key]

    def hits(self, key: str) -> int:
        """Return every hit it takes to beat rank ``key`` and everything it becomes."""
        return self._hits[key]

    def paced(self, share: float) -> Ladder:
        """Return the same ranks, each walking at ``share`` of its speed (2: twice as fast)."""
        return Ladder(replace(rank, speed=rank.speed * share) for rank in self.ranks.values())


@dataclass(eq=False)
class Foe(Entity):
    """One foe on the road: its rank, its walk along it, and the hits it has left."""

    rank: Rank
    walk: Follow
    health: int
    position: Vec
    number: int
    effects: Effects[Hashable] = field(default_factory=effects)

    @property
    def distance(self) -> float:
        """Return how far along the road it is."""
        return self.walk.distance

    @distance.setter
    def distance(self, distance: float) -> None:
        self.walk.distance = distance

    @property
    def spot(self) -> Vec:
        """Return its position, by the name games had for it first."""
        return self.position

    @property
    def key(self) -> str:
        """Return its rank's key."""
        return self.rank.key

    @property
    def stunned(self) -> bool:
        """Return whether it's standing stunned."""
        return self.effects.on(Status.STUNNED)

    @property
    def slowed(self) -> bool:
        """Return whether it's slowed (or will be, once it isn't stunned)."""
        return self.effects.on(Status.SLOWED)

    @property
    def pace(self) -> float:
        """Return the share of its speed it walks at now: none of it, stunned."""
        return 0.0 if self.stunned else pace(self.effects)

    @property
    def slow(self) -> float:
        """Return the share of its speed it's slowed to (1: it isn't), stunned or not."""
        return pace(self.effects)

    def slow_down(self, share: float, steps: int) -> None:
        """Slow it to ``share`` of its speed for ``steps`` (the stronger slow wins)."""
        self.effects.put(Slow(steps, share))

    def stun(self, steps: int) -> None:
        """Stand it still for ``steps`` (a longer stun already on stays)."""
        self.effects.put(Stun(steps))

    def has(self, tag: str) -> bool:
        """Return whether its rank is marked ``tag``."""
        return tag in self.rank.tags


@dataclass(frozen=True)
class Struck:
    """What a hit did: the layers it beat, the foes it left behind, and whether it's gone."""

    beaten: int = 0
    left: tuple[Foe, ...] = ()
    gone: bool = False


@dataclass
class Horde:
    """The foes walking ``track``, of ``ladder``'s ranks."""

    track: Track
    ladder: Ladder
    foes: list[Foe] = field(default_factory=list)
    _count: int = 0

    def add(self, key: str, distance: float = 0.0) -> Foe:
        """Put a foe of rank ``key`` on the road, ``distance`` along (its start, by default)."""
        rank = self.ladder[key]
        self._count += 1
        walk = Follow(self.track, distance)
        foe = Foe(rank, walk, rank.toughness, walk.spot, self._count)
        self.foes.append(foe)
        return foe

    def step(self) -> list[Foe]:
        """Walk every foe a step; return the ones that reached the end (no longer here)."""
        through = []
        for foe in self.foes:
            if foe.stunned:
                foe.effects.tick(Status.STUNNED)  # (a slow waits till it walks again)
                continue
            spot = foe.walk.along(per_step(foe.rank.speed) * foe.pace)
            foe.effects.tick()
            if foe.walk.done:
                through.append(foe)
            else:
                foe.position = spot
        if through:
            self.foes = [foe for foe in self.foes if foe not in through]
        return through

    def hit(self, foe: Foe, damage: int) -> Struck:
        """Strike ``foe`` for ``damage``: what's left over beats the ranks beneath it too.

        A beaten foe is replaced by what its rank becomes, a little apart along the
        road behind it, slowed and stunned as it was; the hit's extra damage goes on
        into the first.
        A foe no longer here takes nothing.
        """
        if foe not in self.foes or damage <= 0:
            return Struck(gone=foe not in self.foes)
        foe.health -= damage
        if foe.health > 0:
            return Struck()
        extra = -foe.health
        index = self.foes.index(foe)
        self.foes.pop(index)
        beaten = 1
        left: list[Foe] = []
        for n, key in enumerate(foe.rank.becomes):
            under = self.add(key, max(foe.distance - n * SPREAD, 0.0))
            self.foes.pop()  # (it goes where the beaten foe was, below)
            self.foes.insert(index + n, under)
            under.effects = foe.effects.copied()
            left.append(under)
        if left and extra:
            deeper = self.hit(left[0], extra)
            beaten += deeper.beaten
            left = [*deeper.left, *left[1:]] if deeper.gone else left
        return Struck(beaten, tuple(left), gone=True)

    def strength(self, foe: Foe) -> int:
        """Return the hits it would take to beat ``foe`` and all it becomes."""
        return self.ladder.hits(foe.key) - (foe.rank.toughness - foe.health)

    def within(self, spot: Vec, reach: float) -> list[Foe]:
        """Return the foes ``reach`` or nearer to ``spot``, the farthest along first."""
        near = in_reach(self.foes, spot, reach)
        return sorted(near, key=lambda foe: (-foe.distance, foe.number))

    @property
    def clear(self) -> bool:
        """Return whether no foe is on the road."""
        return not self.foes
