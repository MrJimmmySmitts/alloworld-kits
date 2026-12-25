"""A title and a column of buttons: a title screen, a pause menu (no toolkit).

Up and Down (or W and S) move between the :class:`Item` buttons, Enter or Space presses
one, and the pointer focuses what it's over and presses what it clicks. Escape makes the
menu's ``leave`` move (by default, :class:`~menukit.screen.Back`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from hudkit.pieces import Page
from menukit.pieces import Control, Controls, Heading
from menukit.screen import CHOOSE, DOWN, LEAVE, UP, Back, Box, Move, Stage
from sketchkit.sketch import Point, Sketch

BUTTON_WIDTH = 520.0
BUTTON_HEIGHT = 84.0
GAP = 24.0
UPRIGHT_WIDTH = 0.8
"""A button's width on an upright stage, as a share of the stage's."""
UPRIGHT_HEIGHT = 96.0
UPRIGHT_GAP = 28.0
LEAST_HEIGHT = 48.0
"""The least a button shrinks to, when there are many (its words are :data:`look.LABEL`)."""
TOP = 0.42
"""How far down the column may start, as a share of the stage's height."""
HEADING = 0.2
"""How far down the heading is, unless the buttons need the room."""
BOTTOM = 0.92
"""Where it ends, at the most."""


def button_size(stage: Stage) -> tuple[float, float, float]:
    """Return a button's width and height on ``stage``, and the gap between two."""
    if stage.upright:
        return stage.width * UPRIGHT_WIDTH, UPRIGHT_HEIGHT, UPRIGHT_GAP
    return BUTTON_WIDTH, BUTTON_HEIGHT, GAP


@dataclass(frozen=True)
class Item:
    """A button: its ``label``, and what pressing it does (``act`` returns the move)."""

    label: str
    act: Callable[[], Move | None]
    enabled: bool = True


class Button(Control[Controls]):
    """An :class:`Item` as a piece, in its screen's look, raised while it has the focus.

    One that can't be used is faint, and lets the pointer through unless it ``stays``.
    """

    def __init__(self, item: Item, index: int, box: Box, *, stays: bool = False) -> None:
        """Make it."""
        super().__init__(f"button {index}", index, box)
        self.item = item
        self.stays = stays

    def draw(self, sketch: Sketch, box: Box, game: Controls) -> None:
        """Draw it in its screen's look."""
        game.styled.button(sketch, box, self.item.label, focused=self.index == game.focus,
                           enabled=self.item.enabled)  # fmt: skip

    def takes(self, game: Controls) -> bool:
        """Return whether the pointer finds it."""
        del game
        return self.item.enabled or self.stays

    def press(self, at: Point, box: Box, game: Controls) -> Move | None:
        """Do what its item does, if it can be used."""
        del at, box, game
        return self.item.act() if self.item.enabled else None


class Menu(Controls):
    """``title`` over a column of ``items``; the first that can be used has the focus."""

    def __init__(
        self,
        title: str,
        items: tuple[Item, ...],
        *,
        subtitle: str = "",
        leave: Move | None = None,
        backdrop: str | None = None,
    ) -> None:
        """Make the menu; Escape makes ``leave`` (Back, if not given)."""
        if not any(item.enabled for item in items):
            raise ValueError(f"{title!r} has no button to press")
        self.title = title
        self.subtitle = subtitle
        self.items = items
        self.leave: Move = leave if leave is not None else Back()
        self.backdrop = backdrop
        self.focus = next(index for index, item in enumerate(items) if item.enabled)

    def boxes(self, stage: Stage) -> list[Box]:
        """Return where each button is: a column under the title, in the lower half.

        Too many to fit there at full height, and the buttons and gaps shrink together
        (never below :data:`LEAST_HEIGHT`); too many even then, and the column starts higher
        (the heading going up with it), so the last still ends on the stage.
        """
        count = len(self.items)
        width, height, gap = button_size(stage)
        tall = count * height + (count - 1) * gap
        room = stage.height * (BOTTOM - TOP)
        scale = max(min(1.0, room / tall), LEAST_HEIGHT / height)
        top = stage.height * TOP
        if tall * scale > room:
            top = stage.height * BOTTOM - tall * scale
        height, gap = height * scale, gap * scale
        left = stage.middle - width / 2
        return [Box(left, top + index * (height + gap), width, height) for index in range(count)]

    def layout(self, stage: Stage) -> Page[Controls]:
        """Return the title and the buttons."""
        boxes = self.boxes(stage)
        lift = stage.height * TOP - boxes[0].y  # (0, unless there are too many)
        top = stage.height * HEADING - lift
        buttons = zip(self.items, boxes, strict=True)
        return Page((
            Heading(self.title, self.subtitle, top, stage),
            *(Button(item, index, box) for index, (item, box) in enumerate(buttons)),
        ))  # fmt: skip

    def move_focus(self, by: int) -> None:
        """Move the focus ``by`` buttons, going round, past those that can't be used."""
        index = self.focus
        for _ in self.items:
            index = (index + by) % len(self.items)
            if self.items[index].enabled:
                self.focus = index
                return

    def key(self, name: str) -> Move | None:
        """Move the focus, press the focused button, or leave."""
        if name in UP:
            self.move_focus(-1)
        elif name in DOWN:
            self.move_focus(1)
        elif name in CHOOSE:
            return self.items[self.focus].act()
        elif name in LEAVE:
            return self.leave
        return None
