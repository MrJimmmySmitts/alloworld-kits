"""Plain shapes for what's on squares, until it has its own art (no toolkit).

Each is a :data:`Shape`: it draws in the cell whose top left is where it's told, in a colour. An
:class:`As` says which shape, colour and letter stands for a thing or a pickup; :func:`thing_as`
and :func:`pickup_as` choose one from what it's said to do, so a game names only those it wants
different::

    As(block, "muted")
    As(creature, "green", "B")
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sketchkit.palette import Palette
from sketchkit.sketch import XY, Sketch
from trekkit.pickups import Pickup
from trekkit.things import Kind

Shape = Callable[[Sketch, XY, str], None]
"""Draws in the cell whose top left is at a point, in a colour."""

GAP = 0.08  # between cells, in cells
FIGURE = 0.4  # how big round someone in the party is
PIP = 0.08
MOST_PIPS = 5


@dataclass(frozen=True)
class As:
    """What stands for something: a shape, one of the palette's colours by name, and a letter."""

    shape: Shape
    colour: str
    letter: str = ""
    worn: bool = False  # whether the colour worn for food takes its place

    def __post_init__(self) -> None:
        """Check it.

        Raises:
            ValueError: if a palette has no such colour.
        """
        if self.colour == "name" or self.colour not in Palette.__dataclass_fields__:
            raise ValueError(f"no colour is called {self.colour!r}")

    def fill(self, colours: Palette) -> str:
        """Return its colour in ``colours``."""
        return str(getattr(colours, self.colour))


def _in(at: XY, across: float, down: float) -> XY:
    return XY(at.x + across, at.y + down)


# ----- things -----


def block(sketch: Sketch, at: XY, colour: str) -> None:
    """Fill the cell: a boulder, a crate."""
    side = 1 - 2 * GAP
    sketch.box(at.x + GAP, at.y + GAP, side, side, fill=colour, radius=0.1)


def lump(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw something small and low: a bramble, a stone."""
    sketch.circle(_in(at, 0.5, 0.6), 0.22, fill=colour)


def tangle(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw something to wade through: vines, a web."""
    sketch.line(_in(at, 0.15, 0.15), _in(at, 0.85, 0.85), colour=colour)
    sketch.line(_in(at, 0.85, 0.15), _in(at, 0.15, 0.85), colour=colour)
    sketch.circle(_in(at, 0.5, 0.5), 0.25, line=colour)


def gate(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a block with a keyhole."""
    block(sketch, at, colour)
    dark = sketch.colours.bg
    sketch.circle(_in(at, 0.5, 0.42), 0.1, fill=dark)
    sketch.box(at.x + 0.46, at.y + 0.45, 0.08, 0.2, fill=dark)


def chest(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a chest, its lid and its lock."""
    colours, wide = sketch.colours, 1 - 2 * GAP
    sketch.box(at.x + GAP, at.y + 0.2, wide, 0.65, fill=colour, radius=0.08)
    sketch.box(at.x + GAP, at.y + 0.2, wide, 0.22, fill=colours.purple, radius=0.08)
    sketch.box(at.x + 0.43, at.y + 0.38, 0.14, 0.16, fill=colours.text)


def key(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a key on its side."""
    sketch.circle(_in(at, 0.32, 0.5), 0.16, line=colour)
    sketch.line(_in(at, 0.48, 0.5), _in(at, 0.85, 0.5), colour=colour)
    sketch.line(_in(at, 0.75, 0.5), _in(at, 0.75, 0.68), colour=colour)


def creature(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a creature's body: a disc that nearly fills the cell (its letter tells which)."""
    sketch.circle(_in(at, 0.5, 0.5), 0.42, fill=colour)


# ----- pickups -----


def parcel(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a wrapped parcel: bread, a ration."""
    sketch.box(at.x + 0.18, at.y + 0.18, 0.64, 0.64, fill=colour, radius=0.12)


def feast(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a full plate."""
    sketch.circle(_in(at, 0.5, 0.5), 0.4, fill=colour, line=sketch.colours.text)


def berries(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw three berries."""
    for across, down in ((0.35, 0.4), (0.65, 0.4), (0.5, 0.65)):
        sketch.circle(_in(at, across, down), 0.14, fill=colour)


def flask(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a flask, stoppered."""
    sketch.box(at.x + 0.35, at.y + 0.25, 0.3, 0.6, fill=colour, radius=0.15)
    sketch.line(_in(at, 0.5, 0.25), _in(at, 0.62, 0.1), colour=sketch.colours.green)


def shield(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a small shield."""
    line = sketch.colours.text
    sketch.box(at.x + 0.25, at.y + 0.25, 0.5, 0.55, fill=colour, line=line, radius=0.12)


def coin(sketch: Sketch, at: XY, colour: str) -> None:
    """Draw a shiny coin with a hole."""
    sketch.circle(_in(at, 0.5, 0.5), 0.3, fill=colour, line=sketch.colours.text)
    sketch.circle(_in(at, 0.5, 0.5), 0.08, fill=sketch.colours.bg)


def pips(sketch: Sketch, at: XY, health: int) -> None:
    """Draw a dot along the foot for each point of ``health`` left, when there's more than 1."""
    if health < 2:
        return
    shown = min(health, MOST_PIPS)
    for index in range(shown):
        across = 0.5 + (index - (shown - 1) / 2) * 0.18
        sketch.circle(_in(at, across, 0.9), PIP, fill=sketch.colours.text)


# ----- which is which -----

HUES = ("green", "purple", "amber", "primary", "text")
"""The colours creatures are given in turn."""


def thing_as(kind: Kind) -> As:
    """Return what stands for a ``kind`` of thing, from what it does."""
    letter = kind.mark.upper()
    if kind.walks:
        return As(creature, HUES[ord(kind.mark) % len(HUES)], letter)
    if kind.keys:
        return As(key, "amber")
    if kind.slows:
        return As(tangle, "muted")
    if kind.locked:
        return As(chest, "amber") if kind.worth or kind.leaves else As(gate, "red")
    if not kind.solid:
        return As(lump, "muted")
    return As(block, "muted") if kind.health is None else As(block, "amber", letter)


def pickup_as(pickup: Pickup) -> As:
    """Return what stands for ``pickup``, from what it does."""
    if pickup.blocks:
        return As(shield, "muted")
    if pickup.hits > 1 or pickup.braces:
        return As(flask, "red")
    if pickup.seconds:
        return As(coin, "amber")
    return As(parcel, "red", worn=True) if pickup.grows < 3 else As(feast, "amber")
