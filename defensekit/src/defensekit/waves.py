"""Waves of foes: :class:`Group`, :class:`Wave`, and the :class:`Spawner` that sends one in.

A wave is groups of one rank each: so many of them, so many seconds apart,
starting so long into the wave. :meth:`Wave.schedule` lays them out step by step
(arcadekit's fixed steps); a :class:`Spawner` walks through that, saying which
ranks come in on each step, until the wave's last foe has. Groups may overlap,
so a wave can mix its ranks. No toolkit.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from arcadekit.core import steps


@dataclass(frozen=True)
class Group:
    """``count`` foes of rank ``rank``, ``gap`` seconds apart, the first ``start`` seconds in."""

    rank: str
    count: int
    gap: float = 1.0
    start: float = 0.0

    @property
    def ends(self) -> float:
        """Return how many seconds into the wave its last foe comes."""
        return self.start + self.gap * max(self.count - 1, 0)


@dataclass(frozen=True)
class Wave:
    """The groups that make one wave."""

    groups: tuple[Group, ...]

    @classmethod
    def of(cls, *groups: Group) -> Wave:
        """Return the wave of ``groups``."""
        return cls(tuple(groups))

    @property
    def foes(self) -> int:
        """Return how many foes come in, all told (not counting what they become)."""
        return sum(max(group.count, 0) for group in self.groups)

    @property
    def seconds(self) -> float:
        """Return how long it takes for the last foe to come in."""
        return max((group.ends for group in self.groups if group.count > 0), default=0.0)

    def schedule(self) -> tuple[tuple[int, str], ...]:
        """Return (step, rank) for each foe, in the order they come in (a tie: group order)."""
        due = [
            (steps(group.start + n * group.gap), index, group.rank)
            for index, group in enumerate(self.groups)
            for n in range(max(group.count, 0))
        ]
        return tuple((tick, rank) for tick, _index, rank in sorted(due))


@dataclass
class Spawner:
    """Sends in one wave, step by step."""

    wave: Wave
    ticks: int = 0
    _due: tuple[tuple[int, str], ...] = field(init=False, repr=False)
    _next: int = field(default=0, init=False, repr=False)

    def __post_init__(self) -> None:
        """Lay the wave out in steps."""
        self._due = self.wave.schedule()

    def step(self) -> list[str]:
        """Return the ranks that come in on this step, then move on a step."""
        come = []
        while self._next < len(self._due) and self._due[self._next][0] <= self.ticks:
            come.append(self._due[self._next][1])
            self._next += 1
        self.ticks += 1
        return come

    @property
    def done(self) -> bool:
        """Return whether every foe of the wave has come in."""
        return self._next >= len(self._due)

    @property
    def left(self) -> int:
        """Return how many foes are still to come in."""
        return len(self._due) - self._next
