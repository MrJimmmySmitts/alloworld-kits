"""What a game offers (:mod:`arcadeshell.offer`), over the whole play: a button each, Qt."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from arcadekit.upgrades import Upgrade
from arcadeshell.offer import Offer
from sketchkit.palette import Palette

WIDTH = 380  # pixels: how wide a choice is, at most


class OfferPanel(QWidget):
    """The offer over the play, ``choose`` told the key of the one pressed; hidden without one."""

    def __init__(self, choose: Callable[[str], None], parent: QWidget) -> None:
        """Start hidden; :meth:`show_offer` fills it."""
        super().__init__(parent)
        self._choose = choose
        self._shown: tuple[Offer, Palette] | None = None
        self.buttons: list[QPushButton] = []
        self.setObjectName("offerPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.title = QLabel("")
        self.title.setObjectName("offerTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._column = QVBoxLayout(self)
        self._column.setSpacing(12)
        self._column.addStretch(1)
        self._column.addWidget(self.title)
        self._column.addStretch(1)
        self.setVisible(False)

    def show_offer(self, offer: Offer | None, colours: Palette, *, ready: bool) -> None:
        """Show ``offer`` over the whole parent (``None``: hide), its choices once ``ready``."""
        if offer is None:
            self._shown = None
            self.setVisible(False)
            return
        if self._shown != (offer, colours):
            self._shown = (offer, colours)
            self.title.setText(offer.title)
            self.setStyleSheet(_style(colours))
            self._make(offer.choices)
            parent = self.parentWidget()
            if parent is not None:
                self.setGeometry(parent.rect())
            self.setVisible(True)
            self.raise_()
        for button in self.buttons:
            if button.isEnabled() != ready:
                button.setEnabled(ready)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Keep a click beside the choices from the game under them."""
        event.accept()

    def _make(self, choices: tuple[Upgrade, ...]) -> None:
        for button in self.buttons:
            self._column.removeWidget(button)
            button.deleteLater()
        self.buttons = []
        for number, choice in enumerate(choices, 1):
            button = QPushButton(f"{number}  ·  {choice.name}\n{choice.text}".rstrip())
            # Clicked, it leaves the keys with the game: taking them would pause it.
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setMinimumWidth(WIDTH)
            button.clicked.connect(lambda _checked=False, key=choice.key: self._choose(key))
            at = self._column.count() - 1  # (over the stretch below)
            self._column.insertWidget(at, button, 0, Qt.AlignmentFlag.AlignHCenter)
            self.buttons.append(button)


def _style(p: Palette) -> str:
    return f"""
    QWidget#offerPanel {{ background: {p.bg}; border: 1px solid {p.border}; }}
    QLabel#offerTitle {{ color: {p.text}; font-size: 16pt; font-weight: 700; }}
    QPushButton, QPushButton:disabled {{
        background: {p.raised}; color: {p.text}; border: 1px solid {p.border};
        border-radius: 12px; padding: 12px 20px; font-size: 11pt; font-weight: 600;
    }}
    QPushButton:hover {{ border: 1px solid {p.primary}; }}
    """
