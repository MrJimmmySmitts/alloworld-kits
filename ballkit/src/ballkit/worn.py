"""What a game of bricks is dressed in, part by part: a :class:`Worn` (no toolkit).

Each colour takes the place of the theme's for its part. Some only tint, so the game still reads:
a finish keeps each block's own colour, and a backdrop is softened into the theme's surface. The
rules never read it, so it changes nothing in play.
"""

from __future__ import annotations

from dataclasses import dataclass

from sketchkit.palette import Palette, mix

FINISH = 0.3
"""How much of a finish goes into each block's colour."""
SOFTENED = 0.75
"""How much of the theme's surface a backdrop keeps."""


@dataclass(frozen=True)
class Worn:
    """The colours worn, as ``#RRGGBB`` (``None``: the theme's, or nothing)."""

    ball: str | None = None
    paddle: str | None = None
    finish: str | None = None  # tints every block
    backdrop: str | None = None  # behind it all
    trail: str | None = None  # after a moving ball
    shatter: str | None = None  # a ring round each block broken

    def block(self, fill: str) -> str:
        """Return a block's ``fill`` in the finish worn."""
        return mix(fill, self.finish, FINISH) if self.finish else fill

    def behind(self, colours: Palette) -> str | None:
        """Return what the field is filled with (``None``: nothing's worn there)."""
        return mix(self.backdrop, colours.surface, SOFTENED) if self.backdrop else None


PLAIN = Worn()
"""Nothing worn: the theme's own colours."""
