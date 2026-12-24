r"""Which foe a tower aims at: an :class:`Aim`, :func:`pick`, and :func:`chain`, a leaping strike.

A tower picks among the foes within its reach, by its aim: the **first** (the
farthest along the road, nearest getting through), the **last**, the
**strong**\ est (the most hits left in it and all it becomes) or the **close**\ st.
A tie goes to the one farther along, then the one that came first, so a game
always picks the same. ``sees`` leaves out the foes a tower can't see (a game's
hidden ones, say). No toolkit.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum

from arcadekit.vector import Vec
from defensekit.foes import Foe, Horde


class Aim(Enum):
    """What a tower aims at first."""

    FIRST = "first"
    LAST = "last"
    STRONG = "strong"
    CLOSE = "close"

    @property
    def label(self) -> str:
        """Return its name, as a button says it."""
        return self.value.capitalize()

    def next(self) -> Aim:
        """Return the aim after it, round again after the last."""
        order = list(Aim)
        return order[(order.index(self) + 1) % len(order)]


def _always(foe: Foe) -> bool:
    del foe
    return True


def pick(
    horde: Horde,
    origin: Vec,
    reach: float,
    aim: Aim = Aim.FIRST,
    sees: Callable[[Foe], bool] = _always,
) -> Foe | None:
    """Return the foe a tower at ``origin`` aims at, within ``reach`` (``None``: none there)."""
    near = [foe for foe in horde.within(origin, reach) if sees(foe)]
    if not near:
        return None
    if aim is Aim.FIRST:
        return near[0]  # (within() puts the farthest along first)
    if aim is Aim.LAST:
        return min(near, key=lambda foe: (foe.distance, -foe.number))
    if aim is Aim.STRONG:
        return max(near, key=lambda foe: (horde.strength(foe), foe.distance, -foe.number))
    return min(near, key=lambda foe: ((foe.position - origin).length, -foe.distance, foe.number))


def chain(
    horde: Horde,
    first: Foe,
    leaps: int,
    reach: float,
    sees: Callable[[Foe], bool] = _always,
) -> list[Foe]:
    """Return ``first`` and up to ``leaps`` more, each the nearest unstruck foe to the last.

    Each leap goes no farther than ``reach``: a bolt of lightning, from foe to foe.
    """
    struck = [first]
    while len(struck) <= leaps:
        last = struck[-1]
        near = [
            foe for foe in horde.within(last.position, reach) if foe not in struck and sees(foe)
        ]  # fmt: skip
        if not near:
            break
        here = last.position
        struck.append(min(near, key=lambda foe: ((foe.position - here).length, foe.number)))
    return struck
