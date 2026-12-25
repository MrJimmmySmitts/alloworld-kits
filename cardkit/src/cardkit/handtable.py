"""One hand of several as a player sees it: a :class:`HandTable` (no toolkit).

It shows a :class:`~cardkit.stages.Stage` to whoever's at the foot of a
:class:`~cardkit.ring.Ring`: the cards they may see face up and in order, everyone else's face
down. Show it the next stage, and the cards glide to where they've gone.
"""

from __future__ import annotations

from collections.abc import Sequence

from arcadekit.core import steps
from arcadekit.seats import Seats
from arcadekit.vector import Vec
from cardkit.bidding import Exchange
from cardkit.cards import Card, Suit
from cardkit.dealing import mixed
from cardkit.laid import Laid
from cardkit.piles import Pile
from cardkit.ring import Ring
from cardkit.seeing import Secrets, in_order
from cardkit.stages import Stage
from cardkit.table import Spot, Table
from cardkit.tricks import Tricks
from cardkit.trumps import Trumps

GLIDE = steps(0.22)
DEALING = steps(0.5)
RAISED = 0.17  # how far up a card picked out goes, of its height
TUCKED = ("won", "down")  # piles nobody looks through, whoever may
SUITS = (Suit.SPADES, Suit.HEARTS, Suit.CLUBS, Suit.DIAMONDS)  # black and red by turns


def arranged(cards: Sequence[Card], trumps: Trumps) -> tuple[Card, ...]:
    """Return a hand in order to be read: the trumps first, then suit by suit, the highest first.

    The colours take turns, so two red suits aren't side by side.
    """
    lead = 0 if trumps.suit is None else SUITS.index(trumps.suit)
    places = {suit: (place - lead) % len(SUITS) for place, suit in enumerate(SUITS)}

    def place(card: Card) -> tuple[int, int, int]:
        suit = trumps.suit_of(card)
        return -1 if suit is None else places[suit], -trumps.rank(card), card.pack

    return tuple(sorted(cards, key=place))


class HandTable(Laid):
    """A stage, laid out for the player in seat ``me``."""

    def __init__(self, stage: Stage, seats: Seats, me: int, secrets: Secrets, ring: Ring) -> None:
        """Lay it out; :meth:`deal` to see it dealt."""
        super().__init__(ring.layout(seats, me))
        self.seats = seats
        self.me = me
        self.secrets = secrets
        self.ring = ring
        self.raised: frozenset[Card] = frozenset()  # cards picked out of the player's hand
        self.swept = False  # whether the last trick's been taken off the table
        self._order: dict[Card, int] = {}
        self._set(stage, swept=False)

    @property
    def table(self) -> Table:
        """Return where the cards are seen to lie now."""
        return self._table

    def faces(self, spot: Spot) -> list[bool]:
        """Return which cards at ``spot`` the player sees."""
        return self._faces.get(spot, [])

    @property
    def hand(self) -> tuple[Card, ...]:
        """Return the player's own cards, as they're seen from the left."""
        return self.table[Spot("hand", self.me)].cards

    # ----- what's shown -----

    def deal(self, stage: Stage, number: int) -> None:
        """Show a new hand being dealt, from the middle of the table."""
        cards = [card for pile in stage.table.piles.values() for card in pile.cards]
        # How a hand nobody sees lies says nothing: it's in an order of its own.
        order = mixed(sorted(cards, key=in_order), number)
        self._order = {card: place for place, card in enumerate(order)}
        self._set(stage, swept=False)
        middle = self.layout.spots[Spot("kitty")]
        self.glide(dict.fromkeys(cards, middle), DEALING)

    def show(self, stage: Stage, *, swept: bool = False) -> None:
        """Show ``stage``, the cards gliding there from where they're seen now.

        ``swept``: with the last trick, if it's done, taken by whoever won it.
        """
        before = self.where()
        self._set(stage, swept=swept)
        self.glide(before, GLIDE)

    def _set(self, stage: Stage, *, swept: bool) -> None:
        self.raised, self.swept = frozenset(), swept
        table = stage.swept if swept and isinstance(stage, Tricks) else stage.table
        view = self.secrets.view(table, self.me, stage.laid_open)
        trumps = _trumps(stage)
        hands: dict[Spot, Pile] = {}
        self._faces: dict[Spot, list[bool]] = {}
        for spot, pile in table.piles.items():
            seen = [card is not None for card in view[spot]]
            self._faces[spot] = [False] * len(pile) if spot.kind in TUCKED else seen
            if spot.kind == "hand":
                shut = sorted(pile.cards, key=lambda card: self._order.get(card, 0))
                hands[spot] = Pile(arranged(pile.cards, trumps) if all(seen) else tuple(shut))
        self._table = table.put(hands)
        self.layout = self.ring.layout(self.seats, self.me, stage.laid_open)

    # ----- the player's cards -----

    def resting(self) -> dict[Card, Vec]:
        """Return each card's top left corner once it's there, those picked out raised."""
        found = super().resting()
        for card in self.raised:
            found[card] -= Vec(0.0, self.layout.card.y * RAISED)
        return found

    def mine(self, at: Vec) -> Card | None:
        """Return which of the player's own cards is ``at`` a point (``None``: none is)."""
        where, spot = self.resting(), Spot("hand", self.me)
        for card in reversed(self.hand):
            if self.layout.box(where[card], spot).holds(at):
                return card
        return None

    def pick(self, card: Card) -> None:
        """Pick ``card`` out of the hand, or put it back."""
        before = self.where()
        self.raised ^= {card}
        self.glide(before)


def _trumps(stage: Stage) -> Trumps:
    """Return what a hand's put in order by: the trumps, once they're known."""
    if isinstance(stage, Tricks):
        return stage.trumps
    return stage.contract.bid.trumps if isinstance(stage, Exchange) else Trumps()
