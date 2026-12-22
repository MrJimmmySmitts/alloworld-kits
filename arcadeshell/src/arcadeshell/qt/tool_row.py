"""The row of buttons under a game for what the player carries (:mod:`arcadeshell.tools`), Qt."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from arcadeshell.qt.style import set_kind
from arcadeshell.tools import Tool


class ToolRow(QWidget):
    """A button for each tool, ``use`` told the key of the one pressed; hidden with none."""

    def __init__(self, use: Callable[[str], None], parent: QWidget | None = None) -> None:
        """Start empty; :meth:`show_tools` fills it."""
        super().__init__(parent)
        self._use = use
        self._shown: tuple[Tool, ...] = ()
        self.buttons: dict[str, QPushButton] = {}
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(8)
        self._row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setVisible(False)

    def show_tools(self, tools: tuple[Tool, ...]) -> None:
        """Show ``tools`` as they are now (nothing is touched while they stay the same)."""
        if tools == self._shown:
            return
        if [tool.key for tool in tools] != list(self.buttons):
            self._make(tools)
        for number, tool in enumerate(tools, 1):
            button = self.buttons[tool.key]
            button.setText(f"{tool.name} · {tool.count}")
            button.setToolTip(f"{tool.tip} ({number})".lstrip())
            button.setEnabled(tool.ready or tool.held)  # (held stays lit; Play checks ready)
            kind = "primary" if tool.held else "secondary"
            if button.property("kind") != kind:
                set_kind(button, kind=kind, size="small")
        self._shown = tools
        self.setVisible(bool(tools))

    def _make(self, tools: tuple[Tool, ...]) -> None:
        for button in self.buttons.values():
            self._row.removeWidget(button)
            button.deleteLater()
        self.buttons = {}
        for tool in tools:
            button = QPushButton()
            # Clicked, it leaves the keys with the game: taking them would pause it.
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, key=tool.key: self._use(key))
            self._row.addWidget(button)
            self.buttons[tool.key] = button
