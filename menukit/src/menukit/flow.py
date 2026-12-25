"""A game's screens, one over another: the :class:`Flow` a back end shows (no toolkit).

The flow is the game's safety net. Every call into a screen (the clock, a key, the
pointer, a click, drawing) is guarded: if the screen's code raises, the flow records a
:class:`~menukit.faults.Fault`, hands it to ``faulted`` (a :class:`~menukit.faults.FaultLog`,
say), and puts a recovery screen in the failed one's place (:func:`~menukit.recovery.recovery`,
or the game's own). If faults come too thick and fast, or the recovery screen itself fails,
the flow gives up cleanly: it quits with :data:`FAULT_STATUS`, the log written.

It also keeps what reaches the screens sane, so that nothing a player does with the keys,
the mouse or the window can overload them: time comes in steps no longer than
:data:`LONGEST_STEP` (never negative, never infinite); at most :data:`MOST_INPUTS_A_TICK`
keys and clicks reach a screen between two ticks (the rest are counted in
:attr:`Flow.dropped`); a point off in infinity is ignored; and the screens can't stack up
past :data:`MOST_SCREENS`.
"""

from __future__ import annotations

import contextlib
import math
from collections.abc import Callable
from typing import TypeVar

from menukit.faults import Fault
from menukit.look import Look
from menukit.recovery import recovery
from menukit.screen import Back, Move, Push, Quit, Reset, Screen, Stage, Swap
from sketchkit.sketch import Point, Sketch

T = TypeVar("T")

FAULT_STATUS = 70
"""The status a flow quits with when it gives up on faults (a software error, as sysexits)."""
LONGEST_STEP = 0.25
"""The most seconds one tick may count (after a stall, the screens don't leap ahead)."""
MOST_INPUTS_A_TICK = 24
"""The most keys and clicks a screen hears between two ticks."""
MOST_SCREENS = 64
"""The most screens on the stack; one more is a fault (a screen pushing itself forever)."""
MOST_FAULTS = 5
STORM_SECONDS = 10.0
"""More than :data:`MOST_FAULTS` faults in this many seconds, and the flow gives up."""
KEPT_FAULTS = 20
LONGEST_KEY = 32


class FlowError(RuntimeError):
    """A screen asked the flow for something it can't do."""


