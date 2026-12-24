"""Going along a road: :class:`Follow`, a behaviour for whatever walks a track (no toolkit).

A foe of a :class:`~defensekit.foes.Horde` is on rails: :meth:`Follow.along` moves it on by just
so much of the road, corners and all. Anything else, such as an enemy that bumps into walls and
is knocked about, is steered as by any other behaviour (:meth:`Follow.aim`): from corner to
corner, going back to the road if it's pushed off.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.behaviours import ARRIVED, Behaviour, World
from arcadekit.vector import Vec
from defensekit.track import Track


@dataclass
class Follow(Behaviour):
    """Go along ``track`` to its end, ``distance`` along it so far."""

    track: Track
    distance: float = 0.0

    @property
    def done(self) -> bool:
        """Return whether it's at the end of the road."""
        return self.distance >= self.track.length

    @property
    def spot(self) -> Vec:
        """Return the spot on the road it's got to."""
        return self.track.at(self.distance)

    def along(self, far: float) -> Vec:
        """Go ``far`` along the road, on rails; return the spot it's got to."""
        self.distance += far
        return self.spot

    def aim(self, here: Vec, world: World) -> Vec | None:
        """Head for the next corner, or past it once there; stand at the end."""
        del world  # (it needs only the road)
        while not self.done:
            corner = self.track.corner_after(self.distance)
            spot = self.track.at(corner)
            left = (spot - here).length
            if left > ARRIVED:
                self.distance = max(self.distance, corner - left)
                return spot
            self.distance = corner
        return None
