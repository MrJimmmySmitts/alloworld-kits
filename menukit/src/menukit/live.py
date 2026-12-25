"""A menu that keeps up with what it's about: a :class:`LiveMenu` (no toolkit).

Its buttons and the words under its title are asked for each time it's drawn, so they're right
when another screen has changed something (Continue, once there's a game to carry on).
"""

from __future__ import annotations

from collections.abc import Callable

from menukit.menu import Item, Menu
from menukit.screen import Move, Stage
from sketchkit.sketch import Sketch


def _nothing() -> str:
    return ""


class LiveMenu(Menu):
    """A menu of the buttons ``make`` returns, and the ``words`` under its title."""

    def __init__(
        self,
        title: str,
        make: Callable[[], tuple[Item, ...]],
        words: Callable[[], str] = _nothing,
        *,
        leave: Move | None = None,
        behind: Callable[[], str | None] = lambda: None,
    ) -> None:
        """Make it as they are now; ``behind`` returns its backdrop."""
        super().__init__(title, make(), subtitle=words(), leave=leave, backdrop=behind())
        self._make, self._words, self._behind = make, words, behind

    def draw(self, sketch: Sketch, stage: Stage) -> None:
        """Draw it as it is now."""
        self.items, self.subtitle, self.backdrop = self._make(), self._words(), self._behind()
        self.focus = min(self.focus, len(self.items) - 1)
        if not self.items[self.focus].enabled:
            self.move_focus(1)
        super().draw(sketch, stage)
