"""A game played a turn at a time, that can be taken back: :class:`Turns` (no toolkit).

What's on the table is a value that's never changed (``S``: a frozen dataclass, a tuple): a move
makes a new one. So every one there's been can be kept, and taking a move back is going back to
the last.

It's who a turn's :class:`~arcadekit.actions.Action` is done by: an action's ``ready`` reads
:attr:`Turns.now`, and its ``land`` calls :meth:`Turns.play`::

    @dataclass(frozen=True, kw_only=True)
    class Take(Action[Turns[int], str]):
        count: int

        def ready(self, by): return by.now >= self.count
        def land(self, by): by.play(by.now - self.count)

    matches = Turns(21)
    matches.do(Take(key="take", name="Take", count=3))    # True: 18 are left
    matches.undo()                                        # 21 again
"""

from __future__ import annotations

from typing import Any, Generic, Self, TypeVar

from arcadekit.actions import Action

S = TypeVar("S")


class Turns(Generic[S]):
    """A game's state now, and every one before it."""

    def __init__(self, start: S) -> None:
        """Begin at ``start``."""
        self.now = start
        self.made = 0  # moves made: taking one back doesn't make it fewer
        self._past: list[S] = []

    @property
    def start(self) -> S:
        """Return how it began."""
        return self._past[0] if self._past else self.now

    @property
    def moved(self) -> bool:
        """Return whether there's anything to take back."""
        return bool(self._past)

    def do(self, action: Action[Self, Any]) -> bool:
        """Do ``action``, if there's any point now; return whether it was done."""
        if not action.ready(self):
            return False
        action.land(self)
        return True

    def play(self, state: S) -> None:
        """Go on to ``state``: a move's been made."""
        self._past.append(self.now)
        self.now = state
        self.made += 1

    def undo(self) -> bool:
        """Take the last move back; return whether there was one."""
        if not self._past:
            return False
        self.now = self._past.pop()
        return True

    def restart(self) -> bool:
        """Go back to how it began, which can be taken back too; return whether that's a change."""
        start = self.start
        if start == self.now:
            return False
        self._past.append(self.now)
        self.now = start
        return True
