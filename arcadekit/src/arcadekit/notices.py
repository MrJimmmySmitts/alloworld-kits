"""What a game says for a moment: "Saved!", "Floor 3", a combo's name (no toolkit).

A :class:`Notice` holds the last thing said, and shows it for a while. Something else said takes
its place; something said :meth:`~Notice.also` at the same moment is added to it. Counted in the
game's ticks, so a replay shows the same. Words that rise from a spot are :mod:`arcadekit.pops`.
"""

from __future__ import annotations

from arcadekit.core import steps


class Notice:
    """The last thing said."""

    def __init__(self, seconds: float = 1.5) -> None:
        """Show each thing for ``seconds``."""
        self.seconds = seconds
        self._words = ""
        self._said_at = 0

    def say(self, words: str, tick: int) -> None:
        """Say ``words`` at ``tick``, in place of anything showing."""
        self._words = words
        self._said_at = tick

    def also(self, words: str, tick: int) -> None:
        """Say ``words`` too: after whatever was said at this same ``tick``, if anything was."""
        now = self._words if self._said_at == tick else ""
        self.say(f"{now} · {words}" if now else words, tick)

    def showing(self, tick: int) -> str:
        """Return what shows at ``tick`` (``""``: nothing)."""
        return self._words if tick - self._said_at < steps(self.seconds) else ""
