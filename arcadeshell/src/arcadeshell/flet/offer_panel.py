"""What a game offers (:mod:`arcadeshell.offer`), over the whole play: a button each, Flet.

A panel that hasn't changed sends the phone nothing.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

from arcadekit.upgrades import Upgrade
from arcadeshell.offer import Offer

if TYPE_CHECKING:
    from sketchkit.palette import Palette


class OfferPanel:
    """The offer over the play, ``choose`` told the key of the one tapped; hidden without one."""

    def __init__(self, choose: Callable[[str], None], colours: Callable[[], Palette]) -> None:
        """Start hidden; ``colours`` gives the app's as they are now."""
        self._choose = choose
        self._colours = colours
        self._shown: Offer | None = None
        self.control = ft.Container(
            left=0, top=0, right=0, bottom=0, padding=16, visible=False,
            on_click=lambda _e: None,  # (a tap beside the choices isn't the game's)
        )  # fmt: skip

    def show(self, offer: Offer | None) -> bool:
        """Show ``offer`` (``None``: hide); return whether anything changed."""
        if offer == self._shown:
            return False
        self._shown = offer
        self.control.visible = offer is not None
        self.control.content = None if offer is None else self._column(offer)
        self.control.bgcolor = self._colours().bg
        return True

    def _column(self, offer: Offer) -> ft.Control:
        title = ft.Text(
            offer.title, size=20, weight=ft.FontWeight.W_700, color=self._colours().text,
            text_align=ft.TextAlign.CENTER,
        )  # fmt: skip
        return ft.Column(
            [title, *(self._button(choice) for choice in offer.choices)],
            spacing=12,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            scroll=ft.ScrollMode.AUTO,  # (a short screen still reaches the last)
        )

    def _button(self, choice: Upgrade) -> ft.Control:
        colours = self._colours()
        return ft.Container(
            ft.Column(
                [
                    ft.Text(choice.name, size=16, weight=ft.FontWeight.W_700,
                            color=colours.primary),
                    ft.Text(choice.text, size=14, color=colours.text),
                ],
                spacing=4,
            ),
            key=choice.key,
            padding=16,
            bgcolor=colours.raised,
            border=ft.Border.all(1, colours.border),
            border_radius=12,
            on_click=lambda _e: self._choose(choice.key),
        )  # fmt: skip
