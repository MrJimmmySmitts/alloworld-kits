"""A game as an app of its own on the phone: its screen, host and ``main`` (Flet).

:class:`PhoneHost` is the screen's :class:`~arcadeshell.flet.host.FletHost`: the
game's own host on the page, with beside the title the player's level and the
records button. The theme follows the phone's light or dark mode, and the game
pauses while the app is in the background. Flet's entry point is :func:`entry`.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import flet as ft

from arcadeshell.app import App, AppHost
from arcadeshell.flet.help import show_help
from arcadeshell.flet.screen import GameScreen

if TYPE_CHECKING:
    from arcadekit.core import ArcadeGame
    from arcadeshell.records import Records
    from arcadeshell.spec import GameSpec
    from sketchkit.palette import Palette


class PhoneHost:
    """``app``'s host on a phone's page: everything the screen asks goes to the game's host."""

    def __init__(self, page: ft.Page, app: App[Any], path: Path) -> None:
        """Keep the save at ``path`` for the screen on ``page``, in the phone's light or dark."""
        self.page = page
        self.app = app
        self.level = ft.Text("", size=12)
        light = page.platform_brightness == ft.Brightness.LIGHT
        self.host: AppHost = app.make_host(
            path, app.light if light else app.dark, self.say, self.show_level
        )

    @property
    def colours(self) -> Palette:
        """Return the game host's colours."""
        return self.host.colours

    def player(self, spec: GameSpec[Any]) -> Any:
        """Return who's playing, as the game's host says."""
        return self.host.player(spec)

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked, as the game's host keeps it."""
        return self.host.variant(spec)

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Have the game's host remember ``variant``."""
        self.host.remember_variant(spec, variant)

    def records(self, spec: GameSpec[Any], variant: str) -> Records:
        """Return the records the game's host keeps."""
        return self.host.records(spec, variant)

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Have the game's host note a finished game; return what to say."""
        return self.host.finished(spec, game, variant)

    def prize_earned(self, spec: GameSpec[Any]) -> str | None:
        """Have the game's host keep a prize; return what to say."""
        return self.host.prize_earned(spec)

    def say(self, message: str) -> None:
        """Show ``message`` at the bottom of the screen."""
        self.page.show_dialog(ft.SnackBar(ft.Text(message)))

    def extras(self, spec: GameSpec[Any]) -> list[ft.Control]:
        """Return the player's level and the records button, for beside the title."""
        del spec
        self.show_level()
        records = ft.TextButton(self.app.records_label, on_click=lambda _e: self.show_records())
        return [self.level, records]

    def show_level(self) -> None:
        """Show the player's level and experience."""
        self.level.value = self.app.level_text(self.host)
        with contextlib.suppress(RuntimeError):  # not on the page yet
            self.level.update()

    def show_records(self) -> ft.AlertDialog:
        """Pop up the records; return the pop-up."""
        lines = tuple(self.app.record_lines(self.host))
        return show_help(self.page, self.app.records_label, lines)


def build(
    page: ft.Page, app: App[Any], path: Path | None = None, seed: int | None = None
) -> GameScreen:
    """Put ``app``'s game on ``page`` (the save at ``path``, or the phone's), and start it."""
    page.title = app.title
    host = PhoneHost(page, app, path or app.save_path())
    page.bgcolor = host.colours.bg
    screen = GameScreen(host, app.spec, seed)
    page.add(ft.SafeArea(ft.Container(screen.control, padding=12, expand=True), expand=True))

    def lifecycle(event: ft.AppLifecycleStateChangeEvent) -> None:
        if event.state == ft.AppLifecycleState.RESUME:
            screen.start()
        elif event.state in (ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.HIDE):
            screen.stop()

    page.on_app_lifecycle_state_change = lifecycle
    screen.start()
    return screen


def entry(app: App[Any]) -> Callable[[ft.Page], None]:
    """Return Flet's entry point for ``app``: its game, full screen."""

    def main(page: ft.Page) -> None:
        build(page, app)

    return main
