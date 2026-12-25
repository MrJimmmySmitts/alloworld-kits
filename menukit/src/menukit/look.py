"""How menukit's screens look: headings, buttons and setting rows, in the theme's colours.

Sizes are in the stage's units (a 1600 by 900 stage by default), so they grow and shrink
with the window. The functions here are the plain look; a game wanting its own gives a
:class:`Look` of its own (a subclass) to its :class:`~menukit.flow.Flow`, or to a screen.
No toolkit.
"""

from __future__ import annotations

from dataclasses import dataclass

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


PLAIN_WIDTH = 0.56
"""The same, for words that aren't bold."""
LEAST_TITLE = 72.0
"""The least a title shrinks to on an upright stage before it takes another line."""
LINES_APART = 1.25
"""How far apart a heading's lines are, as a share of their height."""
ROOM = 0.9
"""The share of the stage's width a heading may take."""


def wrapped(words: str, size: float, width: float, *, bold: bool = False) -> tuple[str, ...]:
    """Return ``words`` at that height in lines of ``width`` units, broken between words.

    The lines are about as long as each other, so no word is left on one alone.
    """
    most = max(int(width / size / (CHARACTER_WIDTH if bold else PLAIN_WIDTH)), 1)
    lines = _broken(words, most)
    while most > 1 and len(shorter := _broken(words, most - 1)) == len(lines):
        if max(map(len, shorter)) >= most:  # (a word longer than the line: as short as it gets)
            break
        most, lines = most - 1, shorter
    return lines


def _broken(words: str, most: int) -> tuple[str, ...]:
    lines = [""]
    for word in words.split(" "):
        longer = f"{lines[-1]} {word}" if lines[-1] else word
        if len(longer) <= most or not lines[-1]:
            lines[-1] = longer
        else:
            lines.append(word)
    return tuple(lines)


def fitted(words: str, size: float, width: float) -> float:
    """Return ``size``, or smaller, so ``words`` at that height fit across ``width`` units.

    A sketch can't measure text, so this allows :data:`CHARACTER_WIDTH` of the height for
    each character: a little more than a bold sans face takes, so it errs on the small side.
    """
    return min(size, width / max(len(words), 1) / CHARACTER_WIDTH)


@dataclass(frozen=True)
class Lines:
    """Words set to fit a stage: its ``lines``, each with how far down its middle is."""

    lines: tuple[tuple[str, float], ...]
    size: float

    @property
    def foot(self) -> float:
        """Return how far down the middle of the last line is."""
        return self.lines[-1][1]


def _set(words: str, size: float, stage: Stage, top: float, *, least: float, bold: bool) -> Lines:
    """Return ``words`` on one line, or on an upright stage as many as keep it ``least`` tall."""
    room = stage.width * ROOM
    small = fitted(words, size, room)
    if not stage.upright or small >= least:
        return Lines(((words, top),), small)
    lines = wrapped(words, least, room, bold=bold)
    size = min(least, *(fitted(line, least, stage.width) for line in lines))
    return Lines(tuple((line, top + i * size * LINES_APART) for i, line in enumerate(lines)), size)


def set_heading(stage: Stage, title: str, subtitle: str, top: float) -> tuple[Lines, Lines | None]:
    """Return ``title`` set across the stage at ``top``, and ``subtitle`` (if any) under it.

    Each shrinks, if it's long, to fit nine tenths of the stage's width; on an upright stage it
    goes on to another line instead.
    """
    over = _set(title, TITLE, stage, top, least=LEAST_TITLE, bold=True)
    if not subtitle:
        return over, None
    under = over.foot + TITLE * 0.75 + SUBTITLE
    return over, _set(subtitle, SUBTITLE, stage, under, least=SUBTITLE, bold=False)


def heading(sketch: Sketch, stage: Stage, title: str, subtitle: str, top: float) -> None:
    """Write ``title`` large across the stage at ``top``, and ``subtitle`` under it.

    They're set by :func:`set_heading`.
    """
    colours = sketch.colours
    over, under = set_heading(stage, title, subtitle, top)
    for line, y in over.lines:
        sketch.text(stage.middle, y, line, colour=colours.primary,
                    points=sketch.points(over.size), bold=True)  # fmt: skip
    if under is None:
        return
    for line, y in under.lines:
        sketch.text(stage.middle, y, line, colour=colours.muted,
                    points=sketch.points(under.size))  # fmt: skip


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
