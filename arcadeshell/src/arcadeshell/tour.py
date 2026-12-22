"""A spotlight tour's stops, and a tour of a game's own modes (no toolkit).

A tour dims the screen but for one part of it at a time, with a card saying what that
part is for: a :class:`Stop`. Any window can be toured on the desktop
(:class:`arcadeshell.qt.tour.tour.SpotlightTour`).

A game can show what there is to play in it with a :class:`GameTour`: each
:class:`GameStop` puts a *sample* on the screen (a new game at the stop's ``variant``, made
``ready`` to look at: some of it played, say) and lights a :class:`Part` of the screen. A
sample stands still, takes no touches and is noted nowhere
(:attr:`~arcadeshell.play.Play.still`). The desktop's is
:func:`arcadeshell.qt.tour.game.tour_page`,
the phone's :class:`arcadeshell.flet.tour.PhoneTour`; both put a new game back at the end.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any

GLIDE_MS = 300
"""How long the light takes to move from one stop to the next, unless an app says."""


@dataclass(frozen=True)
class Stop:
    """One stop: its key (what it lights, to whoever runs the tour), its title and words."""

    key: str
    title: str
    text: str


def step_text(index: int, count: int) -> str:
    """Return where a tour is: "3 of 13" for the stop at ``index`` (from 0) of ``count``."""
    return f"{index + 1} of {count}"


class Part(Enum):
    """A part of a game's screen to light."""

    PLAY = auto()
    """The game itself."""
    GROUPS = auto()
    """The list of what to play (every picker, if the variants aren't in groups)."""
    MODES = auto()
    """The list (or buttons) of modes."""


def as_made(_game: Any) -> None:
    """Leave a sample as it was made."""


@dataclass(frozen=True)
class GameStop:
    """A stop of a game's tour: what it says, the part it lights, and the sample shown."""

    stop: Stop
    part: Part
    variant: str
    ready: Callable[[Any], None] = as_made
    """Makes the new game at ``variant`` worth looking at (it's given the game)."""

    def same_sample(self, other: GameStop | None) -> bool:
        """Return whether ``other`` shows the same sample (so it stays on the screen)."""
        return other is not None and (self.variant, self.ready) == (other.variant, other.ready)


@dataclass(frozen=True)
class GameTour:
    """A game's tour: its stops, and who its samples are made for.

    ``player`` is nobody in particular: with nothing of their own kept, a sample can't
    change what the real player has.
    """

    stops: tuple[GameStop, ...]
    player: Any = None

    def __post_init__(self) -> None:
        """Refuse a tour with nowhere to stop."""
        if not self.stops:
            raise ValueError("a tour needs a stop")
