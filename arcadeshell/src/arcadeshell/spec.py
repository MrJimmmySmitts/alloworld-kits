"""One game as any screen shows it: a :class:`GameSpec` (no toolkit).

A spec says how to make a game (from a seed, a variant such as a difficulty, and
the player an app brings), how to draw it with a ``sketchkit`` sketch, how keys
and touches play it, what to tell the player, and what its score bar shows. The
desktop and the phone read the same spec; each uses the parts for its screen.

Keys are named as the keyboard labels them (``"Left"``, ``"A"``, ``"Return"``,
``"Slash"``), so a spec needs no toolkit: a back end looks each name up.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from arcadekit.core import ArcadeGame, Control, Phase
from sketchkit.sketch import Sketch

G = TypeVar("G", bound=ArcadeGame)

DEFAULT_KEYS: Mapping[str, Control] = {
    "Left": Control.LEFT,
    "A": Control.LEFT,
    "Right": Control.RIGHT,
    "D": Control.RIGHT,
    "Up": Control.UP,
    "W": Control.UP,
    "Down": Control.DOWN,
    "S": Control.DOWN,
    "Return": Control.ACTION,  # once a game is over, Enter starts a new one
    "Enter": Control.ACTION,
    "X": Control.ALT,
}
"""The arrows and WASD steer, Enter is the main button and X the second."""
PAUSE_KEY = "Space"
AGAIN_KEYS = ("Return", "Enter")


def score_of(game: ArcadeGame) -> int:
    """Return a game's score (what the counter shows, for most games)."""
    return game.score


def no_prizes(game: ArcadeGame) -> int:
    """Return the prizes a game has earned: none, for a game without them."""
    del game
    return 0


def not_started(game: ArcadeGame) -> bool:
    """Return whether a game waits for its first move (when most games say how to start)."""
    return game.phase is Phase.READY


@dataclass(frozen=True)
class TouchButton:
    """A button under the phone's play area that works a control: tapped, or held (``hold``)."""

    label: str
    control: Control
    hold: bool = False  # pressed while a finger is on it, let go when it lifts


@dataclass(frozen=True)
class GameSpec(Generic[G]):
    """One game, as the screens show it.

    ``make`` is given a seed, a variant (``""`` if the game has none) and the
    player, which is whatever the app brings (a level, what's worn); the shell
    only passes it on.
    """

    key: str  # what the app knows the game by
    name: str
    make: Callable[[int, str, Any], G]
    draw: Callable[[Sketch, G], None]
    icon: str = ""  # shown before the name
    timed: bool = False  # played against the clock: its record is the fastest win
    # ----- what both screens use -----
    ready: str = "Press an arrow key to start"  # over the game while it waits ("": nothing)
    waiting: Callable[[G], bool] = not_started  # when it shows
    variants: tuple[tuple[str, str], ...] = ()  # (key, name), such as difficulties
    counter: str = "SCORE"  # the score bar's first figure
    shown: Callable[[G], int] = score_of  # what it shows
    over_banner: bool = True  # say "Game over" over the play (False: leave the field in sight)
    banner_at: float | None = None  # how far down the play its notes sit (None: near the top)
    prizes: Callable[[G], int] = no_prizes  # the prizes the game has earned so far
    # ----- the desktop -----
    controls: str = ""  # how to play, such as "Arrow keys steer"
    keys: Mapping[str, Control] = field(default_factory=lambda: DEFAULT_KEYS)
    follows_mouse: bool = False  # pass the mouse's moves to the game (to steer by)
    mouse_button: Control | None = None  # the main mouse button holds this (fire, when aiming)
    # ----- the phone -----
    touch_help: tuple[str, ...] = ()  # how to play, a line each (behind the help button)
    touch_ready: str | None = None  # over the game while it waits (None: as ``ready``)
    taps: bool = False  # a tap is a click, in the game's units
    slides: bool = False  # a strip under the play area: a finger along it steers (the paddle)
    pad: bool = False  # four arrow buttons under the play area, pressed while touched
    sticks: bool = False  # two thumb sticks under the play area: the left moves, the right aims
    restarts: bool = False  # a tap on the play area once it's over starts a new game
    new_label: str = "New game"  # the button that starts again
    halves: bool = False  # a finger on the play area's left or right half holds left or right
    buttons: tuple[TouchButton, ...] = ()  # under the play area
    tap_flags: bool = False  # a tap is the second button (a flag); a press and hold, the first
    zooms: bool = False  # drag to move round it, pinch to zoom; a map shows the whole
    overview: Callable[[Sketch, G, tuple[float, float, float, float]], None] | None = None
    # What the drawing shows: the phone redraws only when this changes (None: every frame).
    # Worth it for a game that is still between moves, such as a puzzle.
    look: Callable[[G], Hashable] | None = None

    def first_variant(self) -> str:
        """Return the variant a game starts at before one is picked (``""`` if none)."""
        return self.variants[0][0] if self.variants else ""

    def variant_or_first(self, variant: str | None) -> str:
        """Return ``variant`` if it's one of the game's, else its first."""
        keys = [key for key, _name in self.variants]
        return variant if variant in keys else self.first_variant()
