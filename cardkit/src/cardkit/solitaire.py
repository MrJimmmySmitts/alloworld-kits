"""A solitaire, described: its :class:`Kind` of piles, how it's dealt, and its stock (no toolkit).

A :class:`Solitaire` is a value that says what the game is, and works out the rest: the deal,
what may move where, every move there is, and whether it's won. Klondike is::

    Solitaire(
        kinds=(
            Kind("stock", rules=(Closed(), Lifts(0))),
            Kind("waste", rules=(Closed(), Lifts(1))),
            homes(),
            Kind("column", 7, turns_up=True,
                 rules=(Builds(alternates), Starts(KING), LiftsRun(alternates))),
        ),
        dealt=Dealt("column", up=(1,) * 7, down=range(7)),
        stock=Stock(draw=1),
    )

A :class:`Round` is one being played: arcadekit's :class:`~arcadekit.turns.Turns`, so each move
can be taken back. A :class:`Move` and :data:`TURN` are its actions.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from arcadekit.actions import Action
from arcadekit.rules import Rules
from arcadekit.turns import Turns
from cardkit.cards import ACE, Card, Suit
from cardkit.dealing import shuffled
from cardkit.piles import Pile
from cardkit.placing import Builds, Lifts, OwnSuit, PileRule, Starts, Takes
from cardkit.runs import next_in_suit
from cardkit.table import Spot, Table

STOCK = Spot("stock")
WASTE = Spot("waste")


@dataclass(frozen=True)
class Kind:
    """A kind of pile: its name, how many there are, and the rules on them."""

    name: str
    count: int = 1
    rules: tuple[PileRule, ...] = ()
    home: bool = False  # the game's won with every card on these
    turns_up: bool = False  # a card face down turns up once it's on top

    @cached_property
    def asked(self) -> Rules[PileRule]:
        """Return its rules, to ask."""
        return Rules(self.rules)

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether all its rules let ``cards`` go at ``spot``."""
        return all(self.asked.ask(PileRule.takes, table, spot, cards))

    def most(self, table: Table, spot: Spot) -> int:
        """Return how many cards lift together off the pile at ``spot``."""
        showing = len(table[spot]) - table[spot].down
        return min(self.asked.ask(PileRule.most, table, spot), default=showing) if showing else 0


def homes(suits: tuple[Suit, ...] = tuple(Suit)) -> Kind:
    """Return the usual homes: a pile for each of ``suits`` in turn, built up from its ace."""
    rules = (Takes(1), OwnSuit(suits), Builds(next_in_suit), Starts(ACE), Lifts(1))
    return Kind("home", len(suits), rules, home=True)


@dataclass(frozen=True)
class Dealt:
    """How a deal lays the piles of ``kind`` out: what's left goes face down on the stock.

    Each pile, from the left, has ``down`` cards face down (none, unless it says) then ``up``
    face up. They're dealt a whole pile at a time, or ``across`` the piles a card at a time.
    """

    kind: str
    up: Sequence[int]
    down: Sequence[int] = ()
    across: bool = False

    def laid(self, cards: Sequence[Card]) -> tuple[list[Pile], Sequence[Card]]:
        """Return the piles ``cards`` make, and those left over."""
        downs = self.down or (0,) * len(self.up)
        wanted = [up + down for up, down in zip(self.up, downs, strict=True)]
        hands: list[list[Card]] = [[] for _ in wanted]
        turns = self._across(wanted) if self.across else self._whole(wanted)
        used = 0
        for card, pile in zip(cards, turns, strict=False):
            hands[pile].append(card)
            used += 1
        if used < sum(wanted):
            raise ValueError(f"{sum(wanted)} cards wanted, of {len(cards)}")
        piles = [Pile(tuple(hand), down) for hand, down in zip(hands, downs, strict=True)]
        return piles, cards[used:]

    @staticmethod
    def _whole(wanted: Sequence[int]) -> Iterator[int]:
        return (pile for pile, count in enumerate(wanted) for _ in range(count))

    @staticmethod
    def _across(wanted: Sequence[int]) -> Iterator[int]:
        return (
            pile
            for turn in range(max(wanted, default=0))
            for pile, count in enumerate(wanted)
            if turn < count
        )


@dataclass(frozen=True)
class Stock:
    """Cards to turn, ``draw`` at a time, and round again as often as the player likes."""

    draw: int = 1
    source: Spot = STOCK
    to: Spot = WASTE

    def turned(self, table: Table) -> Table | None:
        """Return ``table`` with the next turned, or once there are none, turned back over.

        ``None``: there's nothing to turn.
        """
        stock, waste = table[self.source], table[self.to]
        if stock:
            count = min(self.draw, len(stock))
            left = Pile(stock.cards[:-count], len(stock) - count)
            turned = waste.with_cards(stock.last(count)[::-1])
            return table.put({self.source: left, self.to: turned})
        if not waste:
            return None
        return table.put({self.source: Pile(waste.cards[::-1], len(waste)), self.to: Pile()})


