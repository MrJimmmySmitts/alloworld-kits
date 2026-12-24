"""A page to read: a title, lines of words under it, and Back (no toolkit).

For what a game shows from its title menu without asking anything: its records, the
things collected. The lines shrink together, if there are many or one is long, to fit
between the heading and the button. Enter, Space, Escape or a click on Back go back.
"""

from __future__ import annotations

from collections.abc import Sequence

from hudkit.pieces import Page
from menukit import look
from menukit.menu import BUTTON_HEIGHT, BUTTON_WIDTH, GAP, Button, Item
from menukit.pieces import Controls, Heading, Words
from menukit.screen import CHOOSE, LEAVE, Back, Box, Move, Stage

LINE = 30.0
"""A line's height, in the stage's units, when there's room for it."""
LEADING = 1.5
"""How far apart the lines are, as a share of their height."""
HEADING = 0.2
"""How far down the heading is, as a share of the stage's height."""


class Reading(Controls):
    """``title`` over ``lines`` of words, then a Back button."""

    def __init__(
        self,
        title: str,
        lines: Sequence[str],
        *,
        subtitle: str = "",
        back_label: str = "Back",
        backdrop: str | None = None,
    ) -> None:
        """Make the page."""
        self.title = title
        self.subtitle = subtitle
        self.lines = tuple(lines)
        self.back_label = back_label
        self.backdrop = backdrop

    def button(self, stage: Stage) -> Box:
        """Return where Back is: the foot of the stage, in the middle."""
        top = stage.height * 0.92 - BUTTON_HEIGHT
        return Box(stage.middle - BUTTON_WIDTH / 2, top, BUTTON_WIDTH, BUTTON_HEIGHT)

    def top(self, stage: Stage) -> float:
        """Return how far down the first line is: just under the heading."""
        under = look.TITLE * 0.75 + look.SUBTITLE * (2.5 if self.subtitle else 1)
        return stage.height * HEADING + under

    def line_size(self, stage: Stage) -> float:
        """Return the lines' height: :data:`LINE`, or less so they all fit."""
        if not self.lines:
            return LINE
        room = self.button(stage).y - GAP - self.top(stage)
        tall = room / (len(self.lines) * LEADING)
        wide = min(look.fitted(line, LINE, stage.width * 0.9) for line in self.lines)
        return min(LINE, tall, wide)

    def layout(self, stage: Stage) -> Page[Controls]:
        """Return the heading, the lines and Back."""
        size, top = self.line_size(stage), self.top(stage)
        return Page((
            Heading(self.title, self.subtitle, stage.height * HEADING, stage),
            *(Words(f"line {index}", line, top + index * size * LEADING, stage, size=size)
              for index, line in enumerate(self.lines)),
            Button(Item(self.back_label, Back), 0, self.button(stage)),
        ))  # fmt: skip

    def key(self, name: str) -> Move | None:
        """Go back on Enter, Space or Escape."""
        return Back() if name in CHOOSE | LEAVE else None
