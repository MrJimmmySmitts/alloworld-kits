"""A title and a column of buttons: a title screen, a pause menu (no toolkit).

Up and Down (or W and S) move between the :class:`Item` buttons, Enter or Space presses
one, and the pointer focuses what it's over and presses what it clicks. Escape makes the
menu's ``leave`` move (by default, :class:`~menukit.screen.Back`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from menukit import look
from menukit.screen import CHOOSE, DOWN, LEAVE, UP, Back, Box, Move, Screen, Stage
from sketchkit.sketch import Point, Sketch

BUTTON_WIDTH = 520.0
BUTTON_HEIGHT = 84.0
GAP = 24.0


@dataclass(frozen=True)
class Item:
    """A button: its ``label``, and what pressing it does (``act`` returns the move)."""

    label: str
    act: Callable[[], Move | None]
    enabled: bool = True


class Menu(Screen):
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
        """Return where each button is: a column under the title, in the lower half."""
        tall = len(self.items) * BUTTON_HEIGHT + (len(self.items) - 1) * GAP
        top = max(stage.height * 0.42, stage.height * 0.92 - tall)
        left = stage.middle - BUTTON_WIDTH / 2
        return [
            Box(left, top + index * (BUTTON_HEIGHT + GAP), BUTTON_WIDTH, BUTTON_HEIGHT)
            for index in range(len(self.items))
        ]

    def draw(self, sketch: Sketch, stage: Stage) -> None:
        """Draw the title and the buttons."""
        look.heading(sketch, stage, self.title, self.subtitle, stage.height * 0.2)
        for index, (item, box) in enumerate(zip(self.items, self.boxes(stage), strict=True)):
            look.button(sketch, box, item.label, focused=index == self.focus,
                        enabled=item.enabled)  # fmt: skip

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

    def _over(self, at: Point, stage: Stage) -> int | None:
        for index, box in enumerate(self.boxes(stage)):
            if box.holds(at) and self.items[index].enabled:
                return index
        return None

    def point(self, at: Point, stage: Stage) -> None:
        """Focus the button the pointer is over."""
        over = self._over(at, stage)
        if over is not None:
            self.focus = over

    def press(self, at: Point, stage: Stage) -> Move | None:
        """Press the button clicked (a click elsewhere does nothing)."""
        over = self._over(at, stage)
        if over is None:
            return None
        self.focus = over
        return self.items[over].act()