@dataclass(frozen=True)
class Solitaire:
    """What a solitaire is: its piles in order, its deal, its stock, and how many packs."""

    kinds: tuple[Kind, ...]
    dealt: Dealt
    stock: Stock | None = None
    packs: int = 1

    @cached_property
    def by_name(self) -> dict[str, Kind]:
        """Return its kinds of pile, by name."""
        return {kind.name: kind for kind in self.kinds}

    # ----- the deal -----

    def deal(self, number: int) -> Table:
        """Return the table for deal ``number``: always the same one."""
        return self.lay(shuffled(number, self.packs))

    def lay(self, cards: Sequence[Card]) -> Table:
        """Return the table with ``cards`` laid out.

        Raises:
            ValueError: if there are too few, or some left over and no stock for them.
        """
        piles = {
            Spot(kind.name, number): Pile() for kind in self.kinds for number in range(kind.count)
        }
        laid, left = self.dealt.laid(cards)
        piles |= {Spot(self.dealt.kind, number): pile for number, pile in enumerate(laid)}
        if left:
            if self.stock is None:
                raise ValueError(f"{len(left)} cards left over, and no stock")
            piles[self.stock.source] = Pile(tuple(left), len(left))
        return Table(piles)

    # ----- moves -----

    def turned(self, table: Table) -> Table | None:
        """Return ``table`` with the stock turned (``None``: there's nothing to turn)."""
        return None if self.stock is None else self.stock.turned(table)

    def lifts(self, table: Table, spot: Spot) -> int:
        """Return how many cards can be picked up together from the top at ``spot``."""
        kind = self.by_name.get(spot.kind)
        return 0 if kind is None else kind.most(table, spot)

    def allows(self, table: Table, source: Spot, size: int, to: Spot) -> bool:
        """Return whether the top ``size`` cards at ``source`` may go to ``to``."""
        if source == to or to not in table.piles or not 1 <= size <= self.lifts(table, source):
            return False
        return self.by_name[to.kind].takes(table, to, table[source].last(size))

    def made(self, table: Table, source: Spot, size: int, to: Spot) -> Table:
        """Return ``table`` once they've gone, what they uncover face up if it turns."""
        left = table[source].without(size)
        if self.by_name[source.kind].turns_up:
            left = left.turned_up()
        return table.put({source: left, to: table[to].with_cards(table[source].last(size))})

    def moves(self, table: Table) -> list[Move]:
        """Return every move of cards there is (not turning the stock, nor pointless ones).

        Pointless: a whole pile to an empty one of its kind, or a card back from home (allowed,
        but only the player knows why they'd want it).
        """
        found = []
        for source, pile in table.piles.items():
            if self.by_name[source.kind].home:
                continue
            for size in range(1, self.lifts(table, source) + 1):
                cards = pile.last(size)
                for to, onto in table.piles.items():
                    if to == source or (to.kind == source.kind and not onto and size == len(pile)):
                        continue
                    if self.by_name[to.kind].takes(table, to, cards):
                        found.append(Move(source, size, to))
        return found

    # ----- the end -----

    def home(self, table: Table) -> int:
        """Return how many cards are home."""
        return sum(len(pile) for spot, pile in table.piles.items() if self.by_name[spot.kind].home)

    def won(self, table: Table) -> bool:
        """Return whether every card is home."""
        return self.home(table) == sum(len(pile) for pile in table.piles.values())


class Round(Turns[Table]):
    """A solitaire being played: the table now, and every one before it."""

    def __init__(self, solitaire: Solitaire, table: Table) -> None:
        """Play ``solitaire`` from ``table`` (:meth:`Solitaire.deal` makes one)."""
        super().__init__(table)
        self.solitaire = solitaire


@dataclass(frozen=True)
class Move(Action[Round, Any]):
    """The top ``size`` cards of one pile onto another."""

    source: Spot
    size: int
    to: Spot
    key: str = field(default="move", kw_only=True)
    name: str = field(default="Move", kw_only=True)

    def ready(self, by: Round) -> bool:
        """Return whether the rules allow it now."""
        return by.solitaire.allows(by.now, self.source, self.size, self.to)

    def land(self, by: Round) -> None:
        """Move them."""
        by.play(by.solitaire.made(by.now, self.source, self.size, self.to))


@dataclass(frozen=True, kw_only=True)
class TurnStock(Action[Round, Any]):
    """The next cards off the stock (or, once it's empty, the waste back into it)."""

    key: str = "turn"
    name: str = "Turn the stock"

    def ready(self, by: Round) -> bool:
        """Return whether there's anything to turn."""
        return by.solitaire.turned(by.now) is not None

    def land(self, by: Round) -> None:
        """Turn them."""
        turned = by.solitaire.turned(by.now)
        if turned is not None:
            by.play(turned)


TURN = TurnStock()
"""Turning the stock."""
