"""One game as any screen shows it: a :class:`GameSpec` (no toolkit).

A spec says how to make a game (from a seed, a variant such as a difficulty, and
the player an app brings), how to draw it with a ``sketchkit`` sketch, how keys
and touches play it, what to tell the player, and what its score bar shows. The
desktop and the phone read the same spec; each uses the parts for its screen.

Keys are named as the keyboard labels them (``"Left"``, ``"A"``, ``"Return"``,
``"Slash"``), so a spec needs no toolkit: a back end looks each name up.

A game may have variants (such as sizes) and modes (such as how many lives) as
well, each picked on its own. The variant the screens pass on is the two joined
(:func:`join_variant`): ``"vault.zen"``, or the variant alone for a mode keyed
``""``, so a game that gains modes keeps its records under its old keys.
Variants of different kinds go in groups (:mod:`arcadeshell.groups`), picked first.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from arcadekit.core import ArcadeGame, Control, Phase
from arcadeshell.groups import VariantGroup
from arcadeshell.offer import Offer
from arcadeshell.tools import Tool
from recordkit.ranking import Ranking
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
"""The key that pauses a game on the desktop, unless its spec names another."""
LABELS = {"Escape": "Esc", "Return": "Enter"}
"""How a key is written for the player, where its name isn't its label."""
AGAIN_KEYS = ("Return", "Enter")
MAP_KEY = "M"  # opens and closes the map of a game that has one
MODE_MARK = "."  # between a variant and its mode, as the screens pass them on


def key_label(name: str) -> str:
    """Return the key ``name`` as the player reads it (``"Escape"``: ``"Esc"``)."""
    return LABELS.get(name, name)


def join_variant(variant: str, mode: str) -> str:
    """Return ``variant`` in ``mode``, as the screens pass it on (the mode ``""``: as it is)."""
    return f"{variant}{MODE_MARK}{mode}" if mode else variant


def shut_variants(spec: GameSpec[Any], player: Any, variant: str) -> frozenset[str]:
    """Return the variants whose games won't open for ``player`` (the spec's ``shut``).

    Each is asked of a game made at it, in the mode of ``variant`` (the one being
    played), so the lists can put a lock by its name. None, if the spec can't say.
    """
    if spec.shut is None:
        return frozenset()
    mode = split_variant(variant)[1] if spec.modes else ""
    return frozenset(
        key for key, _name in spec.variants
        if spec.shut(spec.make(0, join_variant(key, mode), player))
    )  # fmt: skip


