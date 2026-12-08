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
    from sketchkit.palette import Palette


class AppHost(GameHost, Protocol):
    """A game's :class:`~arcadeshell.host.GameHost` that the frame can restyle."""

    colours: Palette  # type: ignore[misc]  # GameHost reads it; the frame also sets it


H = TypeVar("H", bound=AppHost)

Tell = Callable[[str], None]
"""Shows the player a message for a moment."""
Changed = Callable[[], None]
"""Says a game was noted, so the level shown may have changed."""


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
