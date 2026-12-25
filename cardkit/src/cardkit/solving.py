"""Solving any described solitaire: :func:`solve` (no toolkit).

It plays by the solitaire's own rules, so it needs nothing written for a new one. It sees every
card, face down or not. It's for finding deals that can be won before a game is released
(:mod:`cardkit.prove`), not while it's played.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterator, Sequence

from arcadekit.searching import search
from cardkit.advice import turns_up
from cardkit.cards import ACE, Card
from cardkit.placing import Builds, OneByOne
from cardkit.runs import Goes, alternates
from cardkit.solitaire import TURN, Move, Solitaire, TurnStock
from cardkit.table import Table

Step = Move | TurnStock
MOST = 5000


def solve(game: Solitaire, table: Table, most: int = MOST) -> list[Step] | None:
    """Return moves that win ``game`` from ``table`` (``None``: none found in ``most`` looks)."""
    solver = Solver(game)
    return search(table, solver.after, solver.worth, game.won, key=solver.key, most=most)


class Solver:
    """What the search asks of a solitaire."""

    def __init__(self, game: Solitaire) -> None:
        """Get to know ``game``: which piles are home, and how cards build on the others."""
        self.game = game
        self.homes = {kind.name for kind in game.kinds if kind.home}
        self.stock = None if game.stock is None else game.stock.source
        self.waste = None if game.stock is None else game.stock.to
        builds = {
            kind.name: rule.goes
            for kind in game.kinds if not kind.home
            for rule in kind.rules if isinstance(rule, Builds)
        }  # fmt: skip
        self.building = set(builds)
        self.goes: Goes = next(iter(builds.values()), alternates)
        # With only room to move cards one by one, a run may have to be split to move at all.
        self.splits = any(isinstance(rule, OneByOne) for kind in game.kinds for rule in kind.rules)

    # ----- telling tables apart -----

    def key(self, table: Table) -> Hashable:
        """Return ``table`` without which of its columns or cells is which."""
        loose = [(spot.kind, pile.cards, pile.down) for spot, pile in table.piles.items()]
        return tuple(sorted(loose, key=_order))

    def worth(self, table: Table) -> int:
        """Return how far from won it looks: cards not home, face down, in the way, or unsorted."""
        total = 0
        tops = {pile.top for spot, pile in table.piles.items() if spot.kind in self.homes}
        for spot, pile in table.piles.items():
            if spot.kind in self.homes:
                continue
            cards = pile.cards
            if spot.kind not in self.building:
                total += 3 * len(cards)
                continue
            if not cards:
                total -= 3
                continue
            total += 3 * len(cards) + 5 * pile.down
            under = None
            for above, card in zip(range(len(cards) - 1, -1, -1), cards, strict=True):
                if card.rank == ACE or card._replace(rank=card.rank - 1) in tops:
                    total += 2 * above
                if under is not None and not self.goes(under, card):
                    total += 1
                under = card
        return total

    # ----- what can be done -----

    def after(self, table: Table) -> Iterator[tuple[Sequence[Step], Table]]:
        """Yield the moves worth trying from ``table``, and what each leads to."""
        tried = []
        for move in self._moves(table):
            if move.to.kind in self.homes and self._safe(table, table[move.source].cards[-1]):
                yield (move,), self._made(table, move)
                return
            tried.append(move)
        for move in tried:
            yield (move,), self._made(table, move)
        yield from self._turning(table)

    def _made(self, table: Table, move: Move) -> Table:
        return self.game.made(table, move.source, move.size, move.to)

    def _moves(self, table: Table) -> Iterator[Move]:
        """Yield each move but those as good as another, and those that only undo good order."""
        first = {kind.name: table.empty(kind.name)[:1] for kind in self.game.kinds}
        for move in self.game.moves(table):
            bare = not table[move.to] and move.to.kind not in self.homes
            if bare and [move.to] != first[move.to.kind]:
                continue  # any other empty one is the same
            if not self.splits and self._splits(table, move):
                continue
            yield move

    def _splits(self, table: Table, move: Move) -> bool:
        """Return whether it breaks a run for nothing: what it frees can't go home."""
        pile = table[move.source]
        left = len(pile) - move.size
        if move.to.kind in self.homes or not left or turns_up(table, move):
            return False
        freed = pile.cards[left - 1]
        if move.source == self.waste or not self.goes(freed, pile.cards[left]):
            return False
        return not self._goes_home(table, freed)

    def _goes_home(self, table: Table, card: Card) -> bool:
        homes = [spot for spot in table.piles if spot.kind in self.homes]
        return any(self.game.by_name[to.kind].takes(table, to, (card,)) for to in homes)

    def _safe(self, table: Table, card: Card) -> bool:
        """Return whether nothing left in play could need ``card`` to sit on."""
        if card.rank <= ACE + 1:
            return True
        return not any(
            other.rank == card.rank - 1 and self.goes(card, other)
            for spot, pile in table.piles.items() if spot.kind not in self.homes
            for other in pile.cards
        )  # fmt: skip

    def _turning(self, table: Table) -> Iterator[tuple[Sequence[Step], Table]]:
        """Yield each card the stock can show going somewhere, with the turns it takes."""
        if self.waste is None:
            return
        seen = {self._shown(table)}
        turns: tuple[Step, ...] = ()
        now = self.game.turned(table)
        while now is not None and self._shown(now) not in seen:
            seen.add(self._shown(now))
            turns = (*turns, TURN)
            card = now[self.waste].top
            if card is not None:
                for move in self._from_the_waste(now, card):
                    yield (*turns, move), self._made(now, move)
            now = self.game.turned(now)

    def _shown(self, table: Table) -> int:
        return 0 if self.waste is None else len(table[self.waste])

    def _from_the_waste(self, table: Table, card: Card) -> Iterator[Move]:
        if self.waste is None:
            return
        empty: set[str] = set()
        for to, pile in table.piles.items():
            if to.kind in empty or not self.game.by_name[to.kind].takes(table, to, (card,)):
                continue
            if not pile:
                empty.add(to.kind)
            yield Move(self.waste, 1, to)


def _order(pile: tuple[str, tuple[Card, ...], int]) -> tuple[str, int, tuple[object, ...]]:
    """Return what sorts piles alike whatever order they were in."""
    kind, cards, down = pile
    return (
        kind,
        down,
        tuple((card.rank, card.suit.value if card.suit else "", card.pack) for card in cards),
    )
