"""The buttons every solitaire has: Undo, Hint and Restart (:func:`helpers`; no toolkit).

Hint turns into Finish once the rest is only tidying up.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from hudkit.buttons import Button

if TYPE_CHECKING:
    from cardkit.game import SolitaireGame

BUTTON_ROUND = 1.6  # how round their corners are, in the table's units


class Help(Button["SolitaireGame"]):
    """Lights a useful move, or once only tidying up is left, does it."""

    def says(self, game: SolitaireGame) -> str:
        """Return what it would do."""
        return "Finish" if self._finishes(game) else self.words

    def strong(self, game: SolitaireGame) -> bool:
        """Return whether it offers to finish."""
        return self._finishes(game)

    def tapped(self, game: SolitaireGame) -> None:
        """Finish, if that's what it offers, or ask for a hint."""
        if self._finishes(game):
            game.finish()
        else:
            game.ask()

    @staticmethod
    def _finishes(game: SolitaireGame) -> bool:
        return bool(game.top.ending) and not game.over


def _moved(game: SolitaireGame) -> bool:
    return game.playable and game.top.play.moved


def _playable(game: SolitaireGame) -> bool:
    return game.playable


def helpers(**looks: Any) -> list[Button[Any]]:
    """Return them, in that order, with a button's ``looks`` (their places are the frame's)."""
    return [
        Button("undo", None, "Undo", lambda game: game.undo(), live=_moved, **looks),
        Help("hint", None, "Hint", live=_playable, **looks),
        Button("restart", None, "Restart", lambda game: game.restart(), live=_moved, **looks),
    ]
