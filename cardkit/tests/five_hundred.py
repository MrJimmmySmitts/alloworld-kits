"""Australian 500 for four players, described: what the tests play."""

from __future__ import annotations

from arcadekit.seats import Seats
from cardkit.bidding import Auction
from cardkit.bids import Bid, Ladder, row
from cardkit.cards import Suit
from cardkit.dealing import Shares, mixed
from cardkit.packs import Pack, down_to
from cardkit.seeing import Secrets, Seen
from cardkit.trumps import Trumps

PAIRS = Seats(4, sides=2)
PACK = Pack(reds=down_to(4), blacks=down_to(5), jokers=1)
HANDS = Shares(4, rounds=(3, 4, 3), aside=(1, 1, 1))
SECRETS = Secrets(
    {
        "hand": Seen.OWNER,
        "kitty": Seen.NOBODY,
        "down": Seen.OWNER,
        "trick": Seen.EVERYONE,
        "won": Seen.EVERYONE,
    }
)
ORDER = (Suit.SPADES, Suit.CLUBS, Suit.DIAMONDS, Suit.HEARTS, None)
SIX, SEVEN, EIGHT, NINE, TEN = (row(tricks, ORDER, bowers=True) for tricks in range(6, 11))
MISERE = Bid("Misère", 0, Trumps(bowers=True), alone=True, after=7)
OPEN = Bid("Open Misère", 0, Trumps(bowers=True), alone=True, opens=True, after=7)
LADDER = Ladder((*SIX, *SEVEN, MISERE, *EIGHT, *NINE, *TEN[:3], OPEN, *TEN[3:]))


def auction(number: int, first: int = 0) -> Auction:
    """Return deal ``number``, ready to be bid for."""
    return Auction(HANDS.deal(mixed(PACK.cards, number)).laid(), PAIRS, LADDER, first)
