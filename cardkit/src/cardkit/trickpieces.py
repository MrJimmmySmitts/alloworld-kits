"""What's on a trick-taking game's table: :func:`usual` (no toolkit).

The cards, each player's name with what they've bid or won, the scores, and what's chosen from
over the middle: a bid, a suit for the joker, or going on to the next hand.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from arcadekit.core import Phase
from cardkit.bidding import Exchange
from cardkit.bidpanel import GAP, SuitButton, bid_panel, inside, panel_back
from cardkit.cards import Card, Suit
from cardkit.look import draw_suit
from cardkit.pieces import Cards
from cardkit.ring import FOOT, HEAD
from cardkit.table import Spot
from cardkit.tricks import Tricks
from hudkit.buttons import Button
from hudkit.pieces import Page, Piece
from hudkit.place import Box, Place
from sketchkit.sketch import XY, Sketch

if TYPE_CHECKING:
    from cardkit.trickgame import TrickGame

BUTTON_ROUND = 1.6
LETTER = 0.6  # at most how wide one is, for its height


class RingCards(Cards["TrickGame"]):
    """Every card on the table; an empty place isn't drawn."""

    def bare(self, game: TrickGame, spot: Spot) -> bool:
        """Return that it's never drawn."""
        del game, spot
        return True


class Shown(Piece["TrickGame"]):
    """Something only to be read: it lets the pointer through."""

    def takes(self, game: TrickGame) -> bool:
        """Return that it does."""
        del game
        return False


class Name(Shown):
    """A player's name, lit when it's their turn, over what they've bid or won."""

    def __init__(self, seat: int) -> None:
        """Be the name of ``seat``."""
        super().__init__(f"name {seat}", None)
        self.seat = seat

    def says(self, game: TrickGame) -> str:
        """Return what's under the name."""
        stage = game.stage
        if isinstance(stage, Tricks):
            if self.seat in stage.out:
                return "Sitting out"
            trick = stage.trick
            if trick.named is not None and trick.plays[0][0] == self.seat:
                return f"Joker as {trick.named.value}"
            done = stage.tricks if stage.full else stage.tricks[:-1]
            return _tricks(sum(trick.winner(stage.trumps) == self.seat for trick in done))
        if isinstance(stage, Exchange):
            return "Taking the kitty" if stage.turn == self.seat else ""
        return game.called(self.seat)

    def draw(self, sketch: Sketch, box: Box, game: TrickGame) -> None:
        """Write it, on a band of its own if it's their turn."""
        del box
        ring, words, colours = game.ring, game.ring.words, sketch.colours
        side = ring.side_of(self.seat, game.rules.seats, game.me)
        at, name, under = ring.names[side], game.rules.names[self.seat], self.says(game)
        told = told_player(game) if self.seat == game.me else ""
        if told:
            name, under = told, ""
        elif under and side in {FOOT, HEAD}:  # (their cards are just below)
            name, under = f"{name}: {under}", ""
        turn = game.stage.turn == self.seat and game.result is None
        if turn:
            wide = words * (len(name) * 0.54 + 2.0)
            sketch.box(at.x - wide / 2, at.y - words * 0.85, wide, words * 1.7,
                       fill=colours.primary, radius=words * 0.85)  # fmt: skip
        ink = colours.on_primary if turn else colours.text
        sketch.text(at.x, at.y, name, colour=ink, bold=True, points=sketch.points(words))
        if under:
            sketch.text(at.x, at.y + words * 1.55, under, colour=colours.text,
                        points=sketch.points(words * 0.9))  # fmt: skip


def _tricks(count: int) -> str:
    return "1 trick" if count == 1 else f"{count} tricks"


def told_player(game: TrickGame) -> str:
    """Return what to tell the player, in place of their name (``""``: nothing)."""
    if game.note:
        return game.note
    if game.putting:
        return f"Tap {game.putting} cards to put down"
    if game.naming is not None:
        return "Name the suit to follow"
    return "Your turn" if game.my_turn and isinstance(game.stage, Tricks) else ""


class Board(Shown):
    """Each side's points, and what's been bid."""

    def draw(self, sketch: Sketch, box: Box, game: TrickGame) -> None:
        """Write them across the top, the player's side first."""
        del box
        seats, words, colours = game.rules.seats, game.ring.words, sketch.colours
        mine, area = seats.side(game.me), game.ring.board
        sides = sorted(seats.each_side, key=lambda side: side != mine)
        for cell, side in zip(area.across(len(sides)), sides, strict=True):
            x, y = cell.centre.x, area.y + words * 0.8
            named = _side(game, side)
            size = min(words * 0.9, cell.width * 0.94 / (len(named) * LETTER))
            sketch.text(x, y, named, colour=colours.muted, points=sketch.points(size))
            sketch.text(x, y + words * 1.6, str(game.match.scores[side]), colour=colours.text,
                        bold=True, points=sketch.points(words * 1.4))  # fmt: skip


