"""A game's own tour on its desktop page: a sample of each way to play, lit in turn (Qt).

:func:`tour_page` tours a :class:`~arcadeshell.qt.page.GamePage` with a game on it: each stop
of the :class:`~arcadeshell.tour.GameTour` puts its sample on the page and lights the game,
the list of what to play or the modes. When the tour ends (seen or skipped), a new game is
put on the page, as if the tour had never been.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect, QSize
from PySide6.QtWidgets import QWidget

from arcadeshell.qt.page import GamePage
from arcadeshell.qt.tour.tour import SpotlightTour, shown_part
from arcadeshell.tour import GLIDE_MS, GameStop, GameTour, Part, Stop

SETTLES = 3  # rounds of laying out until a page with new pickers is still: bar, page, window


def tour_page(
    page: GamePage,
    tour: GameTour,
    *,
    style: str = "",
    ended: Callable[[bool], None] = lambda _seen: None,
    glide_ms: Callable[[], int] = lambda: GLIDE_MS,
) -> SpotlightTour | None:
    """Take ``tour`` of the game on ``page``; return it (``None``: there's no game showing).

    ``style`` and ``glide_ms`` are the :class:`~arcadeshell.qt.tour.tour.SpotlightTour`'s;
    ``ended`` hears whether it was seen to the end, once a new game is on the page.
    """
    spec = page.view.spec
    if spec is None or not page.isVisible():
        return None

    def done(seen: bool) -> None:
        if page.isVisible():  # (not if it's been left)
            page.play(spec)
            page.opened()
        ended(seen)

    made = SpotlightTour(
        page.window(), page.host.colours, [each.stop for each in tour.stops],
        part=_Samples(page, tour).part, ended=done, style=style, glide_ms=glide_ms,
    )  # fmt: skip
    made.start()
    return made


class _Samples:
    """The samples of ``tour`` on ``page``, each put there as its stop is reached."""

    def __init__(self, page: GamePage, tour: GameTour) -> None:
        self.page = page
        self.tour = tour
        self.stops = {each.stop: each for each in tour.stops}
        self.shown: GameStop | None = None

    def part(self, stop: Stop) -> QRect | None:
        """Show ``stop``'s sample, if it isn't there yet; return where its part is."""
        if not self.page.isVisible():
            return None
        at = self.stops[stop]
        if not at.same_sample(self.shown):
            self.page.show_sample(at.variant, self.tour.player, at.ready)
            for _ in range(SETTLES):  # (the pickers may be other lists now)
                QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        self.shown = at
        if at.part is Part.PLAY:
            return self._play()
        return shown_part(self._picker(at.part), self.page.window())

    def _picker(self, part: Part) -> QWidget:
        """Return the list ``part`` is, or all the pickers if it hasn't one of its own."""
        pickers = self.page.bar.pickers
        listed = pickers.group_list if part is Part.GROUPS else pickers.mode_list
        return listed if listed is not None else pickers

    def _play(self) -> QRect | None:
        """Return where the game itself is, its rim too: as much of it as is in the view."""
        view, window = self.page.view, self.page.window()
        area = shown_part(view, window)
        if area is None or view.game is None or view.spec is None:
            return area
        fit = view.fit()
        size = QSize(round(view.game.width * fit.scale), round(view.game.height * fit.scale))
        corner = view.mapTo(window, QPoint(round(fit.left), round(fit.top)))
        rim = round(view.spec.edge * fit.scale)
        return area.intersected(QRect(corner, size).adjusted(-rim, -rim, rim, rim))