class Flow:
    """Screens in a stack from ``first``: the top one is shown, and answers the player.

    ``faulted`` hears each fault; ``recover`` makes the screen shown after one (menukit's
    plain one if not given). Once a screen quits, or the flow gives up, :attr:`status`
    holds the status to close with, and the flow answers nothing more.
    """

    def __init__(
        self,
        first: Screen,
        stage: Stage | None = None,
        *,
        faulted: Callable[[Fault], None] = lambda _fault: None,
        recover: Callable[[Fault], Screen] = recovery,
        look: Look | None = None,
        turns: bool = False,
    ) -> None:
        """Start on ``first``, on ``stage`` (a 1600 by 900 one if not given).

        ``look`` is how its screens draw (one given its own keeps it); none, the plain look.
        If it ``turns``, its stage is upright while its window is (:meth:`fit_to`).
        """
        self.stage = stage or Stage()
        self.turns = turns
        self.look = look
        self.stack: list[Screen] = [first]
        self.status: int | None = None
        self.faulted = faulted
        self.recover = recover
        self.faults: list[Fault] = []  # the latest few
        self.fault_count = 0
        self.recovering: Screen | None = None
        self.clock = 0.0
        self.inputs = 0
        self.dropped = 0

    @property
    def screen(self) -> Screen:
        """Return the screen on top."""
        return self.stack[-1]

    @property
    def finished(self) -> bool:
        """Return whether a screen has quit (or the flow gave up)."""
        return self.status is not None

    def apply(self, move: Move | None) -> None:
        """Make ``move`` (``None``: stay as it is).

        Raises:
            FlowError: if it isn't a move, or would stack too many screens.
        """
        if move is None or self.finished:
            return
        if isinstance(move, Push):
            if len(self.stack) >= MOST_SCREENS:
                raise FlowError(f"more than {MOST_SCREENS} screens stacked up")
            self.stack.append(move.screen)
        elif isinstance(move, Swap):
            self.stack[-1] = move.screen
        elif isinstance(move, Reset):
            self.stack = [move.screen]
        elif isinstance(move, Back):
            if len(self.stack) == 1:
                self.status = 0
            else:
                self.stack.pop()
        elif isinstance(move, Quit):
            self.status = move.status
        else:
            raise FlowError(f"{move!r} isn't a move")

    # The guard

    def _guard(self, where: str, call: Callable[[], T]) -> T | None:
        """Return what ``call`` returns; if it raises, note the fault and recover."""
        screen = self.screen
        try:
            return call()
        except Exception as error:  # noqa: BLE001 - the safety net: every failure, recorded
            self._fault(Fault.of(error, where, type(screen).__name__, self.clock), screen)
            return None

    def _answer(self, where: str, call: Callable[[], Move | None]) -> None:
        """Make the move ``call`` returns, guarded (a bad move is the screen's fault)."""

        def answered() -> None:
            self.apply(call())

        self._guard(where, answered)

    def _fault(self, fault: Fault, screen: Screen) -> None:
        """Record ``fault``, raised by ``screen``, and put a recovery screen in its place."""
        self.faults = [*self.faults[-(KEPT_FAULTS - 1) :], fault]
        self.fault_count += 1
        with contextlib.suppress(Exception):  # a failing log mustn't take the game down
            self.faulted(fault)
        recent = [past for past in self.faults if self.clock - past.at <= STORM_SECONDS]
        if len(recent) > MOST_FAULTS or screen is self.recovering:
            self.status = FAULT_STATUS
            return
        try:
            shown = self.recover(fault)
        except Exception:  # noqa: BLE001 - no recovery screen: give up cleanly
            self.status = FAULT_STATUS
            return
        if self.stack and self.stack[-1] is screen:
            self.stack[-1] = shown
        else:
            self.stack.append(shown)
        self.recovering = shown

    def _input(self) -> bool:
        """Return whether one more key or click may reach the screen before the next tick."""
        if self.finished:
            return False
        if self.inputs >= MOST_INPUTS_A_TICK:
            self.dropped += 1
            return False
        self.inputs += 1
        return True

    # What a back end calls

    def fit_to(self, width: float, height: float) -> None:
        """Note that its window is ``width`` by ``height`` now: one that turns has its shape."""
        if self.turns:
            self.stage = Stage.shaped(width, height)

    def report(self, error: BaseException, where: str) -> None:
        """Record ``error``, raised outside any screen's call (in the back end, a thread)."""
        if not self.finished:
            self._fault(Fault.of(error, where, "outside", self.clock), self.screen)

    def draw(self, sketch: Sketch) -> None:
        """Draw the screen on top, in its look (if it fails, the recovery screen in its place)."""
        if self.look is not None and self.screen.look is None:
            self.screen.look = self.look
        styled = self.screen.styled
        styled.clock = self.clock
        self._guard("draw", lambda: styled.behind(sketch, self.stage))
        before = self.fault_count
        self._guard("draw", lambda: self.screen.draw(sketch, self.stage))
        if self.fault_count != before and not self.finished:
            self._guard("draw", lambda: self.screen.draw(sketch, self.stage))

    def tick(self, seconds: float) -> None:
        """Tell the screen on top that ``seconds`` have gone by (kept to a sane step)."""
        if self.finished:
            return
        step = seconds if math.isfinite(seconds) else 0.0
        step = min(max(step, 0.0), LONGEST_STEP)
        self.clock += step
        self.inputs = 0
        self._answer("tick", lambda: self.screen.tick(step))

    def key(self, name: str) -> None:
        """Hand the key called ``name`` to the screen on top."""
        if not isinstance(name, str) or not 0 < len(name) <= LONGEST_KEY:
            return
        if self._input():
            self._answer(f"key({name!r})", lambda: self.screen.key(name))

    def point(self, at: Point) -> None:
        """Tell the screen on top where the pointer is (a point off in infinity is ignored)."""
        if not self.finished and _sane(at):
            self._guard("point", lambda: self.screen.point(at, self.stage))

    def press(self, at: Point) -> None:
        """Hand a click or tap at ``at`` to the screen on top."""
        if _sane(at) and self._input():
            self._answer("press", lambda: self.screen.press(at, self.stage))


def _sane(at: Point) -> bool:
    """Return whether ``at`` is a point with finite numbers."""
    try:
        return math.isfinite(at.x) and math.isfinite(at.y)
    except (AttributeError, TypeError):
        return False