class Bidden(Shown):
    """What's being played for, and by whom, once it's settled."""

    def draw(self, sketch: Sketch, box: Box, game: TrickGame) -> None:
        """Write it, with its suit's mark."""
        del box
        contract, words = game.contract, game.ring.words
        if contract is None:
            return
        colours, at = sketch.colours, game.ring.bidden
        name, suit = game.rules.names[contract.seat], contract.bid.trumps.suit
        said = f"{name}: {contract.bid.name}"
        sketch.text(at.x, at.y, said, colour=colours.text, bold=True, points=sketch.points(words))
        if suit is not None:
            side = XY(at.x + words * (len(said) * 0.29 + 1.0), at.y)
            draw_suit(sketch, suit, side, words * 0.6, game.look.ink(Card(1, suit), colours))


def _side(game: TrickGame, side: int) -> str:
    """Return who's on ``side``, the player first."""
    order = game.rules.seats.round(game.me)
    return " & ".join(game.rules.names[seat] for seat in order
                      if game.rules.seats.side(seat) == side)  # fmt: skip


def _naming(game: TrickGame, box: Box, **looks: Any) -> Page[TrickGame]:
    """Return the panel a joker's suit is named on."""
    high = game.ring.words * 7
    small = Box(box.x + box.width * 0.1, box.centre_y - high / 2, box.width * 0.8, high)
    cells = inside(small, game.ring.words).across(len(Suit), GAP)
    buttons: list[Piece[TrickGame]] = []
    for suit, cell in zip(Suit, cells, strict=True):
        button = SuitButton(suit.value, Place.fixed(cell), "", _names(suit), **looks)
        button.suit = suit
        buttons.append(button)

    def back(sketch: Sketch, at: Box, shown: TrickGame) -> None:
        panel_back(sketch, at, "The joker is", shown.ring.words)

    return Page([Piece("back", None, back), *buttons], key="naming", place=Place.fixed(small),
                shown=lambda shown: shown.naming is not None)  # fmt: skip


def _names(suit: Suit) -> Any:
    return lambda game: game.name(suit)


class Outcome(Piece["TrickGame"]):
    """How the hand went, and how the match stands."""

    def draw(self, sketch: Sketch, box: Box, game: TrickGame) -> None:
        """Write it: the bid, then a line for each side."""
        result, words, colours = game.result, game.ring.words, sketch.colours
        if result is None:
            return
        title = "Hand over" if not game.over else "You win the match" if game.won else "Match lost"
        panel_back(sketch, box, title, words)
        room = inside(box, words)
        bidder, bid = game.rules.names[result.contract.seat], result.contract.bid
        lines = [(f"{bidder} bid {bid.name} and {'made' if result.made else 'missed'} it", True)]
        mine = game.rules.seats.side(game.me)
        for side in sorted(game.rules.seats.each_side, key=lambda side: side != mine):
            won, points = _tricks(result.won[side]), result.points[side]
            now = game.match.scores[side]
            lines.append((f"{_side(game, side)}: {won}, {points:+}, now {now}", False))
        pitch = words * 2.1
        for n, (line, bold) in enumerate(lines):
            y = box.y + room.y + words * 0.9 + pitch * n
            sketch.text(box.centre.x, y, line, colour=colours.text, bold=bold,
                        points=sketch.points(words * 0.92))  # fmt: skip
        if game.over and game.onward:
            y = box.bottom - words * 1.8
            sketch.text(box.centre.x, y, game.onward, colour=colours.primary, bold=True,
                        points=sketch.points(words))  # fmt: skip


def usual(game: TrickGame) -> list[Piece[Any]]:
    """Return all of them, from the cloth up."""
    ring, words = game.ring, game.ring.words
    looks: dict[str, Any] = {"size": words, "radius": BUTTON_ROUND, "dims": game.look.cloth}
    panel = ring.panel
    onward = Box(panel.centre.x - 14, panel.bottom - words * 3 - 1.6, 28, words * 3)
    return [
        Piece[Any]("cloth", None, _cloth),
        Board("board", None),
        Bidden("bidden", None),
        RingCards("cards"),
        *(Name(seat) for seat in game.rules.seats.all),
        PutButton("put down", Place.fixed(ring.button), "Put down", lambda now: now.put_down(),
                  shown=lambda now: now.putting > 0, **looks),
        bid_panel(game.rules.ladder, panel, **looks),
        _naming(game, panel, **looks),
        Outcome("outcome", Place.fixed(panel), shown=lambda now: now.result is not None),
        NextButton("next", Place.fixed(onward), "Next hand", lambda now: now.next_hand(),
                   shown=lambda now: now.result is not None and now.phase is Phase.PLAYING,
                   **looks),
    ]  # fmt: skip


class PutButton(Button["TrickGame"]):
    """Puts down the cards picked out."""

    def live(self, game: TrickGame) -> bool:
        """Return whether there are enough."""
        return len(game.top.raised) == game.putting

    def strong(self, game: TrickGame) -> bool:
        """Return that it's what to do next."""
        del game
        return True


class NextButton(Button["TrickGame"]):
    """Goes on to the next hand."""

    def strong(self, game: TrickGame) -> bool:
        """Return that it's what to do next."""
        del game
        return True


def _cloth(sketch: Sketch, box: Box, game: TrickGame) -> None:
    colours = sketch.colours
    sketch.box(*box.sides, fill=game.look.cloth(colours), line=colours.border, radius=1.5)
