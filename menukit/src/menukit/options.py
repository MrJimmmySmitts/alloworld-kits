"""settingskit's settings as a screen: a row for each, to change with arrows or clicks.

Up and Down move between the rows; Left and Right (or A and D) step the focused setting
back and on, and Enter or Space steps it on. A click on a value's left half steps it back,
on its right half on. Under the settings come the screen's own :class:`~menukit.menu.Item`
buttons (a game's ``extra`` ones, then Back), which Enter presses. Escape goes back.

A key binding (settingskit's :class:`~settingskit.options.KeyBind`) is set by pressing it:
Enter or a click on its row listens, and the next key pressed is bound (Escape stops
listening and leaves it; a key in ``reserved`` isn't taken). A key bound elsewhere on the
screen swaps: the other binding takes the one this had, so no key does two things.

A game can stretch a setting by overriding :meth:`OptionsScreen.step` (every change goes
through it, and it may answer with a move) and :meth:`OptionsScreen.shown` (every value
drawn comes from it).
"""

from __future__ import annotations

from menukit import look
from menukit.menu import BUTTON_HEIGHT, BUTTON_WIDTH, Item
from menukit.screen import CHOOSE, DOWN, LEAVE, LEFT, RIGHT, UP, Back, Box, Move, Screen, Stage
from settingskit.options import KeyBind
from settingskit.sheet import Settings
from sketchkit.sketch import Point, Sketch

ROW_WIDTH = 1040.0
ROW_HEIGHT = 72.0
ROW_GAP = 14.0
BUTTON_GAP = 18.0
ROWS_FROM = 0.32  # of the stage's height down: where the rows start
BOTTOM = 0.03  # of the stage's height, kept clear under the last button


