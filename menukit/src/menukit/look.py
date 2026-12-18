"""How menukit's screens look: headings and buttons, in the theme's colours (no toolkit).

Sizes are in the stage's units (a 1600 by 900 stage by default), so they grow and shrink
with the window.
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


def heading(sketch: Sketch, stage: Stage, title: str, subtitle: str, top: float) -> None:
    """Write ``title`` large across the stage at ``top``, and ``subtitle`` under it."""
    colours = sketch.colours
    sketch.text(stage.middle, top, title, colour=colours.primary,
                points=sketch.points(TITLE), bold=True)  # fmt: skip
    if subtitle:
        sketch.text(stage.middle, top + TITLE * 0.75 + SUBTITLE, subtitle, colour=colours.muted,
                    points=sketch.points(SUBTITLE))  # fmt: skip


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
