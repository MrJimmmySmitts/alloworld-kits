"""The cards on the screen, as a piece: :class:`Cards` (no toolkit).

It draws every pile of a game's :class:`~cardkit.laid.Laid` table, in the game's
:class:`~cardkit.look.CardLook`. Only what can be seen is drawn, and cards that are gliding or in
hand go over the rest.
"""

from __future__ import annotations

from typing import NamedTuple, Protocol, TypeVar

from arcadekit.vector import Vec
from cardkit.cards import Card
from cardkit.laid import Laid, Light
from cardkit.look import CardLook
from cardkit.table import Spot
from hudkit.pieces import Piece
from hudkit.place import Box
from sketchkit.sketch import Sketch


class CardGame(Protocol):
    """What the piece needs of a game: its cards, and how they look."""

    @property
    def top(self) -> Laid:
        """Return the table."""

    @property
    def look(self) -> CardLook:
        """Return how its cards look."""


G_contra = TypeVar("G_contra", bound=CardGame, contravariant=True)


class Cards(Piece[G_contra]):
    """Every pile, over the whole of what it's on (the layout says where)."""

    def __init__(self, key: str = "cards") -> None:
        """Be all the cards."""
        super().__init__(key, None)

    def bare(self, game: G_contra, spot: Spot) -> bool:
        """Return whether the empty place at ``spot`` isn't to be drawn now."""
        del game, spot
        return False

    def takes(self, game: G_contra) -> bool:
        """Return that it lets the pointer through: the game answers for the cards."""
        del game
        return False

    def draw(self, sketch: Sketch, box: Box, game: G_contra) -> None:
        """Draw the cards at rest, pile by pile, then those that are moving."""
        del box
        top, look = game.top, game.look
        where, moving = top.where(), top.moving
        glows, spots = top.lit()
        over: list[_Shown] = []
        for spot, corner in top.layout.spots.items():
            size = top.layout.size(spot)
            seen = zip(top.table[spot].cards, top.faces(spot), strict=True)
            cards = [_Shown(card, up, size) for card, up in seen]
            over += [each for each in cards if each.card in moving]
            resting = [each for each in cards if each.card not in moving]
            place = top.layout.box(corner, spot)
            if spot in spots:
                look.glow(sketch, place, spots[spot])
            if not resting and not self.bare(game, spot):
                look.spot(sketch, spot, place)
            showing = top.layout.lie(spot).showing
            _draw(sketch, look, resting[-showing:], where, glows)
        _draw(sketch, look, over, where, glows)


class _Shown(NamedTuple):
    card: Card
    up: bool
    size: Vec


def _draw(
    sketch: Sketch,
    look: CardLook,
    cards: list[_Shown],
    where: dict[Card, Vec],
    glows: dict[Card, Light],
) -> None:
    for number, (card, up, size) in enumerate(cards):
        at = where[card]
        box, covered = Box(at.x, at.y, size.x, size.y), False
        if number + 1 < len(cards):
            gap = where[cards[number + 1].card] - at
            covered = abs(gap.x) < size.x * 0.6 and 0 <= gap.y < size.y * 0.5
        if card in glows:
            look.glow(sketch, box, glows[card])
        if up:
            look.face(sketch, card, box, covered=covered)
        else:
            look.back(sketch, box, covered=covered)
