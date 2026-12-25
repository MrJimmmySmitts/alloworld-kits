"""What's worth doing in a solitaire: a hint, where a tapped card goes, and the end in sight.

What makes a move worth making is described, as the piles are: each :class:`Tip` says what it
thinks of a move, and the best any thinks is its worth. ``Advice()`` does for a game of columns and
a stock; one with cells is ``Advice((*USUAL, *CELLS))``.

Advice sees only what the player does (a card face down is never looked at), so a hint is a
useful move, not a promise that it's the winning one.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.rules import Rule, Rules
from cardkit.runs import Goes, alternates
from cardkit.solitaire import TURN, Move, Solitaire, TurnStock
from cardkit.table import Spot, Table


class Tip(Rule):
    """Something that makes a move worth making."""

    __slots__ = ()

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return how useful ``move`` looks (0: it gets the player nowhere, for all it knows)."""
        del game, table, move
        return 0


@dataclass(frozen=True, slots=True)
class Homeward(Tip):
    """A card goes home, better still if it turns one up."""

    points: int = 80
    turning: int = 90

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return its points, if that's where it goes."""
        if not game.by_name[move.to.kind].home:
            return 0
        return self.turning if turns_up(table, move) else self.points


@dataclass(frozen=True, slots=True)
class TurnsUp(Tip):
    """It turns a card up, the deepest pile first."""

    points: int = 70

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return its points, and one for each card still face down there."""
        del game
        return self.points + min(table[move.source].down, 9) if turns_up(table, move) else 0


@dataclass(frozen=True, slots=True)
class OffTheWaste(Tip):
    """A turned card comes into play."""

    points: int = 50

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return its points, if that's where it's from."""
        del table
        return self.points if game.stock is not None and move.source == game.stock.to else 0


@dataclass(frozen=True, slots=True)
class Joins(Tip):
    """Cards go onto others, from where they weren't already on one they go on.

    It's worth more if it empties a pile, or frees a card that isn't the next one up anyway.
    """

    points: int = 45
    shuffling: int = 30
    goes: Goes = alternates

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return its points, if they join a pile."""
        del game
        pile = table[move.source]
        left = len(pile) - move.size
        if not table[move.to]:
            return 0
        if left > pile.down and self.goes(pile.cards[left - 1], pile.cards[left]):
            return 0
        same = left and pile.cards[left - 1].rank == pile.cards[left].rank + 1
        return self.shuffling if same else self.points


@dataclass(frozen=True, slots=True)
class OutOf(Tip):
    """A card leaves a pile of ``kind`` (a cell, say), better still for one with cards."""

    kind: str
    points: int = 60
    alone: int = 20

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return its points, if that's where it's from."""
        del game
        if move.source.kind != self.kind or move.to.kind == self.kind:
            return 0
        return self.points if table[move.to] else self.alone


@dataclass(frozen=True, slots=True)
class Fills(Tip):
    """Cards go to an empty pile of ``kind``: something to do when there's nothing better."""

    kind: str
    points: int

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return its points, if that's where they go."""
        del game
        return self.points if move.to.kind == self.kind and not table[move.to] else 0


USUAL: tuple[Tip, ...] = (Homeward(), TurnsUp(), OffTheWaste(), Joins())
CELLS: tuple[Tip, ...] = (OutOf("cell"), Fills("column", 15), Fills("cell", 10))


def turns_up(table: Table, move: Move) -> bool:
    """Return whether ``move`` leaves a card face down on top, to be turned up."""
    pile = table[move.source]
    return 0 < pile.down == len(pile) - move.size


@dataclass(frozen=True)
class Advice:
    """How to play: the ``tips`` on moves, and which ``places`` a tapped card goes to first."""

    tips: tuple[Tip, ...] = USUAL
    places: tuple[str, ...] = ("home", "column", "cell")

    def worth(self, game: Solitaire, table: Table, move: Move) -> int:
        """Return how useful ``move`` looks: the most any tip thinks of it."""
        return max(Rules(self.tips).ask(Tip.worth, game, table, move), default=0)

    def hint(self, game: Solitaire, table: Table) -> Move | TurnStock | None:
        """Return a move worth making, or turning the stock if that leads to one (or ``None``)."""
        best, most = None, 0
        for move in game.moves(table):
            worth = self.worth(game, table, move)
            if worth > most:
                best, most = move, worth
        if best is not None:
            return best
        return TURN if _in_the_stock(game, table) else None

    def best_place(self, game: Solitaire, table: Table, source: Spot, size: int) -> Move | None:
        """Return where ``size`` cards tapped at ``source`` go (``None``: nowhere).

        Cards that can't all go aren't split. Of piles of a kind, one with cards comes before
        an empty one, and a whole pile isn't moved to an empty one of its kind.
        """
        whole = size == len(table[source])
        found = []
        for to, onto in table.piles.items():
            if to.kind not in self.places or (to.kind == source.kind and whole and not onto):
                continue
            if game.allows(table, source, size, to):
                found.append((self.places.index(to.kind), not onto, Move(source, size, to)))
        return min(found, key=lambda each: each[:2])[2] if found else None


def stuck(game: Solitaire, table: Table) -> bool:
    """Return whether no card can move, now or by turning the stock (a card home aside)."""
    return not game.moves(table) and not _in_the_stock(game, table)


def ending(game: Solitaire, table: Table) -> list[Move | TurnStock] | None:
    """Return the moves that take every card home from here, one after another, or ``None``.

    Only once nothing's face down but the stock, and only by moves home and turning the stock:
    when it can be done, the rest of the game is no more than tidying up.
    """
    stock = None if game.stock is None else game.stock.source
    if any(pile.down for spot, pile in table.piles.items() if spot != stock):
        return None
    moves: list[Move | TurnStock] = []
    turns = 0
    while not game.won(table):
        move = _homeward(game, table)
        if move is not None:
            moves.append(move)
            table, turns = game.made(table, move.source, move.size, move.to), 0
            continue
        turned = game.turned(table)
        turns += 1
        if turned is None or game.stock is None:
            return None
        if turns > len(table[game.stock.source]) + len(table[game.stock.to]) + 2:
            return None  # (it's been right round)
        moves.append(TURN)
        table = turned
    return moves


def _homeward(game: Solitaire, table: Table) -> Move | None:
    """Return a move that takes a card home (``None``: none can go now)."""
    homes = [spot for spot in table.piles if game.by_name[spot.kind].home]
    for source in table.piles:
        if source in homes or not table[source]:
            continue
        for home in homes:
            if game.allows(table, source, 1, home):
                return Move(source, 1, home)
    return None


def _in_the_stock(game: Solitaire, table: Table) -> bool:
    """Return whether turning the stock, right round if need be, shows a card that can move."""
    seen: set[Table] = set()
    now = game.turned(table)
    while now is not None and now not in seen and game.stock is not None:
        seen.add(now)
        if any(move.source == game.stock.to for move in game.moves(now)):
            return True
        now = game.turned(now)
    return False
