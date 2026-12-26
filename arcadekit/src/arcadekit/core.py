"""A game's rules, moving on in fixed steps (no toolkit).

Every game is a subclass of :class:`ArcadeGame`. Time only moves on in whole
steps of :data:`STEP` seconds, each made by :meth:`ArcadeGame.step`, so a game
plays the same on a fast computer and a slow one. Its randomness comes from
:attr:`ArcadeGame.random`, seeded when it's made, and every input is noted with
the step it arrived on (:attr:`ArcadeGame.inputs`). So :func:`replay` can play a
game again exactly: tests use that, and so could a bug report.

The UI holds the clock: a :class:`Stepper` turns the real time between frames
into the number of steps to make, keeping the remainder for the next frame.

Besides buttons, a game can be played with two thumb sticks (:class:`Stick`):
one to move, one to aim, each tilted any way and any amount. A game reads them
with :meth:`ArcadeGame.steering` and :meth:`ArcadeGame.aiming`, which fall back on
the arrow keys and the mouse, so the same game plays on a keyboard and a phone.

Things can be dragged, too (a card, a chess piece): :meth:`ArcadeGame.grab` picks up
what's at a point, :meth:`ArcadeGame.aim` moves it, and :meth:`ArcadeGame.drop` puts it
down. A drag that can't finish (the play paused, the mouse lost) is let go, not dropped.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum
from typing import TypeVar

from arcadekit.vector import Vec

STEPS_A_SECOND = 120
STEP = 1 / STEPS_A_SECOND
MOST_STEPS = STEPS_A_SECOND // 4
"""The most steps one frame makes: after a long stall the game skips ahead, not races."""


def steps(seconds: float) -> int:
    """Return ``seconds`` as whole game steps."""
    return round(seconds * STEPS_A_SECOND)


def per_step(per_second: float) -> float:
    """Return a rate a second (a speed, units a second) as a rate a step."""
    return per_second / STEPS_A_SECOND


class Control(Enum):
    """A button the player holds or taps; the UI maps keys onto these."""

    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"
    ACTION = "action"  # the main button: launch, flip, reveal
    ALT = "alt"  # the second button: flag, the other flipper
    USE = "use"  # to use what's at hand: open a chest, pull a lever, talk
    DASH = "dash"  # a burst of movement: a dodge or a dash
    BOOST = "boost"  # a power for a while: a rage, a shield, a slow-down
    ITEMS = "items"  # to look at what's carried: a bag, a jar
    PAUSE = "pause"  # to hold play still by the game's own rules: to set a scene up


class Stick(Enum):
    """A thumb stick: the one that moves the player, or the one that aims."""

    MOVE = "move"
    AIM = "aim"


class Phase(Enum):
    """Where a game is: waiting for the first move, being played, or over."""

    READY = "ready"
    PLAYING = "playing"
    OVER = "over"


@dataclass(frozen=True)
class Input:
    """One input, and the step it arrived on.

    ``kind`` is ``press``, ``release``, ``point``, ``aim``, ``tilt``, ``grab``, ``drop``
    or ``lose`` (a drag let go, not dropped). For a
    press or release, ``control`` says which; a ``point`` (a click, in the game's
    own units) has ``x``, ``y`` and ``alt`` (the second mouse button); an ``aim``
    (the mouse moving, for games steered by it), a ``grab`` and a ``drop`` have ``x`` and
    ``y``; a ``tilt``
    has the ``stick`` and how far it leans, ``x`` and ``y``, each -1 to 1.
    """

    tick: int
    kind: str
    control: Control | None = None
    x: float = 0.0
    y: float = 0.0
    alt: bool = False
    stick: Stick | None = None


class ArcadeGame:
    """The rules of one game, played from :attr:`seed`.

    Subclasses set :attr:`width` and :attr:`height` (the play area, in the
    game's own units, which the UI scales to fit) and override :meth:`update`,
    and :meth:`pressed` or :meth:`pointed` for inputs that act at once. A game
    starts :attr:`~Phase.READY` and only moves on once something calls
    :meth:`start` (usually the player's first move), until :meth:`end`.
    """

    width: float = 100.0
    height: float = 100.0

    def __init__(self, seed: int) -> None:
        """Start a game whose randomness comes from ``seed``."""
        self.seed = seed
        self.random = random.Random(seed)  # noqa: S311 - a game, not a secret: replays need the seed
        self.ticks = 0
        self.score = 0
        self.won = False  # set by a game that can be won, before it ends
        self.phase = Phase.READY
        self.inputs: list[Input] = []
        self._held: set[Control] = set()
        self._tilts: dict[Stick, Vec] = {}
        self.pointer: Vec | None = None  # where the mouse was last aimed, in the game's units
        self.dragging = False  # between a grab and its drop

    @property
    def over(self) -> bool:
        """Return whether the game has ended."""
        return self.phase is Phase.OVER

    @property
    def seconds(self) -> float:
        """Return how long it has been played (steps, as seconds)."""
        return self.ticks * STEP

    def held(self, control: Control) -> bool:
        """Return whether ``control`` is held down."""
        return control in self._held

    def press(self, control: Control) -> None:
        """Hold ``control`` down (a repeat while it's held is ignored)."""
        if self.over or control in self._held:
            return
        self._held.add(control)
        self.inputs.append(Input(self.ticks, "press", control))
        self.pressed(control)

    def release(self, control: Control) -> None:
        """Let ``control`` go."""
        if control not in self._held:
            return
        self._held.discard(control)
        self.inputs.append(Input(self.ticks, "release", control))
        self.released(control)

    def point(self, x: float, y: float, *, alt: bool = False) -> None:
        """Click at (``x``, ``y``) in the game's units; ``alt`` for the second button."""
        if self.over:
            return
        self.inputs.append(Input(self.ticks, "point", x=x, y=y, alt=alt))
        self.pointed(x, y, alt=alt)

    def aim(self, x: float, y: float) -> None:
        """Note the mouse moving to (``x``, ``y``), in the game's units."""
        if self.over:
            return
        self.inputs.append(Input(self.ticks, "aim", x=x, y=y))
        self.pointer = Vec(x, y)
        self.aimed(x, y)

    def grab(self, x: float, y: float) -> None:
        """Start a drag at (``x``, ``y``), in the game's units: pick up what's there."""
        if self.over or self.dragging:
            return
        self.inputs.append(Input(self.ticks, "grab", x=x, y=y))
        self.pointer = Vec(x, y)
        self.dragging = True
        self.grabbed(x, y)

    def drop(self, x: float, y: float) -> None:
        """End the drag at (``x``, ``y``): put down what's carried."""
        if not self.dragging:
            return
        self.inputs.append(Input(self.ticks, "drop", x=x, y=y))
        self.pointer = Vec(x, y)
        self.dragging = False
        self.dropped(x, y)

    def lose(self) -> None:
        """Let the drag go without dropping it anywhere: what's carried goes back."""
        if not self.dragging:
            return
        self.inputs.append(Input(self.ticks, "lose"))
        self.dragging = False
        self.lost()

    def tilt(self, stick: Stick, x: float, y: float) -> None:
        """Lean ``stick`` by (``x``, ``y``), each -1 to 1 (0, 0: let go); no further than 1."""
        lean = Vec(x, y).clamped(1.0)
        if self.over or lean == self.tilt_of(stick):
            return
        if lean == Vec():
            self._tilts.pop(stick, None)
        else:
            self._tilts[stick] = lean
        self.inputs.append(Input(self.ticks, "tilt", x=lean.x, y=lean.y, stick=stick))
        self.tilted(stick, lean)

    def tilt_of(self, stick: Stick) -> Vec:
        """Return how far ``stick`` leans (no further than 1; zero when let go)."""
        return self._tilts.get(stick, Vec())

    def steering(self) -> Vec:
        """Return the way the player is steered, no longer than 1.

        The move stick, if it leans; otherwise the arrows held, as a direction
        (two at once go diagonally, no faster than one).
        """
        lean = self.tilt_of(Stick.MOVE)
        if lean != Vec():
            return lean
        x = self.held(Control.RIGHT) - self.held(Control.LEFT)
        y = self.held(Control.DOWN) - self.held(Control.UP)
        return Vec(x, y).normalised()

    def aiming(self, origin: Vec) -> Vec:
        """Return the way aimed from ``origin``, at length 1 (zero: not aimed anywhere).

        The aim stick, if it leans; otherwise towards where the mouse was last aimed.
        """
        lean = self.tilt_of(Stick.AIM)
        if lean != Vec():
            return lean.normalised()
        if self.pointer is None:
            return Vec()
        return (self.pointer - origin).normalised()

    def step(self) -> None:
        """Move the game on by one step, if it's being played (time stands still otherwise)."""
        if self.phase is not Phase.PLAYING:
            return
        self.ticks += 1
        self.update()

    def start(self) -> None:
        """Start play, if it's waiting for the first move."""
        if self.phase is Phase.READY:
            self.phase = Phase.PLAYING

    def let_go(self) -> None:
        """Let every held control go, and any drag (when play is paused, keys let go unseen)."""
        self.lose()
        for control in list(Control):
            self.release(control)
        for stick in list(self._tilts):
            self.tilt(stick, 0.0, 0.0)

    def end(self) -> None:
        """End the game (it can't be played on)."""
        self.phase = Phase.OVER
        self.dragging = False
        self._held.clear()
        self._tilts.clear()

    # ----- for subclasses -----

    def update(self) -> None:
        """Make one step of the game's rules."""

    def pressed(self, control: Control) -> None:
        """React at once to ``control`` being pressed."""

    def released(self, control: Control) -> None:
        """React at once to ``control`` being let go."""

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """React to a click at (``x``, ``y``)."""

    def aimed(self, x: float, y: float) -> None:
        """React to the mouse moving to (``x``, ``y``) (most games ignore it)."""

    def grabbed(self, x: float, y: float) -> None:
        """React to a drag starting at (``x``, ``y``)."""

    def dropped(self, x: float, y: float) -> None:
        """React to the drag ending at (``x``, ``y``)."""

    def lost(self) -> None:
        """React to the drag being let go, dropped nowhere."""

    def tilted(self, stick: Stick, lean: Vec) -> None:
        """React at once to ``stick`` leaning by ``lean`` (most games read it each step)."""


G = TypeVar("G", bound=ArcadeGame)


def replay(make: Callable[[int], G], seed: int, inputs: Iterable[Input], ticks: int) -> G:
    """Play a new game from ``seed`` with ``inputs`` for ``ticks`` steps; return it.

    A game played live and its replay end up the same, step for step.
    """
    game = make(seed)
    pending = sorted(inputs, key=lambda i: i.tick)
    index = 0
    for tick in range(ticks + 1):
        while index < len(pending) and pending[index].tick == tick:
            _apply(game, pending[index])
            index += 1
        if tick < ticks:
            game.step()
    return game


def _apply(game: ArcadeGame, entry: Input) -> None:
    if entry.kind == "point":
        game.point(entry.x, entry.y, alt=entry.alt)
    elif entry.kind == "aim":
        game.aim(entry.x, entry.y)
    elif entry.kind == "grab":
        game.grab(entry.x, entry.y)
    elif entry.kind == "drop":
        game.drop(entry.x, entry.y)
    elif entry.kind == "lose":
        game.lose()
    elif entry.kind == "tilt" and entry.stick is not None:
        game.tilt(entry.stick, entry.x, entry.y)
    elif entry.control is not None and entry.kind == "press":
        game.press(entry.control)
    elif entry.control is not None:
        game.release(entry.control)


class Stepper:
    """Turns real time into whole steps, keeping what's left over for next time."""

    def __init__(self, step: float = STEP, most: int = MOST_STEPS) -> None:
        """Make steps of ``step`` seconds, at most ``most`` at a time."""
        self.step = step
        self.most = most
        self._left = 0.0

    def advance(self, seconds: float) -> int:
        """Add ``seconds`` of real time; return how many steps to make now."""
        self._left += max(seconds, 0.0)
        steps = int(self._left / self.step)
        self._left -= steps * self.step
        if steps > self.most:
            steps, self._left = self.most, 0.0  # a stall: skip ahead
        return steps

    def reset(self) -> None:
        """Forget any time left over (after a pause)."""
        self._left = 0.0
