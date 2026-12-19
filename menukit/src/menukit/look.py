"""How menukit's screens look: headings, buttons and setting rows, in the theme's colours.

Sizes are in the stage's units (a 1600 by 900 stage by default), so they grow and shrink
with the window. The functions here are the plain look; a game wanting its own gives a
:class:`Look` of its own (a subclass) to its :class:`~menukit.flow.Flow`, or to a screen.
No toolkit.
"""

from __future__ import annotations

from menukit.screen import Box, Stage
from sketchkit.sketch import Sketch

TITLE = 96.0
"""A heading's height, in the stage's units."""
SUBTITLE = 34.0
LABEL = 34.0
"""A button's words."""
CORNER = 18.0
CHARACTER_WIDTH = 0.62
"""A character's width, as a share of its height, allowed when fitting words (bold)."""


def fitted(words: str, size: float, width: float) -> float:
    """Return ``size``, or smaller, so ``words`` at that height fit across ``width`` units.

    A sketch can't measure text, so this allows :data:`CHARACTER_WIDTH` of the height for
    each character: a little more than a bold sans face takes, so it errs on the small side.
    """
    return min(size, width / max(len(words), 1) / CHARACTER_WIDTH)


def heading(sketch: Sketch, stage: Stage, title: str, subtitle: str, top: float) -> None:
    """Write ``title`` large across the stage at ``top``, and ``subtitle`` under it.

    Each shrinks, if it's long, to fit nine tenths of the stage's width.
    """
    colours = sketch.colours
    room = stage.width * 0.9
    sketch.text(stage.middle, top, title, colour=colours.primary,
                points=sketch.points(fitted(title, TITLE, room)), bold=True)  # fmt: skip
    if subtitle:
        sketch.text(stage.middle, top + TITLE * 0.75 + SUBTITLE, subtitle, colour=colours.muted,
                    points=sketch.points(fitted(subtitle, SUBTITLE, room)))  # fmt: skip


def button(
    sketch: Sketch, box: Box, label: str, *, focused: bool = False, enabled: bool = True
) -> None:
    """Draw a button in ``box``: raised in gold while focused, faint while it can't be used."""
    colours = sketch.colours
    if focused and enabled:
        sketch.box(box.x, box.y, box.width, box.height, line=colours.primary,
                   fill=colours.primary_soft, radius=CORNER)  # fmt: skip
        words = colours.primary
    else:
        sketch.box(box.x, box.y, box.width, box.height, line=colours.border,
                   fill=colours.surface, radius=CORNER)  # fmt: skip
        words = colours.text if enabled else colours.faint
    sketch.text(box.x + box.width / 2, box.centre_y, label, colour=words,
                points=sketch.points(LABEL), bold=focused)  # fmt: skip


def row(sketch: Sketch, box: Box, label: str, value: str, *, focused: bool = False) -> None:
    """Draw a setting's row in ``box``: its ``label`` on the left, its ``value`` on the right."""
    colours = sketch.colours
    sketch.box(box.x, box.y, box.width, box.height,
               line=colours.primary if focused else colours.border,
               fill=colours.primary_soft if focused else colours.surface,
               radius=CORNER)  # fmt: skip
    points = sketch.points(LABEL * 0.9)
    sketch.text(box.x + box.width * 0.28, box.centre_y, label, colour=colours.text, points=points)
    sketch.text(box.x + box.width * 0.74, box.centre_y, value,
                colour=colours.primary if focused else colours.muted,
                points=points, bold=focused)  # fmt: skip


class Look:
    """How a flow's screens draw: the plain look, unless a game's subclass says otherwise.

    :attr:`clock` is the flow's time, in seconds, set before each drawing, for a look
    that moves.
    """

    clock: float = 0.0

    def behind(self, sketch: Sketch, stage: Stage) -> None:
        """Draw anything behind the screen, over its backdrop (the plain look: nothing)."""
        del sketch, stage

    def heading(self, sketch: Sketch, stage: Stage, title: str, subtitle: str, top: float) -> None:
        """Write ``title`` across the stage at ``top``, and ``subtitle`` under it."""
        heading(sketch, stage, title, subtitle, top)

    def button(
        self, sketch: Sketch, box: Box, label: str, *, focused: bool = False, enabled: bool = True
    ) -> None:
        """Draw a button in ``box``."""
        button(sketch, box, label, focused=focused, enabled=enabled)

    def row(
        self, sketch: Sketch, box: Box, label: str, value: str, *, focused: bool = False
    ) -> None:
        """Draw a setting's row in ``box``."""
        row(sketch, box, label, value, focused=focused)


PLAIN = Look()
"""The plain look, for a screen given none."""
