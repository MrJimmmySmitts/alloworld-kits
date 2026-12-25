"""A button that turns to the next thing the player has opened: :class:`Chooser` (no toolkit).

Card backs, hats, colours: whatever's in the game's :class:`~arcadekit.unlocks.Unlocks`. It names
the one in play, and while there's only the one, says when the next opens instead.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from arcadekit.unlocks import Unlocks
from hudkit.buttons import Button
from hudkit.pieces import always
from hudkit.place import Place

G_contra = TypeVar("G_contra", contravariant=True)


class Chooser(Button[G_contra]):
    """The next of some ``unlocks``, round to the first."""

    def __init__(
        self,
        key: str,
        place: Place | None,
        words: str,
        unlocks: Unlocks[Any],
        *,
        level: Callable[[G_contra], int],
        picked: Callable[[G_contra], str],
        pick: Callable[[G_contra, str], object],
        live: Callable[[G_contra], bool] = always,
        **looks: Any,
    ) -> None:
        """Make it: ``picked`` and ``pick`` get and set the key of the one in play.

        ``looks`` are a button's own (``size``, ``radius``, ``dims``, ``shown``).
        """
        super().__init__(key, place, words, live=live, **looks)
        self.unlocks = unlocks
        self._level = level
        self._picked = picked
        self._pick = pick

    def _waits(self, game: G_contra) -> bool:
        """Return whether there's only the one yet, and more to come."""
        level = self._level(game)
        return len(self.unlocks.open(level)) == 1 and self.unlocks.next_at(level) is not None

    def live(self, game: G_contra) -> bool:
        """Return whether there's another to turn to (or none left to open)."""
        return super().live(game) and not self._waits(game)

    def under(self, game: G_contra) -> str:
        """Return the name of the one in play, or when the next opens."""
        level = self._level(game)
        coming = self.unlocks.next_at(level)
        if coming is not None and self._waits(game):
            return f"New at level {coming.level}"
        name: str = self.unlocks.picked(self._picked(game), level).name
        return name

    def tapped(self, game: G_contra) -> None:
        """Turn to the next."""
        now, level = self._picked(game), self._level(game)
        turned = self.unlocks.after(now, level).key
        if turned != now:
            self._pick(game, turned)
