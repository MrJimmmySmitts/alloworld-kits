"""The row of buttons under a game for what the player carries (:mod:`arcadeshell.tools`), Flet.

Each is a tap wide enough for a thumb: how many are carried over the name. They share
the screen's width, and a row that hasn't changed sends the phone nothing.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

from arcadeshell.tools import Tool

if TYPE_CHECKING:
    from sketchkit.palette import Palette

HEIGHT = 52  # pixels: a finger's worth
UNREADY = 0.45  # how faint one that can't be used now is


class ToolRow:
    """A button for each tool, ``use`` told the key of the one tapped; hidden with none."""

    def __init__(self, use: Callable[[str], None], colours: Callable[[], Palette]) -> None:
        """Start empty; ``colours`` gives the app's as they are now."""
        self._use = use
        self._colours = colours
        self._shown: tuple[Tool, ...] = ()
        self.control = ft.Row([], spacing=8, visible=False)

    def show(self, tools: tuple[Tool, ...]) -> bool:
        """Show ``tools`` as they are now; return whether anything changed."""
        if tools == self._shown:
            return False
        self._shown = tools
        self.control.controls = [self._button(tool) for tool in tools]
        self.control.visible = bool(tools)
        return True

    def _button(self, tool: Tool) -> ft.Control:
        colours = self._colours()
        back, front = (
            (colours.primary, colours.on_primary)
            if tool.held
            else (colours.primary_soft, colours.primary)
        )
        return ft.Container(
            ft.Column(
                [
                    ft.Text(str(tool.count), size=16, weight=ft.FontWeight.W_700, color=front),
                    ft.Text(tool.name, size=12, color=front, max_lines=1),
                ],
                spacing=0,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            key=tool.key,
            expand=True,
            height=HEIGHT,
            bgcolor=back,
            border_radius=12,
            opacity=1.0 if tool.ready or tool.held else UNREADY,
            on_click=(lambda _e: self._use(tool.key)) if tool.ready else None,
        )
