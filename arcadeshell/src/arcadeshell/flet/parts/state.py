"""What a phone game screen holds: its game, play area, figures and buttons.

:class:`GameState` declares the screen's parts for the others to build on;
:class:`~arcadeshell.flet.screen.GameScreen` makes them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import flet as ft

    from arcadeshell.flet.board import Board
    from arcadeshell.flet.host import FletHost
    from arcadeshell.flet.parts.stick import ThumbStick
    from arcadeshell.flet.standings import StandingsPopup
    from arcadeshell.play import Play
    from arcadeshell.spec import GameSpec
    from recordkit.board import Board as Records


class GameState:
    """A game screen's parts: what its other parts build on."""

    host: FletHost
    spec: GameSpec[Any]
    play: Play
    board: Board
    records: Records  # the game's top 10 at the variant played
    standings: StandingsPopup | None  # the records popped up after the last game
    score: ft.Text
    record: ft.Text
    time: ft.Text
    fps: ft.Text
    status: ft.Text  # the game's own figure (shown only if its spec has one)
    pause_button: ft.OutlinedButton
    map_button: ft.OutlinedButton | None  # only a game with a map has it
    variants: ft.SegmentedButton | ft.Dropdown | None  # only a game with variants has them
    modes: ft.SegmentedButton | None  # only a game with modes has them
    strip_width: float
    thumb_sticks: list[ThumbStick]  # only a game with sticks has them
    _pinch: float  # the pinch's scale so far
    _running: bool
    _prizes: int  # the prizes the game has earned and were kept
