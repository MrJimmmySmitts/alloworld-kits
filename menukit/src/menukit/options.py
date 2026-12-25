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

from hudkit.pieces import Page
from menukit.menu import Button, Item, button_size
from menukit.pieces import Control, Controls, Heading
from menukit.screen import CHOOSE, DOWN, LEAVE, LEFT, RIGHT, UP, Back, Box, Move, Stage
from settingskit.options import KeyBind
from settingskit.sheet import Settings
from sketchkit.sketch import Point, Sketch

ROW_WIDTH = 1040.0
ROW_SHARE = 0.92  # of the stage's width: the most a row takes
ROW_HEIGHT = 72.0
UPRIGHT_ROW = 96.0  # its height on an upright stage
ROW_GAP = 14.0
BUTTON_GAP = 18.0
ROWS_FROM = 0.32  # of the stage's height down: where the rows start
VALUE_FROM = 0.5  # of a row's width across: where its value starts
VALUE_MIDDLE = 0.74
BOTTOM = 0.03  # of the stage's height, kept clear under the last button


class Row(Control["OptionsScreen"]):
    """A setting as a piece: its label, and its value to step or bind."""

    def __init__(self, setting: str, index: int, box: Box) -> None:
        """Make the row of the setting called ``setting``."""
        super().__init__(f"row {setting}", index, box)
        self.setting = setting

    def draw(self, sketch: Sketch, box: Box, game: OptionsScreen) -> None:
        """Draw it in its screen's look."""
        key = self.setting
        if game.binds(key):
            value = "Press a key…" if key == game.listening else f"[  {game.shown(key)}  ]"
        else:
            value = f"‹  {game.shown(key)}  ›"
        label = game.settings.sheet.option(key).label
        game.styled.row(sketch, box, label, value, focused=self.index == game.focus)

    def press(self, at: Point, box: Box, game: OptionsScreen) -> Move | None:
        """Listen for a key to bind, or step the value: back on its left half, on on its right."""
        if game.binds(self.setting):
            game.listening = self.setting
            return None
        if at.x < box.x + box.width * VALUE_FROM:
            return None
        return game.step(self.setting, -1 if at.x < box.x + box.width * VALUE_MIDDLE else 1)


class OptionsScreen(Controls):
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
        button_width, button_height, _gap = button_size(stage)
        row_width = min(ROW_WIDTH, stage.width * ROW_SHARE)
        row_height = UPRIGHT_ROW if stage.upright else ROW_HEIGHT
        buttons = len(self.buttons) * (button_height + BUTTON_GAP) + BUTTON_GAP
        room = stage.height * (1 - BOTTOM) - y - buttons  # (what the rows may take)
        rows = len(self.keys) * (row_height + ROW_GAP)
        squeeze = min(1.0, room / rows) if rows else 1.0  # many rows: each a little less tall
        height, gap = row_height * squeeze, ROW_GAP * squeeze
        for _ in self.keys:
            boxes.append(Box(stage.middle - row_width / 2, y, row_width, height))
            y += height + gap
        y += BUTTON_GAP
        for _ in self.buttons:
            boxes.append(Box(stage.middle - button_width / 2, y, button_width, button_height))
            y += button_height + BUTTON_GAP
        return boxes

    def layout(self, stage: Stage) -> Page[OptionsScreen]:
        """Return the title, each setting's row and the buttons."""
        boxes = self.boxes(stage)
        rows = len(self.keys)
        return Page((
            Heading(self.title, self.subtitle, stage.height * 0.14, stage),
            *(Row(key, index, boxes[index]) for index, key in enumerate(self.keys)),
            *(Button(item, index, boxes[index], stays=True)
              for index, item in enumerate(self.buttons, rows)),
        ))  # fmt: skip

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
            if other != key and self.binds(other) and settings[other] == name:
                settings.set(other, old)
        settings.set(key, name)
        return None

    def binds(self, key: str) -> bool:
        """Return whether the setting ``key`` is a key to bind."""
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
            if on_row and self.binds(self.keys[self.focus]):
                self.listening = self.keys[self.focus]
                return None
            if on_row:
                return self.step(self.keys[self.focus], 1)
            item = self.buttons[self.focus - len(self.keys)]
            return item.act() if item.enabled else None
        elif name in LEAVE:
            return Back()
        return None

    def press(self, at: Point, stage: Stage) -> Move | None:
        """Press the row or button clicked; a binding listening leaves off."""
        if self.control_at(at, stage) is not None:
            self.listening = None
        return super().press(at, stage)
