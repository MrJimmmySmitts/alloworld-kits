r"""Something that builds up, level by level, until it's let go: a :class:`Buildup` (no toolkit).

Heat, pressure, a temper: a game calls :meth:`Buildup.step` for each step it builds in, acts by
its :attr:`~Buildup.level`, and :meth:`~Buildup.clear`\ s it when the cause is gone. The player
may be able to let it off early, with :meth:`Buildup.vent`, so many times::

    heat = Buildup(seconds=2, most=3, vents=3)
    heat.step()
    damage = 1 + heat.level

A :class:`~arcadekit.powers.Power` is the other way about: it waits, full, to be used.
"""

from __future__ import annotations

from arcadekit.core import steps


class Buildup:
    """A level that rises with time."""

    def __init__(self, seconds: float, most: int, *, vents: int = 0) -> None:
        """Rise a level every ``seconds``, to ``most``; it can be let off ``vents`` times."""
        self.every = max(steps(seconds), 1)
        self.most = most
        self.vents = vents  # left
        self.held = 0  # steps since it was last let go

    @property
    def level(self) -> int:
        """Return its level now: 0, just let go, to the most."""
        return min(self.held // self.every, self.most)

    @property
    def share(self) -> float:
        """Return how far it is to its most, 0 to 1."""
        return min(self.held / (self.every * self.most), 1.0) if self.most else 1.0

    def step(self) -> None:
        """Build up for a step."""
        self.held += 1

    def clear(self) -> None:
        """Let it all go, at no cost."""
        self.held = 0

    def vent(self) -> bool:
        """Let it all go early, if it's risen at all and may be; return whether it was."""
        if not self.level or not self.vents:
            return False
        self.vents -= 1
        self.clear()
        return True
