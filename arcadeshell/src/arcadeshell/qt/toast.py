"""What a full-window game's host says, over the foot of the window for a while (Qt).

A window with no status bar has nowhere else to say it. It takes no clicks and no keys, so
play goes on under it.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QLabel, QWidget

ABOVE = 24  # pixels up from the foot of what it's over
SHARE = 0.8  # the most of the width it takes, before its words wrap


class Toast(QLabel):
    """A line of words over ``over``, styled as ``#toast``; hidden till there's one."""

    def __init__(self, over: QWidget) -> None:
        """Sit over the foot of ``over``, whatever its size."""
        super().__init__("", over)
        self._over = over
        self.setObjectName("toast")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._gone = QTimer(self)
        self._gone.setSingleShot(True)
        self._gone.timeout.connect(self.hide)
        self.hide()
        over.installEventFilter(self)

    def say(self, message: str, milliseconds: int) -> None:
        """Show ``message`` for ``milliseconds`` (``""``: show nothing)."""
        self.setText(message)
        self.setVisible(bool(message))
        if message:
            self._place()
            self._gone.start(milliseconds)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Keep to the foot of what it's over as that's resized."""
        if event.type() == QEvent.Type.Resize and watched is self._over:
            self._place()
        return super().eventFilter(watched, event)

    def _place(self) -> None:
        over = self._over
        most = int(over.width() * SHARE)
        self.setWordWrap(False)
        size = self.sizeHint()
        if size.width() > most:
            self.setWordWrap(True)
            size.setWidth(most)
            size.setHeight(self.heightForWidth(most))
        left, top = (over.width() - size.width()) // 2, over.height() - size.height() - ABOVE
        self.setGeometry(left, top, size.width(), size.height())
        self.raise_()
