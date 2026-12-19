"""A screen of a game's menus, and the moves it makes (no toolkit).

A :class:`Screen` draws itself through a sketchkit :class:`~sketchkit.sketch.Sketch` on a
:class:`Stage` of the game's own units, and answers the clock, keys and the pointer with a
:class:`Move` for its :class:`~menukit.flow.Flow` (or ``None``, to stay). Keys come by the
names on them: ``"Up"``, ``"Down"``, ``"Left"``, ``"Right"``, ``"Enter"``, ``"Space"``,
``"Escape"``, ``"Tab"`` and letters (``"W"``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sketchkit.sketch import Point, Sketch

if TYPE_CHECKING:
    from menukit.look import Look

UP = frozenset({"Up", "W"})
DOWN = frozenset({"Down", "S", "Tab"})
LEFT = frozenset({"Left", "A"})
RIGHT = frozenset({"Right", "D"})
CHOOSE = frozenset({"Enter", "Space"})
LEAVE = frozenset({"Escape", "Backspace"})


@dataclass(frozen=True)
class Stage:
    """The units every screen of a flow draws in; a back end fits them to its window."""

    width: float = 1600.0
    height: float = 900.0

    @property
    def middle(self) -> float:
        """Return how far across the middle is."""
        return self.width / 2


@dataclass(frozen=True)
class Box:
    """A rectangle on the stage, for drawing in and for telling what the pointer is over."""

    x: float
    y: float
    width: float
    height: float

    def holds(self, at: Point) -> bool:
        """Return whether ``at`` is inside."""
        return self.x <= at.x <= self.x + self.width and self.y <= at.y <= self.y + self.height

    @property
    def centre_y(self) -> float:
        """Return how far down its middle is."""
        return self.y + self.height / 2


class Screen:
    """A screen that does nothing until a kind of screen says otherwise.

    ``backdrop`` is the colour behind it, edge to edge of the window (``None``: the
    theme's background). ``look`` is how it draws its headings and buttons (``None``: its
    flow's, or the plain look).
    """

    backdrop: str | None = None
    look: Look | None = None

    @property
    def styled(self) -> Look:
        """Return the look it draws in: its own, or the plain look."""
        from menukit.look import PLAIN  # noqa: PLC0415 - the look module needs this one

        return self.look or PLAIN

    def draw(self, sketch: Sketch, stage: Stage) -> None:
        """Draw the screen on ``stage``."""

    def tick(self, seconds: float) -> Move | None:
        """Note that ``seconds`` have gone by."""
        del seconds
        return None

    def key(self, name: str) -> Move | None:
        """Answer the key called ``name``."""
        del name
        return None

    def point(self, at: Point, stage: Stage) -> None:
        """Note that the pointer is over ``at``."""
        del at, stage

    def press(self, at: Point, stage: Stage) -> Move | None:
        """Answer a click or a tap at ``at``."""
        del at, stage
        return None


@dataclass(frozen=True)
class Push:
    """Put ``screen`` over this one (Back comes back here)."""

    screen: Screen


@dataclass(frozen=True)
class Swap:
    """Put ``screen`` in this one's place."""

    screen: Screen


@dataclass(frozen=True)
class Reset:
    """Clear every screen away and start again from ``screen`` (a checkpoint, a recovery)."""

    screen: Screen


@dataclass(frozen=True)
class Back:
    """Go back to the screen underneath (from the last screen, quit)."""


@dataclass(frozen=True)
class Quit:
    """Close the game, with ``status`` (0: all's well)."""

    status: int = 0


Move = Push | Swap | Reset | Back | Quit
"""What a screen asks its flow to do."""
