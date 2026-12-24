"""One game being played, with no toolkit: :class:`Play`.

A screen gives it the time between frames and what the player does (in
pixels), draws what it holds, and asks it what to write over the game. Its
clock is a :class:`~arcadekit.core.Stepper`, which turns real time into the
game's fixed steps; pausing lets every control go, so nothing stays held.
Keeping this free of a toolkit lets the same play run on the desktop and the
phone, and be tested without either.

A game that zooms has a :class:`~sketchkit.camera.Camera` on both: dragged and
pinched on the phone, dragged and scrolled with the mouse. One with an overview
has a map too, in place of the game while it's open (:attr:`Play.mapping`): a
touch or a click there moves the view to that place and closes it.
"""

from __future__ import annotations

import secrets
from collections.abc import Hashable
from dataclasses import dataclass, replace
from typing import Any

from arcadekit.core import ArcadeGame, Control, Phase, Stepper, Stick
from arcadekit.vector import Vec
from arcadeshell.offer import WAIT, Offer
from arcadeshell.spec import GameSpec
from arcadeshell.tools import Tool
from sketchkit.camera import CLICKABLE, TAPPABLE, Camera
from sketchkit.fit import Fit

EDGE = 0.06  # how much of each end of the slide strip holds the paddle against the wall
FPS_EVERY = 1.0  # seconds between frame-rate readings
DEAD_ZONE = 0.15  # how far a thumb stick leans before it counts (of its reach)
LEAN_STEP = 0.01  # a stick's lean is rounded to this, so a thumb's tremble isn't noted


@dataclass(frozen=True)
class Words:
    """What's written over a game: how to carry on when paused, and once it's over."""

    paused: str
    over: str
    over_tap: str  # over, on a game a tap starts again
    zoom_in: str = "Zoom in to play"  # a zoomed-out game too small to tap


DESKTOP = Words(
    paused="Paused · click to resume",
    over="Game over · Enter for a new game",
    over_tap="Game over · Enter for a new game",
    zoom_in="Scroll to zoom in and play",
)
PHONE = Words(
    paused="Paused · tap to resume",
    over="Game over · tap New game",
    over_tap="Game over · tap to play again",
)


def along(fraction: float) -> float:
    """Return how far across the play a finger ``fraction`` along the strip puts the paddle.

    The ends of the strip hold it against the walls, so they're easy to reach.
    """
    return min(max((fraction - EDGE) / (1 - 2 * EDGE), 0.0), 1.0)


def lean(dx: float, dy: float, reach: float) -> Vec:
    """Return how far a thumb ``dx``, ``dy`` pixels from a stick's middle leans it.

    ``reach`` is how far, in pixels, leans it all the way. Inside the dead zone it
    doesn't lean at all; past it the lean grows from nothing, so a stick moves smoothly
    from still.
    """
    offset = Vec(dx, dy) * (1 / reach) if reach > 0 else Vec()
    length = min(offset.length, 1.0)
    if length <= DEAD_ZONE:
        return Vec()
    way = offset.normalised() * ((length - DEAD_ZONE) / (1 - DEAD_ZONE))
    return Vec(round(way.x / LEAN_STEP) * LEAN_STEP, round(way.y / LEAN_STEP) * LEAN_STEP)


