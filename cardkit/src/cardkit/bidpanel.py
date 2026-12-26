"""The panel a bid's chosen from: :func:`bid_panel` (no toolkit).

Every bid of a game's :class:`~cardkit.bids.Ladder` is a button: a row for each number of tricks,
a column for each suit, and at the foot those to win none and a pass. One that can't be made now
is dimmed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from cardkit.bids import Bid, Ladder
from cardkit.cards import Card, Suit
from cardkit.look import draw_suit
from hudkit.buttons import Button
from hudkit.pieces import Page, Piece
from hudkit.place import Box, Place
from sketchkit.sketch import XY, Sketch

if TYPE_CHECKING:
    from cardkit.trickgame import TrickGame

GAP = 1.0
RIM = 1.6
TITLE = 1.9  # how much room its title has, of how tall words are


class SuitButton(Button["TrickGame"]):
    """A button with a suit's mark after its words (or only its words, if there's no suit)."""

    suit: Suit | None = None

    def draw(self, sketch: Sketch, box: Box, game: TrickGame) -> None:
        """Draw it, its suit in the suit's own colour while it can be pressed."""
        if self.suit is None:
            super().draw(sketch, box, game)
            return
        colours, live, words = sketch.colours, self.live(game), self.says(game)
        fill = colours.raised if live else self.dimmed(colours)
        sketch.box(*box.sides, fill=fill, radius=self._radius or 0.0,
                   line=colours.primary if live else colours.border)  # fmt: skip
        ink = game.look.ink(Card(1, self.suit), colours) if live else colours.muted
        x, y = box.centre
        aside = self._size * 0.75 if words else 0.0
        if words:
            sketch.text(x - aside, y, words, colour=colours.text if live else colours.muted,
                        bold=True, points=sketch.points(self._size))  # fmt: skip
        draw_suit(sketch, self.suit, XY(x + aside, y), self._size * 0.55, ink)


class BidButton(SuitButton):
    """One bid."""

    def __init__(self, bid: Bid, box: Box, **looks: Any) -> None:
        """Be ``bid``, in ``box`` on the panel."""
        words = str(bid.tricks) if bid.trumps.suit else f"{bid.tricks} NT"
        words = bid.name if bid.alone else words
        super().__init__(f"bid {bid.name}", Place.fixed(box), words, **looks)
        self.bid = bid
        self.suit = None if bid.alone else bid.trumps.suit

    def live(self, game: TrickGame) -> bool:
        """Return whether it may be bid now."""
        return game.may_bid(self.bid)

    def tapped(self, game: TrickGame) -> None:
        """Bid it."""
        game.bid(self.bid)


class PassButton(Button["TrickGame"]):
    """Bidding nothing."""

    def live(self, game: TrickGame) -> bool:
        """Return whether it may be done now."""
        return game.may_bid(None)

    def tapped(self, game: TrickGame) -> None:
        """Pass."""
        game.bid(None)


def panel_back(sketch: Sketch, box: Box, title: str, words: float) -> None:
    """Draw a panel to choose from, with its ``title``."""
    colours = sketch.colours
    sketch.box(*box.sides, fill=colours.surface, line=colours.primary, radius=1.6)
    sketch.text(box.centre.x, box.y + RIM + words * TITLE * 0.4, title, colour=colours.text,
                bold=True, points=sketch.points(words))  # fmt: skip


def inside(box: Box, words: float) -> Box:
    """Return the room in a panel under its title, from the panel's own top left corner."""
    top = RIM + words * TITLE
    return Box(RIM, top, box.width - 2 * RIM, box.height - top - RIM)


def bid_panel(ladder: Ladder, box: Box, **looks: Any) -> Page[TrickGame]:
    """Return the panel for ``ladder``, in ``box``: there while it's the player's turn to bid."""
    words = looks["size"]
    rows: dict[int, list[Bid]] = {}
    for bid in ladder.bids:
        if not bid.alone:
            rows.setdefault(bid.tricks, []).append(bid)
    alone = [bid for bid in ladder.bids if bid.alone]
    *lines, foot = inside(box, words).down(len(rows) + 1, GAP)
    buttons: list[Piece[TrickGame]] = [
        BidButton(bid, cell, **looks)
        for bids, line in zip(rows.values(), lines, strict=True)
        for bid, cell in zip(bids, line.across(len(bids), GAP), strict=True)
    ]
    *cells, last = foot.across(len(alone) + 1, GAP)
    buttons += [BidButton(bid, cell, **looks) for bid, cell in zip(alone, cells, strict=True)]
    buttons.append(PassButton("pass", Place.fixed(last), "Pass", **looks))

    def back(sketch: Sketch, at: Box, game: TrickGame) -> None:
        del game
        panel_back(sketch, at, "Your bid", words)

    return Page(
        [Piece("back", None, back), *buttons], key="bids", place=Place.fixed(box),
        shown=lambda game: game.may_bid(None),
    )  # fmt: skip
