"""A meter for button spam: presses heard on the game's clock (no toolkit).

A :class:`SpamMeter` hears each press (:meth:`~SpamMeter.press`) and the passing of time
(:meth:`~SpamMeter.tick`, the same seconds the game's screens get). Its
:attr:`~SpamMeter.rate` is the presses in the last :attr:`~SpamMeter.window` seconds,
per second. Kept at :attr:`~SpamMeter.need` or more for :attr:`~SpamMeter.hold`
seconds, it overloads: :meth:`~SpamMeter.tick` says so once, and it stays overloaded
until :meth:`~SpamMeter.reset`.

It keeps at most :data:`MOST_PRESSES` presses, so no amount of spam makes it slow; a
rate needing more than that can't be asked for.

    >>> meter = SpamMeter(need=10, window=1.0)
    >>> for _ in range(12):
    ...     meter.press()
    ...     overloaded = meter.tick(0.05)
    >>> meter.overloaded
    True
"""

from __future__ import annotations

import math
from collections import deque

MOST_PRESSES = 512
"""The most presses a meter remembers."""


def _seconds(seconds: float) -> float:
    """Return ``seconds`` as a sane step of time: finite, and not below zero."""
    try:
        seconds = float(seconds)
    except (TypeError, ValueError):
        return 0.0
    return seconds if math.isfinite(seconds) and seconds > 0 else 0.0


class SpamMeter:
    """Hears presses and time, and overloads when the presses come fast enough.

    Attributes:
        need: The presses a second it takes.
        window: How many seconds back the rate counts.
        hold: How many seconds the rate must stay at ``need`` (0: the moment it's met).
        clock: Seconds heard so far.
        presses: Every press heard, however long ago (not just those remembered).
        peak: The highest rate it has reached.
        overloaded: Whether it has overloaded (until :meth:`reset`).
    """

    def __init__(self, *, need: float = 10.0, window: float = 1.0, hold: float = 0.0) -> None:
        """Make a meter.

        Args:
            need: The presses a second it takes; above zero.
            window: The seconds the rate counts back over; above zero.
            hold: The seconds the rate must be held at ``need``; zero or more.

        Raises:
            ValueError: For a meter that couldn't overload, or would never stop.
        """
        if not (math.isfinite(need) and need > 0 and math.isfinite(window) and window > 0):
            raise ValueError("a meter needs a rate and a window above zero")
        if not (math.isfinite(hold) and hold >= 0):
            raise ValueError("a meter's hold is zero seconds or more")
        if need * window > MOST_PRESSES:
            raise ValueError(f"a meter remembers {MOST_PRESSES} presses; ask for fewer")
        self.need = float(need)
        self.window = float(window)
        self.hold = float(hold)
        self.clock = 0.0
        self.presses = 0
        self.peak = 0.0
        self.overloaded = False
        self._heard: deque[float] = deque(maxlen=MOST_PRESSES)
        self._held = 0.0

    @property
    def rate(self) -> float:
        """The presses a second, over the last :attr:`window` seconds."""
        since = self.clock - self.window
        return sum(1 for at in self._heard if at > since) / self.window

    @property
    def level(self) -> float:
        """How near it is to overloading, 0 to 1, for a gauge.

        Without a hold, the rate against what it needs; with one, half that and half the
        hold held so far. It's 1 only once overloaded.
        """
        if self.overloaded:
            return 1.0
        by_rate = min(self.rate / self.need, 1.0)
        if not self.hold:
            return by_rate
        return min(0.5 * by_rate + 0.5 * min(self._held / self.hold, 1.0), 0.99)

    def press(self) -> None:
        """Hear a press, now on the meter's clock."""
        self.presses += 1
        self._heard.append(self.clock)

    def tick(self, seconds: float) -> bool:
        """Let ``seconds`` pass; return whether the meter overloaded in them (once only).

        Args:
            seconds: Time passed; a negative or impossible step counts as none.

        Returns:
            True on the tick it overloads; False before and after.
        """
        step = _seconds(seconds)
        self.clock += step
        since = self.clock - self.window
        while self._heard and self._heard[0] <= since:
            self._heard.popleft()
        rate = len(self._heard) / self.window
        self.peak = max(self.peak, rate)
        if self.overloaded:
            return False
        self._held = self._held + step if rate >= self.need else 0.0
        if rate >= self.need and self._held >= self.hold:
            self.overloaded = True
            return True
        return False

    def reset(self) -> None:
        """Forget every press and the overload, as new (the clock carries on)."""
        self._heard.clear()
        self._held = 0.0
        self.presses = 0
        self.peak = 0.0
        self.overloaded = False
