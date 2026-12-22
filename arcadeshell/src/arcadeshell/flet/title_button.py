"""A button beside a game's title on the phone (Flet), such as its menu, records or prizes."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

SIDES = 12.0  # pixels either side of the words: half Flet's own, so four fit across a phone


def title_button(
    words: str, press: Callable[[], object], *, visible: bool = True
) -> ft.OutlinedButton:
    """Return a button saying ``words`` that calls ``press``: outlined, as Pause is."""
    return ft.OutlinedButton(
        words,
        on_click=lambda _e: press(),
        visible=visible,
        style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=SIDES)),
    )
