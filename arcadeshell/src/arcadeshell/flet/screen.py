"""A game on the phone: its figures, the play area, its controls, Pause, New game and help.

The play area (:class:`~arcadeshell.flet.board.Board`) is inside a gesture
detector. While the screen is up, a loop on the page's event loop moves the game
on by the time between frames (about 60 a second, fewer if the phone can't keep
up) and redraws it, updating only the canvases and figures that changed (a still
frame sends nothing): zoomed and moved, for a game bigger than the screen, with
a map of the whole behind the Map button, in place of the game (a tap on it
goes there). Taps and presses and holds go to the game as
its spec says; so do the controls under the play area, kept there so a finger
doesn't cover the game: arrow buttons, two thumb sticks (move and aim), a strip
to slide along (a paddle), or buttons. Where the spec says, a tap on the play
area once it's over starts again (and plays on). A game with variants (such as
difficulties) gets a button for each (a list, if there are more than fit), and
one with modes a button for each of those; the pick last made is remembered by
the app. How to play is behind the help button, in a pop-up. The frames drawn a
second show faintly, to see how the phone keeps up.

Each concern is its own part in :mod:`arcadeshell.flet.parts`:
:class:`~arcadeshell.flet.parts.clock.GameClock`,
:class:`~arcadeshell.flet.parts.records.GameRecords`,
:class:`~arcadeshell.flet.parts.pickers.GamePickers`,
:class:`~arcadeshell.flet.parts.touches.PlayAreaTouches` and
:class:`~arcadeshell.flet.parts.controls.GameControls`, on what
:class:`~arcadeshell.flet.parts.state.GameState` declares. This class builds
the screen, and has Pause and New game.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from arcadekit.core import Control
from arcadeshell.flet.board import Board
from arcadeshell.flet.help import help_button
from arcadeshell.flet.host import FletHost
from arcadeshell.flet.offer_panel import OfferPanel
from arcadeshell.flet.parts.clock import GameClock
from arcadeshell.flet.parts.controls import GameControls
from arcadeshell.flet.parts.pickers import GamePickers
from arcadeshell.flet.parts.records import GameRecords
from arcadeshell.flet.parts.touches import PlayAreaTouches
from arcadeshell.flet.tool_row import ToolRow
from arcadeshell.play import Play
from arcadeshell.spec import GameSpec
from recordkit.board import Board as Records

MARGIN = 8.0  # pixels round an unzoomed game


class GameScreen(GameClock, GameRecords, GamePickers, PlayAreaTouches, GameControls):
    """One game, full screen; :meth:`start` sets its clock going, :meth:`stop` stops it."""

    def __init__(self, host: FletHost, spec: GameSpec[Any], seed: int | None = None) -> None:
        """Build the screen with a new game of ``spec``."""
        self.host = host
        self.spec = spec
        variant = spec.variant_or_first(host.variant(spec))
        self.play = Play(spec, seed, variant, host.player(spec), touch=True, margin=MARGIN)
        self.records = Records(spec.ranking)
        self.standings = None
        self._running = False
        self._prizes = 0
        colours = host.colours
        self.score = ft.Text("0", size=22, weight=ft.FontWeight.W_700)
        self.record = ft.Text("0", size=22, weight=ft.FontWeight.W_700)
        self.time = ft.Text("0:00", size=22, weight=ft.FontWeight.W_700)
        self.fps = ft.Text("", size=10, color=colours.faint)
        status = spec.status(self.play.game) if spec.status is not None else ""
        self.status = ft.Text(status, size=22, weight=ft.FontWeight.W_700)
        self.pause_button = ft.OutlinedButton("Pause", on_click=lambda _e: self.toggle_pause())
        self.map_button: ft.OutlinedButton | None = None
        if self.play.has_map:
            self.map_button = ft.OutlinedButton("Map", on_click=lambda _e: self.toggle_map())
        shown = [
            _figure(spec.counter, self.score, colours.muted),
            _figure("BEST", self.record, colours.muted),
            _figure("TIME", self.time, colours.muted),
        ]
        if spec.status is not None:
            shown.append(_figure(spec.status_caption, self.status, colours.muted))
        figures = ft.Row(shown, spacing=24)
        self.board = Board(spec, host.colours, self._resized)
        board = self.board.control
        self.halves: list[ft.GestureDetector] = []
        self.touch: ft.LayoutControl
        if spec.halves:
            # Each half is its own detector, so two fingers can hold both flippers at once.
            self.halves = [self._holder(ft.Container(), Control.LEFT, expand=True),
                           self._holder(ft.Container(), Control.RIGHT, expand=True)]  # fmt: skip
            row = ft.Row(
                list[ft.Control](self.halves), spacing=0, left=0, top=0, right=0, bottom=0
            )
            self.touch = ft.Stack([board, row], expand=True)
        elif spec.zooms:
            self._pinch = 1.0  # the pinch's scale so far
            self.touch = ft.GestureDetector(
                content=board,
                expand=True,
                on_tap_up=self._tapped,  # (a tap, not the start of a press and hold)
                on_long_press_start=self._held,
                on_scale_start=self._pinched,  # (a scale gesture is a drag, too)
                on_scale_update=self._pinching,
            )
        elif spec.drags:  # (no long press: a finger that rests, then moves, is a drag too)
            self._touched_at = None
            self.touch = ft.GestureDetector(
                content=board,
                expand=True,
                on_tap_up=self._tapped,
                on_pan_down=self._touched,
                on_pan_start=self._grabbed,
                on_pan_update=self._carried,
                on_pan_end=self._dropped,
                on_pan_cancel=self._let_fall,
            )
        else:
            self.touch = ft.GestureDetector(
                content=board,
                expand=True,
                on_tap_up=self._tapped,
                on_long_press_start=self._held,
            )
        self.game_buttons = ft.Row(
            [self._button(button) for button in spec.buttons],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=16,
        )
        name = f"{spec.icon} {spec.name}".strip()
        title = ft.Row(
            [ft.Text(name, size=20, weight=ft.FontWeight.W_700), *host.extras(spec)],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,  # (a narrow phone keeps every button in reach)
            run_spacing=0,
        )
        mapping = [self.map_button] if self.map_button is not None else []
        buttons = ft.Row(
            [
                self.pause_button,
                ft.FilledButton(spec.new_label, on_click=lambda _e: self.new_game()),
                *mapping,
                help_button(host.page, f"How to play {spec.name}", spec.touch_help),
                self.fps,
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        )
        self.picking = self.make_pickers()
        top: list[ft.Control] = [title] if self.picking is None else [title, self.picking]
        self.tools = ToolRow(self.use_tool, lambda: self.host.colours)
        self.offer = OfferPanel(self.choose, lambda: self.host.colours)
        self.strip_width = 0.0
        self.strip: ft.GestureDetector | None = self._strip() if spec.slides else None
        self.pad: ft.Column | None = self._pad() if spec.pad else None
        self.thumb_sticks = []
        self.sticks: ft.Row | None = self._sticks() if spec.sticks else None
        parts = (self.strip, self.pad, self.sticks)
        under: list[ft.Control] = [self.tools.control, *(p for p in parts if p is not None)]
        if spec.buttons:
            under.append(self.game_buttons)
        under.append(buttons)
        self.area: ft.LayoutControl = self.touch
        if spec.offer is not None:  # (over the play, filling it as the play does)
            under_offer = ft.Container(self.touch, left=0, top=0, right=0, bottom=0)
            self.area = ft.Stack([under_offer, self.offer.control], expand=True)
        self.control = ft.Column(
            [*top, figures, self.area, *under],
            expand=True,
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._read_records()

    # ----- Pause, New game and the map -----

    def toggle_pause(self) -> None:
        """Pause, or carry on."""
        self.play.set_paused(not self.play.paused)
        self.redraw()

    def use_tool(self, key: str) -> None:
        """Use what the player carries by its ``key`` (its button, tapped)."""
        said = self.play.use_tool(key)
        if said:
            self.host.say(said)
        self.redraw()

    def choose(self, key: str) -> None:
        """Pick ``key`` from what the game offers (its button, tapped)."""
        if self.play.choose(key):
            self.redraw()

    def toggle_map(self) -> None:
        """Show the map in place of the game, or the game again."""
        self.play.show_map(not self.play.mapping)
        self.redraw()

    def show_sample(self, variant: str, player: Any, ready: Callable[[Any], None]) -> None:
        """Show a game at ``variant`` for ``player``, made ``ready`` to look at, standing still.

        A tour's (:mod:`arcadeshell.flet.tour`): it isn't remembered as picked, and
        :meth:`show_real` puts a real game back.
        """
        self.show_picked(variant)
        self._put(variant, player)
        self.play.still = True
        ready(self.play.game)
        self.redraw()

    def show_real(self) -> None:
        """Put a new game at the variant the app says in place of a sample."""
        variant = self.spec.variant_or_first(self.host.variant(self.spec))
        self.show_picked(variant)
        self.new_game(variant)

    def _put(self, variant: str, player: Any) -> None:
        """Put a new game at ``variant`` for ``player`` on the same play area."""
        old = self.play
        self.play = Play(self.spec, variant=variant, player=player, touch=True, margin=MARGIN)
        self.play.width, self.play.height = old.width, old.height
        self._read_records()

    def new_game(self, variant: str | None = None) -> None:
        """Start again on the same play area (at ``variant``, or the same one)."""
        self._put(self.play.variant if variant is None else variant, self.host.player(self.spec))
        self.show_shut()
        self.redraw()


def _figure(caption: str, value: ft.Text, colour: str) -> ft.Control:
    return ft.Column([ft.Text(caption, size=10, color=colour), value], spacing=0)
