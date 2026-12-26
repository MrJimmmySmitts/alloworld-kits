"""The road foes walk: a :class:`Track`, a line through points (no toolkit).

Foes on a track are known by how far along it they are (a ``distance``, in the
game's units from its start); :meth:`Track.at` turns that into a spot, and
:meth:`Track.heading` into the way they face. :meth:`Track.gap` is how far a spot
is from the road, for keeping towers off it, and :meth:`Track.nearest` how far
along the road the spot nearest it lies, for dropping something on it.
:meth:`Track.transposed` swaps across and down, so a map laid out wide can stand
upright on a phone.
"""

from __future__ import annotations

import bisect
from collections.abc import Iterable
from dataclasses import dataclass, field

from arcadekit.vector import Vec


def _as_vec(point: Vec | tuple[float, float]) -> Vec:
    return point if isinstance(point, Vec) else Vec(float(point[0]), float(point[1]))


@dataclass(frozen=True)
class Track:
    """A road through ``points``, in order, from where foes come in to where they're headed.

    Raises:
        ValueError: if it has fewer than two points, or two in a row are the same.
    """

    points: tuple[Vec, ...]
    _starts: tuple[float, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Measure how far along each point is."""
        if len(self.points) < 2:
            raise ValueError("a track needs two points or more")
        starts = [0.0]
        for a, b in zip(self.points, self.points[1:], strict=False):
            piece = (b - a).length
            if piece == 0:
                raise ValueError(f"the track stops at {a} (two points in a row are the same)")
            starts.append(starts[-1] + piece)
        object.__setattr__(self, "_starts", tuple(starts))

    @classmethod
    def of(cls, points: Iterable[Vec | tuple[float, float]]) -> Track:
        """Return the track through ``points``: vectors, or (x, y) pairs."""
        return cls(tuple(_as_vec(point) for point in points))

    @property
    def length(self) -> float:
        """Return how long the road is, start to end."""
        return self._starts[-1]

    @property
    def start(self) -> Vec:
        """Return where foes come in."""
        return self.points[0]

    @property
    def end(self) -> Vec:
        """Return where they're headed."""
        return self.points[-1]

    def _piece(self, distance: float) -> int:
        """Return the index of the piece ``distance`` along lies on (clamped to the road)."""
        index = bisect.bisect_right(self._starts, distance) - 1
        return min(max(index, 0), len(self.points) - 2)

    def at(self, distance: float) -> Vec:
        """Return the spot ``distance`` along (clamped to the road)."""
        if distance <= 0:
            return self.start
        if distance >= self.length:
            return self.end
        index = self._piece(distance)
        a, b = self.points[index], self.points[index + 1]
        part = (distance - self._starts[index]) / (self._starts[index + 1] - self._starts[index])
        return a + (b - a) * part

    def heading(self, distance: float) -> Vec:
        """Return the way the road goes ``distance`` along, at length 1."""
        index = self._piece(distance)
        return (self.points[index + 1] - self.points[index]).normalised()

    def corner_after(self, distance: float) -> float:
        """Return how far along the next of its points past ``distance`` is (at most its end)."""
        index = bisect.bisect_right(self._starts, distance)
        return self._starts[min(index, len(self._starts) - 1)]

    def _closest(self, spot: Vec) -> tuple[float, float]:
        """Return (how far from the road ``spot`` is, how far along its nearest point lies)."""
        best = (float("inf"), 0.0)
        for index, (a, b) in enumerate(zip(self.points, self.points[1:], strict=False)):
            piece = b - a
            part = min(max((spot - a).dot(piece) / piece.dot(piece), 0.0), 1.0)
            gap = (spot - (a + piece * part)).length
            if gap < best[0]:
                along = self._starts[index] + part * (
                    self._starts[index + 1] - self._starts[index]
                )
                best = (gap, along)
        return best

    def gap(self, spot: Vec) -> float:
        """Return how far ``spot`` is from the road's middle line."""
        return self._closest(spot)[0]

    def nearest(self, spot: Vec) -> float:
        """Return how far along the road the point nearest ``spot`` lies."""
        return self._closest(spot)[1]

    def within(self, spot: Vec, reach: float, apart: float = 0.25) -> tuple[float, ...]:
        """Return how far along each spot of road in ``reach`` of ``spot`` is, ``apart`` apart."""
        along = (n * apart for n in range(int(self.length / apart) + 1))
        return tuple(distance for distance in along if (self.at(distance) - spot).length <= reach)

    def transposed(self) -> Track:
        """Return the same road with across and down swapped (a wide map stood upright)."""
        return Track(tuple(Vec(point.y, point.x) for point in self.points))

    def moved(self, by: Vec) -> Track:
        """Return the same road moved by ``by`` (a map put where its field is drawn)."""
        return Track(tuple(point + by for point in self.points))
