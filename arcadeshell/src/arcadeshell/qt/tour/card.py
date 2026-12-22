"""The spotlight tour's card: the stop's title and words, where the tour is, and its buttons.

Back, Next (Done at the last stop) and Skip tour. The buttons take no focus: the
spotlight keeps it, so the arrow keys, Enter and Esc work whatever was clicked last. It's
styled by the app's stylesheet: ``#card``, ``#heading``, ``#subtitle`` and ``#small``, and
buttons of the kinds ``ghost``, ``secondary`` and ``primary``.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from arcadeshell.qt.style import set_kind
from arcadeshell.tour import Stop, step_text

CARD_WIDTH = 320
"""The card's width, in pixels: room for two or three lines of words."""
KEYS_HINT = "← → to move  ·  Esc to leave"


def _label(text: str, name: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    return label


def _button(text: str, kind: str) -> QPushButton:
    button = QPushButton(text)
    set_kind(button, kind=kind)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    button.setAutoDefault(False)
    return button


class TourCard(QFrame):
    """The card beside the spotlight, about the stop it lights."""

    def __init__(self, style: str, parent: QWidget | None = None) -> None:
        """Build the card, styled by the stylesheet ``style``; :meth:`show_stop` fills it.

        It carries the stylesheet itself: the spotlight it sits on lies over the
        whole window, outside the styled page.
        """
        super().__init__(parent)
        self.setObjectName("card")
        self.setStyleSheet(style)
        self.setFixedWidth(CARD_WIDTH)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 16, 24, 16)
        box.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.title = _label("", "heading")
        top.addWidget(self.title, 1)
        self.step = _label("", "small")
        top.addWidget(self.step, alignment=Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)
        self.text = _label("", "subtitle")
        self.text.setWordWrap(True)
        box.addWidget(self.text)
        box.addSpacing(8)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.skip = _button("Skip tour", "ghost")
        buttons.addWidget(self.skip)
        buttons.addStretch(1)
        self.back = _button("‹ Back", "secondary")
        buttons.addWidget(self.back)
        self.next = _button("Next ›", "primary")
        buttons.addWidget(self.next)
        box.addLayout(buttons)
        box.addWidget(_label(KEYS_HINT, "small"), alignment=Qt.AlignmentFlag.AlignHCenter)

    def show_stop(self, stop: Stop, index: int, count: int) -> None:
        """Show ``stop``, the one at ``index`` (from 0) of ``count``, and size to it."""
        self.title.setText(stop.title)
        self.step.setText(step_text(index, count))
        self.text.setText(stop.text)
        self.back.setVisible(index > 0)
        last = index == count - 1
        self.next.setText("Done" if last else "Next ›")
        self.skip.setVisible(not last)
        self.adjustSize()
