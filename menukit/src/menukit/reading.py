"""A page to read: a title, lines of words under it, and Back (no toolkit).

For what a game shows from its title menu without asking anything: its records, the
things collected. The lines shrink together, if there are many or one is long, to fit
between the heading and the button. On an upright stage they stay as big: a long one goes on
to another line, and what doesn't fit to another page. Enter, Space, Escape or a click on
Back go back.
"""

from __future__ import annotations

from collections.abc import Sequence

from hudkit.pieces import Page
from menukit import look
from menukit.menu import GAP, Button, Item, button_size
from menukit.pieces import Controls, Heading, Words
from menukit.screen import CHOOSE, LEAVE, LEFT, RIGHT, Back, Box, Move, Stage

LINE = 30.0
"""A line's height, in the stage's units, when there's room for it."""
LEADING = 1.5
"""How far apart the lines are, as a share of their height."""
HEADING = 0.2
"""How far down the heading is, as a share of the stage's height."""
UPRIGHT_HEADING = 0.1
"""The same on an upright stage, where the lines need the room."""
BETWEEN = 0.5
"""The gap between one entry and the next there, as a share of a line's height."""
NEXT = "Next page"
"""The button beside Back there while there's more than a page (after the last, the first)."""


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
        self.page = 0  # (the one shown, of an upright stage's)
        self.page_count = 1

    def button(self, stage: Stage) -> Box:
        """Return where Back is: the foot of the stage, in the middle."""
        width, height, _gap = button_size(stage)
        return Box(stage.middle - width / 2, stage.height * 0.92 - height, width, height)

    def heading_at(self, stage: Stage) -> float:
        """Return how far down the heading is."""
        return stage.height * (UPRIGHT_HEADING if stage.upright else HEADING)

    def top(self, stage: Stage) -> float:
        """Return how far down the first line is: just under the heading."""
        over, under = look.set_heading(stage, self.title, self.subtitle, self.heading_at(stage))
        if under is not None:
            return under.foot + look.SUBTITLE * 1.5
        return over.foot + look.TITLE * 0.75 + look.SUBTITLE

    def line_size(self, stage: Stage) -> float:
        """Return the lines' height: :data:`LINE`, or less so they all fit."""
        if not self.lines:
            return LINE
        room = self.button(stage).y - GAP - self.top(stage)
        tall = room / (len(self.lines) * LEADING)
        wide = min(look.fitted(line, LINE, stage.width * 0.9) for line in self.lines)
        return min(LINE, tall, wide)

    def set_lines(self, stage: Stage) -> tuple[list[tuple[str, float]], float]:
        """Return each line with how far down it is, and their height."""
        top = self.top(stage)
        if not stage.upright:
            size = self.line_size(stage)
            return [(line, top + i * size * LEADING) for i, line in enumerate(self.lines)], size
        room = self.button(stage).y - GAP
        pages: list[list[tuple[str, float]]] = [[]]
        y = top
        for entry in self.lines:
            lines = look.wrapped(entry, LINE, stage.width * look.ROOM)
            if pages[-1] and y + len(lines) * LINE * look.LINES_APART > room:
                pages.append([])
                y = top
            for line in lines:
                pages[-1].append((line, y))
                y += LINE * look.LINES_APART
            y += LINE * BETWEEN
        self.page_count = len(pages)
        self.page %= self.page_count
        return pages[self.page], LINE

    def turn(self, by: int = 1) -> None:
        """Go on ``by`` pages, round to the first after the last."""
        self.page = (self.page + by) % self.page_count

    def buttons(self, stage: Stage) -> tuple[Button, ...]:
        """Return Back, and the next page's button beside it if there's more than one."""
        box, back = self.button(stage), Item(self.back_label, Back)
        if self.page_count == 1:
            return (Button(back, 0, box),)
        width = (box.width - GAP) / 2
        beside = Box(box.x + width + GAP, box.y, width, box.height)
        return (
            Button(back, 0, Box(box.x, box.y, width, box.height)),
            Button(Item(NEXT, self.turn), 1, beside),
        )

    def layout(self, stage: Stage) -> Page[Controls]:
        """Return the heading, the lines and Back."""
        lines, size = self.set_lines(stage)
        return Page((
            Heading(self.title, self.subtitle, self.heading_at(stage), stage),
            *(Words(f"line {index}", line, y, stage, size=size)
              for index, (line, y) in enumerate(lines)),
            *self.buttons(stage),
        ))  # fmt: skip

    def key(self, name: str) -> Move | None:
        """Go back on Enter, Space or Escape; Left and Right turn its pages."""
        if name in LEFT | RIGHT:
            self.turn(1 if name in RIGHT else -1)
            return None
        return Back() if name in CHOOSE | LEAVE else None
