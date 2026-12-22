"""A game's own tour on the phone: a sample of each way to play, lit in turn (Flet).

:class:`PhoneTour` tours a :class:`~arcadeshell.flet.screen.GameScreen` that's up. Flet
doesn't say where a control is on the page, so there's no hole cut in a dimmed page as on the
desktop: every part of the screen but the one lit is faded instead, and the card about it
sits at the foot. A clear cover over the page takes every touch while the tour's on. When it
ends (seen or skipped), a new game is put on the screen, as if the tour had never been.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable

import flet as ft

from arcadeshell.flet.picklist import PickList
from arcadeshell.flet.screen import GameScreen
from arcadeshell.tour import GLIDE_MS, GameStop, GameTour, Part, step_text

DIMMED = 0.2
"""How much of a part out of the light still shows (0 to 1)."""


class PhoneTour:
    """``tour`` of the game on ``screen``; ``ended`` hears whether it was seen to the end.

    ``fade_ms`` is how long the light takes to move (0: it jumps).
    """

    def __init__(
        self,
        screen: GameScreen,
        tour: GameTour,
        ended: Callable[[bool], None] = lambda _seen: None,
        *,
        fade_ms: int = GLIDE_MS,
    ) -> None:
        """Make the card; :meth:`start` begins."""
        self.screen = screen
        self.tour = tour
        self._ended = ended
        self._fade = ft.Animation(fade_ms, ft.AnimationCurve.EASE_OUT) if fade_ms > 0 else None
        self.index = 0
        self.running = False
        self._shown: GameStop | None = None  # the stop whose sample is on the screen
        colours = screen.host.colours
        self.title = ft.Text(size=16, weight=ft.FontWeight.W_700, color=colours.text, expand=True)
        self.step = ft.Text(size=12, color=colours.muted)
        self.text = ft.Text(size=14, color=colours.text)
        self.skip_button = ft.OutlinedButton(
            "Skip tour", on_click=lambda _e: self.finish(seen=False)
        )
        self.back_button = ft.OutlinedButton("Back", on_click=lambda _e: self.back())
        self.next_button = ft.FilledButton("Next", on_click=lambda _e: self.next())
        self.card = ft.Container(
            ft.Column(
                [
                    ft.Row([self.title, self.step]),
                    self.text,
                    ft.Row([self.skip_button, ft.Container(expand=True), self.back_button,
                            self.next_button], spacing=8),
                ],
                spacing=8,
                tight=True,
            ),
            padding=16,
            bgcolor=colours.raised,
            border=ft.Border.all(1, colours.primary),
            border_radius=18,
        )  # fmt: skip
        self.cover = ft.Container(
            ft.SafeArea(ft.Column([self.card], alignment=ft.MainAxisAlignment.END)),
            left=0, top=0, right=0, bottom=0,
            padding=12,
            bgcolor=ft.Colors.TRANSPARENT,  # (a colour, if a clear one: without, touches pass)
            on_click=lambda _e: None,
        )  # fmt: skip

    @property
    def stop(self) -> GameStop:
        """Return the stop the tour is at."""
        return self.tour.stops[self.index]

    def start(self) -> None:
        """Cover the page and light the first stop."""
        if self.running:
            return
        self.running = True
        self._show()
        self.screen.host.page.overlay.append(self.cover)
        self.screen.host.page.update()

    def next(self) -> None:
        """Go on to the next stop (or end the tour, from the last)."""
        if self.index == len(self.tour.stops) - 1:
            self.finish(seen=True)
        elif self.running:
            self.index += 1
            self._show()
            self._update()

    def back(self) -> None:
        """Go back a stop (none before the first)."""
        if self.running and self.index:
            self.index -= 1
            self._show()
            self._update()

    def finish(self, *, seen: bool) -> None:
        """End the tour (``seen`` to the end, or left early): a new game, and no cover."""
        if not self.running:
            return
        self.close()
        self.screen.show_real()
        self._ended(seen)

    def close(self) -> None:
        """Take the cover off and light the whole screen, whatever's on it (it's being left)."""
        self.running = False
        for part in self._parts():
            part.opacity = 1.0
            part.animate_opacity = None
        page = self.screen.host.page
        if self.cover in page.overlay:
            page.overlay.remove(self.cover)
        page.update()

    def _show(self) -> None:
        """Show the stop's sample, light its part and fill in the card."""
        at, count = self.stop, len(self.tour.stops)
        if not at.same_sample(self._shown):
            self.screen.show_sample(at.variant, self.tour.player, at.ready)
        self._shown = at
        self.title.value = at.stop.title
        self.step.value = step_text(self.index, count)
        self.text.value = at.stop.text
        last = self.index == count - 1
        self.skip_button.visible = not last
        self.back_button.visible = self.index > 0
        self.next_button.content = "Done" if last else "Next"
        lit = self._lit(at.part)
        for part in self._parts():
            part.animate_opacity = self._fade
            part.opacity = 1.0 if part in lit else DIMMED

    def _lit(self, part: Part) -> list[ft.LayoutControl]:
        """Return the controls to light for ``part``: a list, and the row it's in."""
        screen = self.screen
        if part is Part.PLAY or screen.picking is None:
            return [screen.area]
        listed = screen.groups if part is Part.GROUPS else screen.modes
        if listed is None:
            return [screen.picking, *self._pickers()]
        return [screen.picking, listed.control if isinstance(listed, PickList) else listed]

    def _pickers(self) -> list[ft.LayoutControl]:
        """Return each list (or set of buttons) to pick from."""
        screen = self.screen
        made = (screen.groups, screen.variants, screen.modes)
        return [
            each.control if isinstance(each, PickList) else each
            for each in made if each is not None
        ]  # fmt: skip

    def _parts(self) -> list[ft.LayoutControl]:
        """Return every part of the screen the light may be on, or off."""
        rows = [row for row in self.screen.control.controls if isinstance(row, ft.LayoutControl)]
        return [*rows, *self._pickers()]

    def _update(self) -> None:
        for control in (self.screen.control, self.cover):
            with contextlib.suppress(RuntimeError):  # not on the page yet
                control.update()
