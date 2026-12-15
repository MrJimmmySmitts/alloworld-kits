"""The records after a game, on the phone: a :class:`StandingsPopup`.

It pops up over the game once a game wins or places: the board just played on,
the new game marked, with lists to pick any other variant (and mode) and look
at its top 10. Play again starts a new game at the variant just played; Close
leaves the screen as it is.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

import flet as ft

from arcadeshell.records import Standings, browsing
from arcadeshell.spec import GameSpec, join_variant, split_variant
from recordkit.board import Board
from sketchkit.palette import Palette


class StandingsPopup:
    """A game's records in a pop-up: the board just played on first, any other a pick away."""

    def __init__(
        self,
        page: ft.Page,
        spec: GameSpec[Any],
        variant: str,
        first: Standings,
        *,
        boards: Callable[[str], Board],
        again: Callable[[], None],
        colours: Palette,
    ) -> None:
        """Build the pop-up for ``first`` (the board at ``variant``); :meth:`show` shows it."""
        self.page = page
        self.spec = spec
        self.colours = colours
        self._played = (variant, first)
        self._boards = boards
        self._again = again
        plain, mode = split_variant(variant) if spec.modes else (variant, "")
        self.variants = _picker(spec.variants, plain, self._picked)
        self.modes = _picker(spec.modes, mode, self._picked)
        pickers: list[ft.Control] = [p for p in (self.variants, self.modes) if p is not None]
        self.heading = ft.Text("", size=20, weight=ft.FontWeight.W_700)
        self.rows = ft.Column([], spacing=4, tight=True)
        self.note = ft.Text("", size=12, color=colours.muted)
        self.dialog = ft.AlertDialog(
            title=self.heading,
            content=ft.Column(
                [ft.Row(pickers, wrap=True), self.rows, self.note], tight=True, spacing=12
            ),
            actions=[
                ft.TextButton("Close", on_click=lambda _e: self.close()),
                ft.FilledButton("Play again", on_click=lambda _e: self.play_again()),
            ],
        )
        self.show_standings(first)

    @property
    def chosen(self) -> str:
        """Return the variant (and mode) picked to look at."""
        plain = self.variants.value if self.variants is not None else ""
        mode = self.modes.value if self.modes is not None else ""
        return join_variant(str(plain), str(mode)) if self.spec.modes else str(plain)

    def show(self) -> None:
        """Pop it up."""
        self.page.show_dialog(self.dialog)

    def close(self) -> None:
        """Take it down."""
        self.page.pop_dialog()

    def play_again(self) -> None:
        """Take it down and start a new game."""
        self.close()
        self._again()

    def show_standings(self, standings: Standings) -> None:
        """Show ``standings``: the heading, a row a game (the new one marked), the note."""
        self.heading.value = standings.heading
        self.rows.controls = [
            ft.Row(
                [
                    _cell(f"✦ {row.place}" if row.new else row.place, 64, row.new),
                    _cell(row.value, 88, row.new, ft.TextAlign.RIGHT),
                    _cell(row.when, 112, row.new),
                ],
                spacing=12,
            )
            for row in standings.rows
        ]
        self.note.value = standings.note
        self.note.visible = bool(standings.note)

    def pick(self, variant: str) -> None:
        """Look at the board at ``variant`` (with its mode, if the game has modes)."""
        plain, mode = split_variant(variant) if self.spec.modes else (variant, "")
        if self.variants is not None:
            self.variants.value = plain
        if self.modes is not None:
            self.modes.value = mode
        self._picked()

    def _picked(self) -> None:
        variant = self.chosen
        played, first = self._played
        self.show_standings(first if variant == played else browsing(self._boards(variant)))
        with contextlib.suppress(RuntimeError):  # not popped up yet
            self.dialog.update()


def _cell(text: str, width: float, bold: bool, align: ft.TextAlign = ft.TextAlign.LEFT) -> ft.Text:
    weight = ft.FontWeight.W_700 if bold else ft.FontWeight.W_400
    return ft.Text(text, size=14, width=width, text_align=align, weight=weight)


def _picker(
    choices: tuple[tuple[str, str], ...], chosen: str, picked: Callable[[], None]
) -> ft.Dropdown | None:
    """Return a list of ``choices``, ``chosen`` showing (``None``: there are none)."""
    if not choices:
        return None
    return ft.Dropdown(
        options=[ft.DropdownOption(key=key, text=name) for key, name in choices],
        value=chosen,
        dense=True,
        on_select=lambda _event: picked(),
    )
