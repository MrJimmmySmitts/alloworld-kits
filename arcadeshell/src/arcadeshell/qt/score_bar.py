"""The score bar over a game: its counter, the record, the time, a variant, Pause and New game.

The counter is the score, or what the game says (Minesweeper's mines left).
The record is the best score, or the fastest win for a game against the clock.
A game may add a figure of its own (such as its lives). Its variants and modes are
picked from :class:`~arcadeshell.qt.pickers.Pickers`; one with a map gets a Map button.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from arcadeshell.qt.pickers import Pickers
from arcadeshell.qt.style import set_kind
from recordkit.words import clock_text


class ScoreBar(QFrame):
    """Score, best and time on the left; Pause and New game on the right."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the bar; :meth:`show_play` fills it in."""
        super().__init__(parent)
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
        self.pickers = Pickers()
        row.addWidget(self.pickers)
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

    @property
    def variant_buttons(self) -> dict[str, QPushButton]:
        """Return the variants' buttons, by key (none: they're in a list)."""
        return self.pickers.variant_buttons

    @property
    def variant_list(self) -> QComboBox | None:
        """Return the variants' list (``None``: they have buttons, or there's one)."""
        return self.pickers.variant_list

    @property
    def mode_buttons(self) -> dict[str, QPushButton]:
        """Return the modes' buttons, by key (none: they're in a list)."""
        return self.pickers.mode_buttons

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
        self.pause.setText("Resume" if paused else "Pause")
        self.map.setText("Back to play" if mapping else "Map")