class Play:
    """One game of ``spec``, moved on by a screen's frames.

    ``touch`` is the phone's way of playing: its notes, and a finger's size of
    square before a game that zooms takes a tap (the mouse's is smaller).
    ``margin`` is the room, in pixels, round an unzoomed game (and the map).
    """

    def __init__(
        self,
        spec: GameSpec[Any],
        seed: int | None = None,
        variant: str = "",
        player: Any = None,
        *,
        touch: bool = False,
        margin: float = 12.0,
    ) -> None:
        """Start a game of ``spec`` at ``variant`` for ``player`` (from ``seed``, or random)."""
        self.spec = spec
        self.variant = variant
        self.player = player
        self.seed = secrets.randbelow(2**31) if seed is None else seed
        self.game: ArcadeGame = spec.make(self.seed, variant, player)
        self.touch = touch
        self.words = PHONE if touch else DESKTOP
        self.margin = margin
        self.paused = False
        self.reported = False
        self.still = False
        """It's only shown (a tour's sample): its clock stands, and nothing's written over it."""
        tap = TAPPABLE if touch else CLICKABLE
        game = self.game
        self.camera = Camera(game.width, game.height, tap, spec.edge) if spec.zooms else None
        self.mapping = False  # the map is shown in place of the game
        self.width = 0.0  # the play area's size, in pixels (the screen sets it)
        self.height = 0.0
        self.fps = 0.0  # frames drawn a second, lately
        self._stepper = Stepper()
        self._frames = 0
        self._counting = 0.0
        self._offered: Offer | None = None  # the offer last seen, and how long it's shown
        self._offered_for = 0.0

    # ----- the clock -----

    def tick(self, seconds: float) -> bool:
        """Move the game on by ``seconds``; return whether it moved."""
        self._count(seconds)
        if self.paused or self.still:
            return False
        offer = self.offer()
        self._offered_for = self._offered_for + seconds if offer == self._offered else 0.0
        self._offered = offer
        steps = self._stepper.advance(seconds)
        for _ in range(steps):
            self.game.step()
        return steps > 0

    def _count(self, seconds: float) -> None:
        self._frames += 1
        self._counting += seconds
        if self._counting >= FPS_EVERY:
            self.fps = self._frames / self._counting
            self._frames, self._counting = 0, 0.0

    @property
    def just_over(self) -> bool:
        """Return whether the game is over and not yet reported (then note it's reported)."""
        if self.game.over and not self.reported:
            self.reported = True
            return True
        return False

    def set_paused(self, on: bool) -> None:
        """Pause play (letting every control go), or carry on; a game not being played can't."""
        if on == self.paused or (on and (self.still or self.game.phase is not Phase.PLAYING)):
            return
        self.paused = on
        if on:
            self.game.let_go()
        self._stepper.reset()

    def resume(self) -> bool:
        """Carry on if it's paused (the play area pressed); return whether it was."""
        if not self.paused:
            return False
        self.set_paused(False)
        return True

    # ----- what the player carries -----

    def tools(self) -> tuple[Tool, ...]:
        """Return what the player carries now, none of it ready while it's paused or offering."""
        if self.spec.tools is None:
            return ()
        tools = self.spec.tools(self.game)
        return tuple(replace(tool, ready=False) for tool in tools) if self._waits else tools

    def use_tool(self, key: str) -> str:
        """Use the tool ``key``, if it's carried and ready; return what to say of it."""
        ready = any(tool.key == key and tool.ready for tool in self.tools())
        if not ready or self.spec.use_tool is None:
            return ""
        return self.spec.use_tool(self.game, key)

    @property
    def _waits(self) -> bool:
        """Return whether play waits for the player: paused, or something's on offer."""
        return self.paused or self.offer() is not None

    # ----- what the game offers -----

    def offer(self) -> Offer | None:
        """Return what there is to pick now (``None``: nothing, or it's paused or over)."""
        if self.spec.offer is None or self.paused or self.game.over:
            return None
        return self.spec.offer(self.game)

    @property
    def choosable(self) -> bool:
        """Return whether the offer has shown long enough to pick from (:data:`WAIT`)."""
        offer = self.offer()
        return offer is not None and offer == self._offered and self._offered_for >= WAIT

    def choose(self, key: str) -> bool:
        """Pick ``key`` from what's on offer; return whether it was (not in its first moment)."""
        offer = self.offer()
        if offer is None or self.spec.choose is None or not self.choosable:
            return False
        if all(choice.key != key for choice in offer.choices):
            return False
        self.spec.choose(self.game, key)
        return True

    @property
    def hidden(self) -> bool:
        """Return whether the play is hidden (paused against the clock: no free thinking time).

        Not if the spec leaves its pauses in sight (``pause_hides``).
        """
        return self.paused and self.spec.timed and self.spec.pause_hides

    @property
    def too_far(self) -> bool:
        """Return whether it's zoomed out too far to touch (drawn the spec's ``distant`` way)."""
        return self.camera is not None and not self.camera.tappable

    def look(self) -> Hashable | None:
        """Return all that decides what's drawn but its place, or None if the spec doesn't say.

        While it stays the same, nothing need be drawn again (a puzzle between moves).
        """
        if self.spec.look is None:
            return None
        game = self.spec.look(self.game)
        return id(self.game), game, self.hidden, self.note(), self.mapping, self.too_far

    def note(self) -> str:
        """Return what's written over the game: how to start, paused, over, or its own words."""
        if self.still:
            return ""
        if self.game.over:
            if not self.spec.over_banner:
                return "" if self.spec.says is None else self.spec.says(self.game)
            return self.words.over_tap if self.touch and self.spec.restarts else self.words.over
        if self.paused:
            return self.words.paused
        if self.mapping or self.offer() is not None:
            return ""
        if self.spec.says is not None and (words := self.spec.says(self.game)):
            return words  # (a lock that won't open, say: on screen, whatever the zoom)
        if self.too_far:
            return self.words.zoom_in
        if self.spec.waiting(self.game):
            ready = self.spec.touch_ready if self.touch else None
            return self.spec.ready if ready is None else ready
        return ""

    # ----- where the game is -----

    def fit(self) -> Fit:
        """Return how the game's units sit on the play area (zoomed and moved, if it zooms).

        The camera opens in the middle of the first area it's told of, so it isn't told of
        one until the screen knows its size (a phone draws a frame before it does).
        """
        width, height = max(self.width, 1.0), max(self.height, 1.0)
        if self.camera is not None:
            if self.width <= 0 or self.height <= 0:
                return Fit(self.camera.scale, self.camera.left, self.camera.top)
            return self.camera.fit(width, height)
        return Fit.of(self.game.width, self.game.height, width, height, self.margin)

    # ----- the map -----

    @property
    def has_map(self) -> bool:
        """Return whether the game has a map (it zooms, and its spec draws one)."""
        return self.camera is not None and self.spec.overview is not None

    def show_map(self, on: bool) -> None:
        """Show the map in place of the game, or the game again (if it has one)."""
        self.mapping = on and self.has_map

    def map_fit(self) -> Fit:
        """Return how the whole game sits on the play area, as the map shows it."""
        width, height = max(self.width, 1.0), max(self.height, 1.0)
        return Fit.of(self.game.width, self.game.height, width, height, self.margin)

    def seen(self) -> tuple[float, float, float, float]:
        """Return the part of the game in view: left, top, width and height, in its units."""
        if self.camera is None:
            return 0.0, 0.0, self.game.width, self.game.height
        self.fit()  # (so the camera knows the play area)
        seen = self.camera.seen()
        return seen.left, seen.top, seen.width, seen.height

    def go_to(self, x: float, y: float) -> None:
        """Move the view to the map's pixel (``x``, ``y``) and close the map."""
        if self.camera is None or not self.mapping:
            return
        at = self.map_fit().to_game(x, y)
        self.fit()
        self.camera.centre_on(at.x, at.y)
        self.mapping = False

    def inside(self, x: float, y: float) -> bool:
        """Return whether the pixel (``x``, ``y``) is on the game itself."""
        at = self.fit().to_game(x, y)
        return 0 <= at.x <= self.game.width and 0 <= at.y <= self.game.height

    # ----- the mouse and keys (and the phone's buttons) -----

    def click(self, x: float, y: float, *, alt: bool = False) -> bool:
        """Pass on a click at the pixel (``x``, ``y``) if it's on the game; return if it was.

        On the map, a click moves the view there instead.
        """
        if self.mapping and not self.paused:
            self.go_to(x, y)
            return True
        if self.paused or not self.inside(x, y):
            return False
        at = self.fit().to_game(x, y)
        self.game.point(at.x, at.y, alt=alt)
        return True

    def aim(self, x: float, y: float) -> None:
        """Pass on the mouse at the pixel (``x``, ``y``) (a game steered by it; not paused)."""
        if not self.paused:
            at = self.fit().to_game(x, y)
            self.game.aim(at.x, at.y)

    # ----- dragging (the mouse, or a finger) -----

    def grab(self, x: float, y: float) -> bool:
        """Pick up what's at the pixel (``x``, ``y``) if the spec drags; say if it was asked."""
        if self.paused or not self.spec.drags:
            return False
        at = self.fit().to_game(x, y)
        self.game.grab(at.x, at.y)
        return self.game.dragging

    def drag(self, x: float, y: float) -> None:
        """Move what's carried to the pixel (``x``, ``y``)."""
        if self.game.dragging:
            self.aim(x, y)

    def drop(self, x: float, y: float) -> None:
        """Put down what's carried at the pixel (``x``, ``y``)."""
        at = self.fit().to_game(x, y)
        self.game.drop(at.x, at.y)

    def press(self, control: Control) -> None:
        """Hold ``control`` down (a key, a finger on a half of the table or a button)."""
        if not self.paused:
            self.game.press(control)

    def release(self, control: Control) -> None:
        """Let ``control`` go (the key or finger lifted)."""
        self.game.release(control)

    def tap_control(self, control: Control) -> None:
        """Press and let go of ``control`` at once (a tapped button)."""
        self.press(control)
        self.release(control)

    def let_go(self) -> None:
        """Let every control go (the screen is going)."""
        self.game.let_go()

    # ----- touches -----

    def tap(self, x: float, y: float) -> None:
        """Pass on a tap at the pixel (``x``, ``y``) (the second button, if taps flag).

        On the map, a tap moves the view there instead.
        """
        if self.mapping and not self.paused:
            self.go_to(x, y)
            return
        self._point(x, y, alt=self.spec.tap_flags)

    def hold(self, x: float, y: float) -> None:
        """Pass on a press and hold at the pixel (``x``, ``y``): the button a tap isn't.

        That's the first if taps flag, or the second if holds do (neither: nothing).
        """
        if (self.spec.tap_flags or self.spec.hold_flags) and not self.mapping:
            self._point(x, y, alt=not self.spec.tap_flags)

    def _point(self, x: float, y: float, *, alt: bool) -> None:
        if self.paused or not self.spec.taps:
            return
        if self.too_far:
            return  # (too small to tap the right square)
        at = self.fit().to_game(x, y)
        self.game.point(at.x, at.y, alt=alt)

    def pan(self, dx: float, dy: float) -> None:
        """Move the view ``dx``, ``dy`` pixels (a finger dragging the game), if it zooms."""
        if self.camera is not None and not self.mapping:
            self.fit()  # (so the camera knows the play area)
            self.camera.pan(dx, dy)

    def zoom(self, factor: float, x: float, y: float) -> None:
        """Zoom by ``factor`` round the pixel (``x``, ``y``) (fingers pinching), if it zooms."""
        if self.camera is not None and not self.mapping:
            self.fit()
            self.camera.zoom(factor, x, y)

    @property
    def restarting(self) -> bool:
        """Return whether a tap on the play area now should start a new game (it's over)."""
        return self.spec.restarts and self.game.over

    def tilt(self, stick: Stick, dx: float, dy: float, reach: float) -> None:
        """Lean ``stick`` by a thumb ``dx``, ``dy`` pixels from its middle (see :func:`lean`)."""
        if self.paused or not self.spec.sticks:
            return
        way = lean(dx, dy, reach)
        self.game.tilt(stick, way.x, way.y)

    def let_go_of(self, stick: Stick) -> None:
        """Let ``stick`` spring back to the middle (the thumb lifted)."""
        self.game.tilt(stick, 0.0, 0.0)

    def slide(self, fraction: float) -> None:
        """Follow a finger ``fraction`` of the way along the strip (moving the paddle)."""
        if self.paused or not self.spec.slides:
            return
        self.game.aim(along(fraction) * self.game.width, self.game.height)

    def slide_tap(self, fraction: float) -> None:
        """Pass on a tap ``fraction`` of the way along the strip (a click there: a serve)."""
        if self.paused or not self.spec.slides:
            return
        self.game.point(along(fraction) * self.game.width, self.game.height)