def split_variant(joined: str) -> tuple[str, str]:
    """Return the variant and the mode ``joined`` (from :func:`join_variant`) is made of."""
    variant, _mark, mode = joined.partition(MODE_MARK)
    return variant, mode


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
    modes: tuple[tuple[str, str], ...] = ()  # (key, name), the first the default (see above)
    groups: tuple[VariantGroup, ...] = ()  # the variants by kind, each kind picked first
    # Whether the groups have a list by the play (False: they're picked elsewhere, such as on a
    # title menu; only the variants in the group being played are listed).
    lists_groups: bool = True
    mode_label: str = ""  # what the modes' list is of, such as "Difficulty" ("": buttons)
    counter: str = "SCORE"  # the score bar's first figure
    shown: Callable[[G], int] = score_of  # what it shows
    status_caption: str = ""  # a figure of the game's own after the time, such as "LIVES"
    status: Callable[[G], str] | None = None  # what it shows (None: no such figure)
    # Once it's over, a press or Enter goes back (to the title menu, say), not on to another.
    goes_back: bool = False
    over_banner: bool = True  # say "Game over" over the play (False: leave the field in sight)
    # Open the records over a game that wins or places (False: it sums itself up as it ends;
    # they're kept all the same).
    pops_records: bool = True
    banner_at: float | None = None  # how far down the play its notes sit (None: near the top)
    # Its notes sit in the middle of the play area, zoomed or not (over ``banner_at``): for
    # news the player should see wherever they're looking, such as a big puzzle's.
    centred_notes: bool = False
    # The game's own words in the banner ("": none); once it's over too, without ``over_banner``.
    says: Callable[[G], str] | None = None
    shut: Callable[[G], bool] | None = None  # a game that won't open (a lock by its variant)
    prizes: Callable[[G], int] = no_prizes  # the prizes the game has earned so far
    # What the time figure shows, in seconds, such as the time left of a run against the
    # clock (None: how long it's been played).
    clock: Callable[[G], float] | None = None
    # What the player carries, a button each under the play (None, or none now: no row),
    # and using one by its key: it returns what to say ("": nothing).
    tools: Callable[[G], tuple[Tool, ...]] | None = None
    use_tool: Callable[[G, str], str] | None = None
    # What the game stops to let the player pick, such as an upgrade (None: nothing now), and
    # taking one by its key. The game stands still by its own rules while there's an offer.
    offer: Callable[[G], Offer | None] | None = None
    choose: Callable[[G, str], None] | None = None
    # Things in the play area are dragged (cards, say): a press that moves grabs what's under
    # it, aims as it goes and drops it, on both screens; one that doesn't is still a click
    # or a tap. Not for a game that zooms, where a drag moves the view.
    drags: bool = False
    # ----- the desktop -----
    controls: str = ""  # how to play, such as "Arrow keys steer"
    # Keys by name; "Right click" and "Middle click" are the mouse's, held as a key is.
    keys: Mapping[str, Control] = field(default_factory=lambda: DEFAULT_KEYS)
    # The keys as they are now, asked at each key (the player's bindings); None: ``keys``.
    live_keys: Callable[[], Mapping[str, Control]] | None = None
    hides_cursor: bool = False  # no pointer over the play (the game draws its own)
    follows_mouse: bool = False  # pass the mouse's moves to the game (to steer by)
    mouse_button: Control | None = None  # the main mouse button holds this (fire, when aiming)
    pause_key: str = PAUSE_KEY  # pauses and carries on ("Escape": Esc pauses, not goes back)
    # A timed game's pause hides the play, so a pause is no free thinking time; False
    # leaves it in sight.
    pause_hides: bool = True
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
    hold_flags: bool = False  # a press and hold is the second button; a tap stays the first
    # Bigger than the screen: drag to move round it, pinch (or the mouse's wheel) to zoom.
    zooms: bool = False
    # How far a zooming game draws past its edge all round (a rim), in its units: kept on
    # screen when the whole game fits.
    edge: float = 0.0
    # A map of the whole, the part in view outlined: shown in place of the game (the Map
    # button), where a touch moves the view there. Drawn only while it's open.
    overview: Callable[[Sketch, G, tuple[float, float, float, float]], None] | None = None
    # How a zooming game is drawn while it's zoomed out too far to touch (None: as ``draw``):
    # plainer, say, without the numbers and details a player can't yet point at.
    distant: Callable[[Sketch, G], None] | None = None
    # What the drawing shows: the screens redraw only when this changes (None: every frame).
    # Worth it for a game that is still between moves, such as a puzzle.
    look: Callable[[G], Hashable] | None = None

    @property
    def pause_label(self) -> str:
        """Return the pause key as the player reads it, such as ``Space`` or ``Esc``."""
        return key_label(self.pause_key)

    @property
    def ranking(self) -> Ranking:
        """Return how the game's records rank: by the fastest win if it's timed, else by score."""
        return Ranking.FASTEST if self.timed else Ranking.HIGHEST

    def time_of(self, game: G) -> float:
        """Return the seconds the time figure shows: the game's own clock, or its time played."""
        return game.seconds if self.clock is None else self.clock(game)

    def drawing(self, *, too_far: bool = False) -> Callable[[Sketch, G], None]:
        """Return how the game is drawn: its ``distant`` way if ``too_far`` out to touch."""
        return self.distant if too_far and self.distant is not None else self.draw

    def first_variant(self) -> str:
        """Return the variant a game starts at before one is picked (``""`` if none).

        With modes, it's the first variant in the first mode.
        """
        variant = self.variants[0][0] if self.variants else ""
        return join_variant(variant, self.modes[0][0]) if self.modes else variant

    def variant_or_first(self, variant: str | None) -> str:
        """Return ``variant`` (joined with its mode) if it's one of the game's, else its first."""
        if variant is None:
            return self.first_variant()
        plain, mode = split_variant(variant) if self.modes else (variant, "")
        known = plain in _keys(self.variants) if self.variants else not plain
        if self.modes and mode not in _keys(self.modes):
            known = False
        return join_variant(plain, mode) if known else self.first_variant()


def _keys(choices: tuple[tuple[str, str], ...]) -> tuple[str, ...]:
    return tuple(key for key, _name in choices)
