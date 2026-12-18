"""The score bar over a game: its counter, the record, the time, a variant, Pause and New game.

The counter is the score, or what the game says (Minesweeper's mines left).
The record is the best score, or the fastest win for a game against the clock.
A game may add a figure of its own (such as its lives). A game with variants
(such as difficulties) gets a button for each, or a list if there are more than
:data:`BUTTONS`; one with modes gets a button for each mode too; one with a map,
a Map button.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from arcadeshell.qt.style import set_kind
from arcadeshell.spec import join_variant, split_variant
from recordkit.words import clock_text

BUTTONS = 5  # the most variants shown as buttons (more: a list)
LOCK = "\N{LOCK}"  # by the name of a variant whose game won't open yet


class ScoreBar(QFrame):
    """Score, best and time on the left; Pause and New game on the right."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the bar; :meth:`show_play` fills it in."""
        super().__init__(parent)
        self._variant_names: tuple[tuple[str, str], ...] = ()
        self.setObjectName("card")
        row = QHBoxLayout(self)
        row.setContentsMargins(20, 10, 20, 10)
        row.setSpacing(28)
        self.score, self.score_caption = self._figure(row, "SCORE")
        self.best, self.best_caption = self._figure(row, "BEST")
        self.time, _ = self._figure(row, "TIME")
        self.status, self.status_caption = self._figure(row, "")
        self._show_status(on=False)
        row.addStretch(1)
        self._variants = QHBoxLayout()
        self._variants.setSpacing(6)
        row.addLayout(self._variants)
        self.variant_buttons: dict[str, QPushButton] = {}
        self.variant_list: QComboBox | None = None  # in place of the buttons, if there are many
        self.mode_buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._chosen = ("", "")  # the variant and mode pressed
        self.map = QPushButton("Map")
        set_kind(self.map, kind="secondary", size="small")
        self.map.setToolTip("The whole of it: click a place to go there (M)")
        self.map.setVisible(False)
        row.addWidget(self.map)
        self.pause = QPushButton("Pause")
        set_kind(self.pause, kind="secondary", size="small")
        self.pause.setToolTip("Pause or carry on (Space)")
        row.addWidget(self.pause)
        self.again = QPushButton("New game")
        set_kind(self.again, kind="primary", size="small")
        self.again.setToolTip("Start again (Enter, once a game is over)")
        row.addWidget(self.again)
        for button in (self.map, self.pause, self.again):
            # Clicked, they leave the keys with the game: taking them would pause it
            # (it pauses when it loses them), and Pause would then carry it on at once.
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    @staticmethod
    def _figure(row: QHBoxLayout, caption: str) -> tuple[QLabel, QLabel]:
        box = QVBoxLayout()
        box.setSpacing(0)
        name = QLabel(caption)
        name.setObjectName("tiny")
        box.addWidget(name)
        value = QLabel("0")
        value.setObjectName("coinCount")
        box.addWidget(value)
        row.addLayout(box)
        return value, name

    def set_captions(self, counter: str, *, timed: bool, status: str | None = None) -> None:
        """Name the counter, the record (the best score, or time), and the game's own figure.

        ``status`` names the game's own figure (``None``: it has none).
        """
        self.score_caption.setText(counter)
        self.best_caption.setText("BEST TIME" if timed else "BEST")
        self.status_caption.setText(status or "")
        self._show_status(on=status is not None)

    def _show_status(self, *, on: bool) -> None:
        self.status.setVisible(on)
        self.status_caption.setVisible(on)

    def set_variants(
        self,
        variants: tuple[tuple[str, str], ...],
        chosen: str,
        pick: Callable[[str], None],
        modes: tuple[tuple[str, str], ...] = (),
    ) -> None:
        """Show a button for each variant and mode (none if there's only one), ``chosen`` pressed.

        ``chosen`` and what ``pick`` is given are the variant joined with its mode
        (:func:`~arcadeshell.spec.join_variant`), if the game has modes.
        """
        self._clear()
        self._chosen = split_variant(chosen) if modes else (chosen, "")

        def choose(variant: str | None = None, mode: str | None = None) -> None:
            plain = self._chosen[0] if variant is None else variant
            pick(join_variant(plain, self._chosen[1] if mode is None else mode))

        self._variant_names = variants
        if len(variants) > BUTTONS:
            self.variant_list = QComboBox()
            for key, name in variants:
                self.variant_list.addItem(name, key)
            self.variant_list.setCurrentIndex(max(_index(variants, self._chosen[0]), 0))
            self.variant_list.setToolTip("A new game at this size")
            self.variant_list.activated.connect(
                lambda index: choose(variant=variants[index][0])
            )  # fmt: skip
            self._variants.addWidget(self.variant_list)
        else:
            for key, name in variants if len(variants) > 1 else ():
                button = self._choice(name, f"A new game at {name}", self._group)
                button.setChecked(key == self._chosen[0])
                button.clicked.connect(lambda _checked=False, key=key: choose(variant=key))
                self.variant_buttons[key] = button
        for key, name in modes if len(modes) > 1 else ():
            button = self._choice(name, f"A new game, {name}", self._mode_group)
            button.setChecked(key == self._chosen[1])
            button.clicked.connect(lambda _checked=False, key=key: choose(mode=key))
            self.mode_buttons[key] = button

    def show_shut(self, shut: frozenset[str]) -> None:
        """Put a lock by the name of each variant in ``shut`` (its game won't open yet)."""
        for key, name in self._variant_names:
            label = f"{name} {LOCK}" if key in shut else name
            if key in self.variant_buttons:
                self.variant_buttons[key].setText(label)
            if self.variant_list is not None:
                self.variant_list.setItemText(self.variant_list.findData(key), label)

    def show_chosen(self, chosen: str, *, modes: bool) -> None:
        """Press the buttons of ``chosen`` (joined with its mode, if ``modes``)."""
        self._chosen = split_variant(chosen) if modes else (chosen, "")
        variant, mode = self._chosen
        if variant in self.variant_buttons:
            self.variant_buttons[variant].setChecked(True)
        if self.variant_list is not None:
            self.variant_list.setCurrentIndex(max(self.variant_list.findData(variant), 0))
        if mode in self.mode_buttons:
            self.mode_buttons[mode].setChecked(True)

    def _choice(self, name: str, tip: str, group: QButtonGroup) -> QPushButton:
        button = QPushButton(name)
        set_kind(button, kind="choice")
        button.setCheckable(True)
        button.setToolTip(tip)
        group.addButton(button)
        self._variants.addWidget(button)
        return button

    def _clear(self) -> None:
        for group, buttons in ((self._group, self.variant_buttons),
                               (self._mode_group, self.mode_buttons)):  # fmt: skip
            for button in buttons.values():
                group.removeButton(button)
                button.deleteLater()
        if self.variant_list is not None:
            self.variant_list.deleteLater()
        self.variant_buttons, self.mode_buttons, self.variant_list = {}, {}, None

    def show_play(
        self,
        counter: int,
        record: str,
        seconds: float,
        *,
        paused: bool,
        status: str = "",
        mapping: bool = False,
    ) -> None:
        """Show the counter, the record to beat, the time, the game's own figure, and Pause.

        ``mapping``: the map is open (its button goes back to the game).
        """
        self.score.setText(f"{counter:,}")
        self.best.setText(record)
        self.time.setText(clock_text(seconds))
        self.status.setText(status)
        self.pause.setText("Carry on" if paused else "Pause")
        self.map.setText("Back to play" if mapping else "Map")


def _index(choices: tuple[tuple[str, str], ...], key: str) -> int:
    """Return where ``key`` is among ``choices`` (-1 if it isn't)."""
    return next((at for at, (choice, _name) in enumerate(choices) if choice == key), -1)
