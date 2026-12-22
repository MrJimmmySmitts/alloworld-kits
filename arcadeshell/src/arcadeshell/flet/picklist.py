"""A compact list to pick one thing from: what's picked, and the rest in a menu (Flet).

Three of them share a phone's width side by side, where Flet's own drop-downs, wide
with their arrows and padding, would take a row or two each.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

if TYPE_CHECKING:
    from sketchkit.palette import Palette

Choices = tuple[tuple[str, str], ...]


class PickList:
    """What's picked of some (key, name) choices; ``pick`` is told the key of another."""

    def __init__(self, tip: str, colours: Palette, pick: Callable[[str], None]) -> None:
        """Start empty and hidden, ``tip`` saying what's picked; :meth:`show` fills it."""
        self._pick = pick
        self.value = ""
        self.choices: Choices = ()
        self.shut: frozenset[str] = frozenset()
        self.name = ft.Text(
            "", size=14, color=colours.text, max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS, expand=True,
        )  # fmt: skip
        face = ft.Container(
            ft.Row([self.name, ft.Icon(ft.Icons.ARROW_DROP_DOWN, size=20, color=colours.muted)],
                   spacing=0),
            padding=ft.Padding.only(left=12, right=4),
            height=44,
            bgcolor=colours.field,
            border=ft.Border.all(1, colours.border),
            border_radius=12,
        )  # fmt: skip
        self.control = ft.PopupMenuButton(
            content=face, items=[], tooltip=tip, expand=True, visible=False
        )

    def show(self, choices: Choices, value: str, shut: frozenset[str] = frozenset()) -> bool:
        """Show ``value`` picked of ``choices``, a lock by those in ``shut``; say if it changed.

        With one choice or none there's nothing to pick, so it's hidden.
        """
        if (choices, value, shut) == (self.choices, self.value, self.shut):
            return False
        self.choices, self.value, self.shut = choices, value, shut
        self.name.value = dict(choices).get(value, "")
        self.control.items = [self._item(key, name) for key, name in choices]
        self.control.visible = len(choices) > 1
        return True

    def update(self) -> None:
        """Send it to the phone, if it's on the page yet."""
        with contextlib.suppress(RuntimeError):
            self.control.update()

    def _item(self, key: str, name: str) -> ft.PopupMenuItem:
        return ft.PopupMenuItem(
            content=name,
            icon=ft.Icons.LOCK_OUTLINE if key in self.shut else None,
            checked=True if key == self.value else None,
            on_click=lambda _e: self._chosen(key),
        )

    def _chosen(self, key: str) -> None:
        if key != self.value:
            self._pick(key)