class OptionsScreen(Screen):
    """``title`` over the rows of ``settings``, then the ``extra`` buttons and Back."""

    def __init__(
        self,
        title: str,
        settings: Settings,
        *,
        extra: tuple[Item, ...] = (),
        back_label: str = "Back",
        subtitle: str = "",
        backdrop: str | None = None,
        reserved: frozenset[str] = frozenset(),
    ) -> None:
        """Make the screen; changes go straight to ``settings`` (which may keep them).

        ``reserved`` are keys a binding can't take (the game's own, such as pause).
        """
        self.title = title
        self.subtitle = subtitle
        self.settings = settings
        self.keys = tuple(option.key for option in settings.sheet)
        self.buttons = (*extra, Item(back_label, Back))
        self.backdrop = backdrop
        self.reserved = reserved
        self.focus = 0
        self.listening: str | None = None  # the binding the next key sets, if one is

    @property
    def count(self) -> int:
        """Return how many rows and buttons there are."""
        return len(self.keys) + len(self.buttons)

    def boxes(self, stage: Stage) -> list[Box]:
        """Return where each row and then each button is, in a column.

        Rows too many to fit are each made less tall (and closer), so all of it fits.
        """
        boxes = []
        y = stage.height * ROWS_FROM
        buttons = len(self.buttons) * (BUTTON_HEIGHT + BUTTON_GAP) + BUTTON_GAP
        room = stage.height * (1 - BOTTOM) - y - buttons  # (what the rows may take)
        rows = len(self.keys) * (ROW_HEIGHT + ROW_GAP)
        squeeze = min(1.0, room / rows) if rows else 1.0  # many rows: each a little less tall
        height, gap = ROW_HEIGHT * squeeze, ROW_GAP * squeeze
        for _ in self.keys:
            boxes.append(Box(stage.middle - ROW_WIDTH / 2, y, ROW_WIDTH, height))
            y += height + gap
        y += BUTTON_GAP
        for _ in self.buttons:
            boxes.append(Box(stage.middle - BUTTON_WIDTH / 2, y, BUTTON_WIDTH, BUTTON_HEIGHT))
            y += BUTTON_HEIGHT + BUTTON_GAP
        return boxes

    def draw(self, sketch: Sketch, stage: Stage) -> None:
        """Draw the title, each setting's row and the buttons."""
        colours = sketch.colours
        look.heading(sketch, stage, self.title, self.subtitle, stage.height * 0.14)
        boxes = self.boxes(stage)
        for index, key in enumerate(self.keys):
            box = boxes[index]
            focused = index == self.focus
            sketch.box(box.x, box.y, box.width, box.height,
                       line=colours.primary if focused else colours.border,
                       fill=colours.primary_soft if focused else colours.surface,
                       radius=look.CORNER)  # fmt: skip
            points = sketch.points(look.LABEL * 0.9)
            label = self.settings.sheet.option(key).label
            sketch.text(box.x + box.width * 0.28, box.centre_y, label,
                        colour=colours.text, points=points)  # fmt: skip
            if self._binds(key):
                value = "Press a key…" if key == self.listening else f"[  {self.shown(key)}  ]"
            else:
                value = f"‹  {self.shown(key)}  ›"
            sketch.text(box.x + box.width * 0.74, box.centre_y, value,
                        colour=colours.primary if focused else colours.muted,
                        points=points, bold=focused)  # fmt: skip
        for offset, item in enumerate(self.buttons):
            index = len(self.keys) + offset
            look.button(sketch, boxes[index], item.label, focused=index == self.focus,
                        enabled=item.enabled)  # fmt: skip

    def step(self, key: str, by: int) -> Move | None:
        """Step the setting ``key`` by ``by`` (-1 back, 1 on); every change comes here.

        A game may override it to stretch a setting, and answer with a move.
        """
        self.settings.step(key, by)
        return None

    def shown(self, key: str) -> str:
        """Return the setting ``key``'s value as drawn; a game may override it."""
        return self.settings.shown(key)

    def bind(self, key: str, name: str) -> Move | None:
        """Bind the key ``name`` to the binding ``key``, swapping with any it was bound to."""
        settings = self.settings
        old = settings[key]
        for other in self.keys:
            if other != key and self._binds(other) and settings[other] == name:
                settings.set(other, old)
        settings.set(key, name)
        return None

    def _binds(self, key: str) -> bool:
        return isinstance(self.settings.sheet.option(key), KeyBind)

    def key(self, name: str) -> Move | None:
        """Move between rows, step the focused setting, press a button, or go back.

        While a binding listens, the key goes to it instead.
        """
        if self.listening is not None:
            listening = self.listening
            if name == "Escape":
                self.listening = None
            elif name not in self.reserved:
                self.listening = None
                return self.bind(listening, name)
            return None
        on_row = self.focus < len(self.keys)
        if name in UP:
            self.focus = (self.focus - 1) % self.count
        elif name in DOWN:
            self.focus = (self.focus + 1) % self.count
        elif name in LEFT and on_row:
            return self.step(self.keys[self.focus], -1)
        elif name in RIGHT and on_row:
            return self.step(self.keys[self.focus], 1)
        elif name in CHOOSE:
            if on_row and self._binds(self.keys[self.focus]):
                self.listening = self.keys[self.focus]
                return None
            if on_row:
                return self.step(self.keys[self.focus], 1)
            return self._press(self.focus)
        elif name in LEAVE:
            return Back()
        return None

    def _press(self, index: int) -> Move | None:
        item = self.buttons[index - len(self.keys)]
        return item.act() if item.enabled else None

    def _over(self, at: Point, stage: Stage) -> tuple[int, Box] | None:
        for index, box in enumerate(self.boxes(stage)):
            if box.holds(at):
                return index, box
        return None

    def point(self, at: Point, stage: Stage) -> None:
        """Focus the row or button the pointer is over."""
        over = self._over(at, stage)
        if over is not None:
            self.focus = over[0]

    def press(self, at: Point, stage: Stage) -> Move | None:
        """Step a setting clicked on its value, or press a button clicked."""
        over = self._over(at, stage)
        if over is None:
            return None
        index, box = over
        self.focus = index
        self.listening = None
        if index >= len(self.keys):
            return self._press(index)
        if self._binds(self.keys[index]):
            self.listening = self.keys[index]
            return None
        value_from = box.x + box.width * 0.5
        if at.x >= value_from:
            by = -1 if at.x < box.x + box.width * 0.74 else 1
            return self.step(self.keys[index], by)
        return None
