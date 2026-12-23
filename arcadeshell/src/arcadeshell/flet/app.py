"""A game as an app of its own on the phone: its screen, host and ``main`` (Flet).

:class:`PhoneHost` is the screen's :class:`~arcadeshell.flet.host.FletHost`: the
game's own host on the page, with beside the title the player's level and the
records button. The theme follows the phone's light or dark mode, and the game
pauses while the app is in the background. An app with a title menu opens on it
(menukit's :class:`~menukit.flet.view.FlowView`); Play puts a new game on the
screen, and the Menu button beside the title goes back. Flet's entry point is
:func:`entry`.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import flet as ft

from arcadeshell.app import PLAY, App, AppHost, Frame
from arcadeshell.flet.help import show_help
from arcadeshell.flet.screen import GameScreen
from arcadeshell.flet.title_button import title_button
from arcadeshell.flet.tour import PhoneTour

if TYPE_CHECKING:
    from arcadekit.core import ArcadeGame
    from arcadeshell.spec import GameSpec
    from recordkit.board import Board
    from sketchkit.palette import Palette


class PhoneHost:
    """``app``'s host on a phone's page: everything the screen asks goes to the game's host."""

    def __init__(self, page: ft.Page, app: App[Any], path: Path) -> None:
        """Keep the save at ``path`` for the screen on ``page``, in the phone's light or dark."""
        self.page = page
        self.app = app
        self.level = ft.Text("", size=12)
        self.to_title: Callable[[], None] | None = None  # (an app with a title menu)
        self.screen: GameScreen | None = None  # the game screen, while one's up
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

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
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
        """Return the player's level, the game's own, and the records, for beside the title."""
        del spec
        self.show_level()
        records = title_button(self.app.records_label, self.show_records)
        own = self.app.phone_extras
        shown = [self.level, *(own(self.host, self) if own is not None else ()), records]
        if self.to_title is None:
            return shown
        to_title = self.to_title
        return [*shown, title_button("Menu", to_title)]

    def show_level(self) -> None:
        """Show the player's level and experience."""
        self.level.value = self.app.level_text(self.host)
        with contextlib.suppress(RuntimeError):  # not on the page yet
            self.level.update()

    def show_records(self) -> ft.AlertDialog:
        """Pop up the records; return the pop-up."""
        lines = tuple(self.app.record_lines(self.host))
        return show_help(self.page, self.app.records_label, lines)


class Phone:
    """``app`` on ``page``: its title menu (if it has one) and its game, one at a time."""

    def __init__(
        self, page: ft.Page, app: App[Any], path: Path | None = None, seed: int | None = None
    ) -> None:
        """Make the host over the save at ``path`` (or the phone's); nothing's shown yet."""
        page.title = app.title
        self.page = page
        self.app = app
        self.seed = seed
        self.host = PhoneHost(page, app, path or app.save_path())
        page.bgcolor = self.host.colours.bg
        self.screen: GameScreen | None = None
        self.tour: PhoneTour | None = None  # the last tour taken of the game
        self.menu: Any = None  # the title menu's view, while it's shown
        self.holder = ft.Container(padding=12, expand=True)
        page.add(ft.SafeArea(self.holder, expand=True))
        page.on_app_lifecycle_state_change = self._lifecycle
        page.on_keyboard_event = self._key
        if app.menu is not None:
            self.host.to_title = self.show_title

    def open(self) -> None:
        """Show the title menu, or (with none) start the game."""
        if self.app.menu is None:
            self.play()
        else:
            self.show_title()

    def play(self) -> GameScreen:
        """Put a new game on the screen and start it."""
        self._stop()
        self.menu = None
        self.screen = GameScreen(self.host, self.app.played(self.host.host), self.seed)
        self.host.screen = self.screen
        self.seed = None  # (the seed is the first game's)
        self._show(self.screen.control)
        self.screen.start()
        tour = self.app.tour(self.host.host) if self.app.tour is not None else None
        if tour is not None:
            self.tour = PhoneTour(self.screen, tour)
            self.tour.start()
        return self.screen

    def show_title(self) -> None:
        """Show the title menu, made afresh (its view is menukit's)."""
        from menukit.flet.view import FlowView  # noqa: PLC0415 - only an app with a title needs it

        make = self.app.menu
        if make is None:
            return
        self._stop()
        self.screen = self.host.screen = None
        flow = make(self.host.host, Frame(touch=True))
        self.menu = FlowView(flow, self.host.colours, self._from_title)
        self._show(self.menu.control)
        self.menu.start(self.page)

    def _from_title(self, status: int) -> None:
        if status == PLAY:
            self.play()
        else:
            self.page.run_task(self.page.window.close)  # (a phone may not close it)

    def _show(self, control: ft.Control) -> None:
        self.holder.content = control
        with contextlib.suppress(RuntimeError):  # not on the page yet
            self.holder.update()

    def _stop(self) -> None:
        if self.screen is not None:
            self.screen.stop()
        if self.menu is not None:
            self.menu.stop()

    def _lifecycle(self, event: ft.AppLifecycleStateChangeEvent) -> None:
        if event.state == ft.AppLifecycleState.RESUME:
            if self.screen is not None:
                self.screen.start()
            elif self.menu is not None:
                self.menu.start(self.page)
        elif event.state in (ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.HIDE):
            self._stop()

    def _key(self, event: ft.KeyboardEvent) -> None:
        if self.menu is not None and self.screen is None:
            self.menu.key(event.key)


def build(
    page: ft.Page, app: App[Any], path: Path | None = None, seed: int | None = None
) -> Phone:
    """Put ``app`` on ``page`` (the save at ``path``, or the phone's): its title, or its game."""
    phone = Phone(page, app, path, seed)
    phone.open()
    return phone


def entry(app: App[Any]) -> Callable[[ft.Page], None]:
    """Return Flet's entry point for ``app``: its game, full screen."""

    def main(page: ft.Page) -> None:
        build(page, app)

    return main
