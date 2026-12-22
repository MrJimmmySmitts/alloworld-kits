"""The records after a game, on the desktop: a :class:`StandingsDialog`.

It opens over the game's page once a game wins or places: the board just played
on, the new game marked, with lists to pick any other variant (and mode) and
look at its top 10. Play again starts a new game at the variant just played;
Close (or Esc) leaves the page as it is.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from arcadeshell.qt.drop_down import DropDown
from arcadeshell.qt.style import set_kind
from arcadeshell.records import Standings, browsing
from arcadeshell.spec import GameSpec, join_variant, split_variant
from recordkit.board import Board


class StandingsDialog(QDialog):
    """A game's records: the board just played on first, any other a pick away."""

    def __init__(
        self,
        spec: GameSpec[Any],
        variant: str,
        first: Standings,
        *,
        boards: Callable[[str], Board],
        again: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        """Show ``first`` (the board at ``variant``); ``boards`` gives any other variant's."""
        super().__init__(parent)
        self.setWindowTitle(f"{spec.name} records")
        self.spec = spec
        self._played = (variant, first)
        self._boards = boards
        self._again = again
        outer = QVBoxLayout(self)
        outer.setSpacing(12)
        self.heading = QLabel("")
        self.heading.setObjectName("pageTitle")
        outer.addWidget(self.heading)
        plain, mode = split_variant(variant) if spec.modes else (variant, "")
        pickers = QHBoxLayout()
        self.variants = _picker(spec.variants, plain, self._picked)
        self.modes = _picker(spec.modes, mode, self._picked)
        for picker in (self.variants, self.modes):
            if picker is not None:
                pickers.addWidget(picker)
        pickers.addStretch(1)
        outer.addLayout(pickers)
        self.table = QWidget()
        self.grid = QGridLayout(self.table)
        self.grid.setHorizontalSpacing(24)
        self.grid.setVerticalSpacing(4)
        outer.addWidget(self.table)
        self.note = QLabel("")
        self.note.setObjectName("faint")
        outer.addWidget(self.note)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.play_again = QPushButton("Play again")
        set_kind(self.play_again, kind="primary")
        self.play_again.clicked.connect(lambda _checked=False: self._play_again())
        self.close_button = QPushButton("Close")
        set_kind(self.close_button, kind="secondary")
        self.close_button.clicked.connect(lambda _checked=False: self.reject())
        buttons.addWidget(self.close_button)
        buttons.addWidget(self.play_again)
        outer.addLayout(buttons)
        self.show_standings(first)

    @property
    def chosen(self) -> str:
        """Return the variant (and mode) picked to look at."""
        plain = self.variants.currentData() if self.variants is not None else ""
        mode = self.modes.currentData() if self.modes is not None else ""
        return join_variant(str(plain), str(mode)) if self.spec.modes else str(plain)

    def show_standings(self, standings: Standings) -> None:
        """Show ``standings``: the heading, a row a game (the new one marked), the note."""
        self.heading.setText(standings.heading)
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        for line, row in enumerate(standings.rows):
            texts = (row.place, row.value, row.when)
            for column, text in enumerate(texts):
                label = QLabel(f"✦ {text}" if row.new and column == 0 else text)
                if column == 1:
                    label.setAlignment(Qt.AlignmentFlag.AlignRight)
                if row.new:
                    font = label.font()
                    font.setBold(True)
                    label.setFont(font)
                self.grid.addWidget(label, line, column)
        self.note.setText(standings.note)
        self.note.setVisible(bool(standings.note))
        self.adjustSize()

    def _picked(self) -> None:
        variant = self.chosen
        played, first = self._played
        self.show_standings(first if variant == played else browsing(self._boards(variant)))

    def _play_again(self) -> None:
        self.accept()
        self._again()


def _picker(
    choices: tuple[tuple[str, str], ...], chosen: str, picked: Callable[[], None]
) -> QComboBox | None:
    """Return a list of ``choices``, ``chosen`` showing (``None``: there are none)."""
    if not choices:
        return None
    picker = DropDown()
    for key, name in choices:
        picker.addItem(name, key)
    picker.setCurrentIndex(max(picker.findData(chosen), 0))
    picker.currentIndexChanged.connect(lambda _index: picked())
    return picker
