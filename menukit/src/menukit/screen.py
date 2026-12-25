"""A screen of a game's menus, and the moves it makes (no toolkit).

A :class:`Screen` draws itself through a sketchkit :class:`~sketchkit.sketch.Sketch` on a
:class:`Stage` of the game's own units, and answers the clock, keys and the pointer with a
:class:`Move` for its :class:`~menukit.flow.Flow` (or ``None``, to stay). Keys come by the
names on them: ``"Up"``, ``"Down"``, ``"Left"``, ``"Right"``, ``"Enter"``, ``"Space"``,
``"Escape"``, ``"Tab"`` and letters (``"W"``).

What it shows is a :class:`~hudkit.pieces.Page` of pieces, its :meth:`Screen.layout`. (It isn't
a page itself: it has a flow under it, a clock and the keys, which a page knows nothing of.)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from arcadekit.element import Element
from hudkit import place
from hudkit.pieces import Page
from hudkit.place import Box as Box  # noqa: PLC0414 - a screen's boxes are a HUD's
from sketchkit.sketch import Point, Sketch

if TYPE_CHECKING:
    from menukit.look import Look

UP = frozenset({"Up", "W"})
DOWN = frozenset({"Down", "S", "Tab"})
LEFT = frozenset({"Left", "A"})
RIGHT = frozenset({"Right", "D"})
CHOOSE = frozenset({"Enter", "Space"})
LEAVE = frozenset({"Escape", "Backspace"})


UPRIGHT_WIDTH = 760.0
"""How wide an upright stage is, at the least: a phone's width."""
UPRIGHT_UNITS = 1.25
"""Its units to each of the window's, once that makes it wider (a tablet's isn't all buttons)."""
UPRIGHT_SHAPE = 1.5
"""How tall it is for its width, at the least."""


@dataclass(frozen=True)
class Stage(place.Screen):
    """The units every screen of a flow draws in; a back end fits them to its window.

    An :attr:`upright` one is a phone's: narrow and tall, so what's on it is big enough to read
    and to touch, and words too long for a line go on to another.
    """

    width: float = 1600.0
    height: float = 900.0

    @property
    def middle(self) -> float:
        """Return how far across the middle is."""
        return self.width / 2

    @property
    def upright(self) -> bool:
        """Return whether it's taller than it's wide, as a phone is held."""
        return self.height > self.width

    @classmethod
    def shaped(cls, width: float, height: float) -> Stage:
        """Return the stage for a window ``width`` by ``height``: its shape, if it's upright."""
        if width <= 0 or height <= width:
            return cls()
        units = max(UPRIGHT_WIDTH, width * UPRIGHT_UNITS)
        return cls(units, units * max(height / width, UPRIGHT_SHAPE))


class Screen(Element):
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

    def layout(self, stage: Stage) -> Page[Any]:
        """Return its pieces, each in its place on ``stage`` (a plain screen: none)."""
        del stage
        return Page(())

    def draw(self, sketch: Sketch, stage: Stage) -> None:
        """Draw its pieces on ``stage``."""
        self.layout(stage).draw(sketch, stage.box, self)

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
