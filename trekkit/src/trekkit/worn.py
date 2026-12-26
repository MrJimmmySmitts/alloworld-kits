"""What a line is dressed in, part by part: a :class:`Worn` (no toolkit).

Each colour takes the place of the theme's for its part. Worn ground is softened into the theme's
surface, so the cells can still be counted and everything on them read. The rules never read it, so
it changes nothing in play.
"""

from __future__ import annotations

from dataclasses import dataclass

from sketchkit.palette import Palette, mix

SOFTENED = 0.65
"""How much of the theme's surface worn ground keeps."""


@dataclass(frozen=True)
class Worn:
    """The colours worn, as ``#RRGGBB`` (``None``: the theme's, or nothing)."""

    party: str | None = None  # everyone but the leader
    leader: str | None = None
    food: str | None = None
    ground: str | None = None
    trail: str | None = None  # a line along the party
    fall: str | None = None  # where it ended

    def followers(self, colours: Palette) -> str:
        """Return the colour of everyone but the leader."""
        return self.party or mix(colours.primary, colours.surface, 0.25)

    def chequer(self, colours: Palette) -> str:
        """Return the colour of every other cell of the ground."""
        if self.ground:
            return mix(self.ground, colours.surface, SOFTENED)
        return mix(colours.surface, colours.track, 0.5)


PLAIN = Worn()
"""Nothing worn: the theme's own colours."""
