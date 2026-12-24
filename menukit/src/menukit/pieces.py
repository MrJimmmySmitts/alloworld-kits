"""The pieces menukit's screens are made of: words, and what the player presses (no toolkit).

A :class:`Heading` and :class:`Words` only say something: the pointer goes through them. A
:class:`Control` (a menu's button, a setting's row) answers a press with a move, and shows
when it has the focus. :class:`Controls` is a screen of them: the pointer gives one the focus,
and a press goes to the one it lands on.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import TypeVar

from hudkit.pieces import Piece
from hudkit.place import Box, Place
from menukit.screen import Move, Screen, Stage
from sketchkit.sketch import Point, Sketch

S_contra = TypeVar("S_contra", contravariant=True)
"""The kind of screen a control is on."""


class Heading(Piece[Screen]):
    """A screen's title, ``top`` down ``stage``, and its subtitle, in the screen's look."""

    def __init__(self, title: str, subtitle: str, top: float, stage: Stage) -> None:
        """Make it."""
        super().__init__("heading", Place.fixed(Box(0.0, top, stage.width, 0.0)))
        self.title, self.subtitle, self.stage = title, subtitle, stage

    def draw(self, sketch: Sketch, box: Box, game: Screen) -> None:
        """Write it."""
        game.styled.heading(sketch, self.stage, self.title, self.subtitle, box.y)

    def takes(self, game: Screen) -> bool:
        """Return that the pointer goes through it."""
        del game
        return False


class Words(Piece[object]):
    """A line of words across the stage, its middle ``y`` down, ``size`` units tall."""

    def __init__(
        self, key: str, words: str, y: float, stage: Stage, *,
        size: float, colour: str | None = None, bold: bool = False,
    ) -> None:  # fmt: skip
        """Make it (in the theme's text colour, given no ``colour``)."""
        super().__init__(key, Place.fixed(Box(0.0, y, stage.width, 0.0)))
        self.words, self.size, self.colour, self.bold = words, size, colour, bold

    def draw(self, sketch: Sketch, box: Box, game: object) -> None:
        """Write them."""
        del game
        sketch.text(box.centre.x, box.y, self.words, colour=self.colour or sketch.colours.text,
                    points=sketch.points(self.size), bold=self.bold)  # fmt: skip

    def takes(self, game: object) -> bool:
        """Return that the pointer goes through it."""
        del game
        return False


class Control(Piece[S_contra]):
    """What the player presses: the ``index``-th of its screen, from 0."""

    def __init__(self, key: str, index: int, box: Box) -> None:
        """Make it, in ``box`` on the stage."""
        super().__init__(key, Place.fixed(box))
        self.index = index

    @abstractmethod
    def press(self, at: Point, box: Box, game: S_contra) -> Move | None:
        """Answer a press at ``at`` with a move (``None``: stay)."""


class Controls(Screen):
    """A screen of controls, the ``focus``-th having the focus."""

    focus: int = 0

    def control_at(self, at: Point, stage: Stage) -> tuple[Control[Screen], Box] | None:
        """Return the control at ``at``, and its box, if there's one there to press."""
        found = self.layout(stage).find(at, stage.box, self)
        if found is None or not isinstance(found[0], Control):
            return None
        return found[0], found[1]

    def point(self, at: Point, stage: Stage) -> None:
        """Give the focus to what the pointer is over."""
        over = self.control_at(at, stage)
        if over is not None:
            self.focus = over[0].index

    def press(self, at: Point, stage: Stage) -> Move | None:
        """Give the focus to what's clicked, and press it (a click elsewhere does nothing)."""
        over = self.control_at(at, stage)
        if over is None:
            return None
        control, box = over
        self.focus = control.index
        return control.press(at, box, self)
