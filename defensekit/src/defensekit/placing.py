"""Where a tower may stand: on the field, off every road, and not on another tower (no toolkit).

:func:`blocked` says what's in the way of a tower ``radius`` across at a spot, or
``None`` if it may stand there: a game words the reason (:class:`Blocked`) as it
likes, and draws the spot red while it's in the way.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum

from arcadekit.vector import Vec
from defensekit.track import Track

Area = tuple[float, float, float, float]
"""A field, in a game's units: left, top, right, bottom."""


class Blocked(Enum):
    """What's in a tower's way."""

    OUTSIDE = "outside"  # not wholly on the field
    ROAD = "road"  # on a road
    CROWDED = "crowded"  # on another tower, or something else that stands there


def blocked(
    spot: Vec,
    radius: float,
    *,
    field: Area,
    roads: Iterable[Track],
    road_width: float,
    others: Iterable[tuple[Vec, float]] = (),
) -> Blocked | None:
    """Return what's in the way of a tower ``radius`` across at ``spot`` (``None``: nothing).

    ``road_width`` is how wide each road is; ``others`` are the spots and radii of
    what already stands on the field.
    """
    left, top, right, bottom = field
    if not (
        left + radius <= spot.x <= right - radius and top + radius <= spot.y <= bottom - radius
    ):
        return Blocked.OUTSIDE
    if any(road.gap(spot) < road_width / 2 + radius for road in roads):
        return Blocked.ROAD
    if any((spot - where).length < radius + size for where, size in others):
        return Blocked.CROWDED
    return None
