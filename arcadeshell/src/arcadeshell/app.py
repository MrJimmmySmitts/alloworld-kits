"""A game as an app of its own, on the desktop and the phone: an :class:`App` (no toolkit).

Every AlloWorld game that stands alone has the same frame: a window (or a phone
screen) with the game's page, the player's level beside the title, a button
that shows the records, and on the desktop a light or dark theme. :class:`App`
says what's particular to one game; :mod:`arcadeshell.qt.app` and
:mod:`arcadeshell.flet.app` build the frame from it.

The game keeps its own save in an :class:`AppHost` (its ``Keeper``), made by
:attr:`App.make_host` from where the save is, the colours, ``tell`` (what to do
with what the host says) and ``changed`` (called when a game is noted, so the
level shown can change).

A game may open on a title menu of its own (:attr:`App.menu`): a menukit
:class:`~menukit.flow.Flow` the frame shows before the game, made afresh each
time from the host and the :class:`Frame` it's in. Quitting it with
:data:`PLAY` puts a new game on the page; quitting it with any other status
closes the app. From the game, the back button and Esc go back to the title.

A game may put buttons of its own beside the title, after the level
(:attr:`App.desktop_extras`, :attr:`App.phone_extras`): Magical Locks' Charms and
Abandon vault, say. They're toolkit-specific, so each is given the frame it's in.

A game with more than one way to play may show them, a spotlight on each, before the first
game (:attr:`App.tour`, a :class:`~arcadeshell.tour.GameTour`).

It came from the copies of this frame in Expeditions, Dungeon Delve, The Forge,
Magical Locks and Arcane Supplies (2026-12-09).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Generic, Protocol, TypeVar

from arcadeshell.host import GameHost

if TYPE_CHECKING:
    from arcadeshell.spec import GameSpec
    from arcadeshell.tour import GameTour
    from menukit.flow import Flow
    from sketchkit.palette import Palette


class AppHost(GameHost, Protocol):
    """A game's :class:`~arcadeshell.host.GameHost` that the frame can restyle."""

    colours: Palette  # type: ignore[misc]  # GameHost reads it; the frame also sets it


H = TypeVar("H", bound=AppHost)

Tell = Callable[[str], None]
"""Shows the player a message for a moment."""
Changed = Callable[[], None]
"""Says a game was noted, so the level shown may have changed."""

PLAY = 1
"""The status a title menu quits with to play (any other closes the app); a pause menu
with it, to start a new game."""
RESUME = 0
"""The status a pause menu quits with to carry on playing (as going back from it does)."""
TO_MENU = 2
"""The status a pause menu quits with to leave the game for the title menu."""


def _stay_as_is(full: bool) -> None:
    del full


@dataclass(frozen=True)
class Frame:
    """Where a title menu is shown: on a touch screen or not, and how to fill the screen."""

    touch: bool = False
    full_screen: Callable[[bool], None] = _stay_as_is
    """Fills the screen, or goes back to a window (on the phone, does nothing)."""
    light: Callable[[bool], None] = _stay_as_is
    """Uses the light theme, or the dark (on the phone, does nothing: it follows the phone)."""


@dataclass(frozen=True)
class App(Generic[H]):
    """What's particular to one game standing alone, for its frame to show."""

    title: str
    """Its name, as the window and the phone show it (``"The Forge"``)."""
    name: str
    """Its program's name, and the name of the window's background for the stylesheet."""
    spec: GameSpec[Any]
    light: Palette
    dark: Palette
    make_host: Callable[[Path, Palette, Tell, Changed], H]
    """Makes the game's host over the save at a path."""
    save_path: Callable[[], Path]
    """Returns where the save is kept on this device."""
    level_text: Callable[[H], str]
    """The player's level beside the title (``"Smith 3 · 4/30 XP"``)."""
    record_lines: Callable[[H], Sequence[str]]
    """The records, a line each, for the records button to show."""
    records_label: str = "Records"
    records_tip: str = "Your best scores"
    size: tuple[int, int] = (1000, 800)
    """The window's starting width and height."""
    back_tip: str = "Close the game (Esc)"
    full_window: bool = False
    """The game fills its window on the desktop: no title, score bar, help line, buttons or
    status bar round it, so its own HUD and menus say all they did. It needs a
    :attr:`menu` and a :attr:`pause_menu`: they're the only way out, and to the records,
    the theme (:attr:`Frame.light`) and a new game. What its host says shows over the foot
    of the window a while."""
    menu: Callable[[H, Frame], Flow] | None = None
    """Makes the title menu shown before the game (``None``: straight into the game)."""
    pause_menu: Callable[[H, Frame], Flow] | None = None
    """Makes the menu Esc opens over a game, paused, on the desktop (``None``: Esc goes
    back). It quits with :data:`RESUME`, :data:`PLAY` (a new game) or :data:`TO_MENU`."""
    tour: Callable[[H], GameTour | None] | None = None
    """Returns the game's spotlight tour if it's to be taken now (``None``: it isn't): asked
    each time play starts, so the host keeps whether it's been seen."""
    spec_for: Callable[[H], GameSpec[Any]] | None = None
    """Returns the game as the player's settings have it, such as its controls: asked each
    time play starts (``None``: it's always :attr:`spec`)."""
    desktop_extras: Callable[[H, Any], None] | None = None
    """Adds the game's own widgets beside the title, after the level: given its host and the
    Qt :class:`~arcadeshell.qt.app.GameWindow` (its ``page.extras``, ``say``), once."""
    phone_extras: Callable[[H, Any], Sequence[Any]] | None = None
    """Returns the game's own controls for beside the title, after the level: given its host
    and the phone's :class:`~arcadeshell.flet.app.PhoneHost` (its ``page``, ``say``, and
    ``screen``, the game screen while one's up), each time a game screen is made."""

    def __post_init__(self) -> None:
        """Refuse a full window with no menus: there'd be no way out of the game."""
        if self.full_window and (self.menu is None or self.pause_menu is None):
            raise ValueError(f"{self.title}: a full window needs a title and a pause menu")

    def played(self, host: H) -> GameSpec[Any]:
        """Return the game to put on the page for ``host`` now."""
        return self.spec if self.spec_for is None else self.spec_for(host)
