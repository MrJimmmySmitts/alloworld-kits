"""Australian 500 for four players, described: what the tests play."""

from __future__ import annotations

from arcadekit.seats import Seats
from cardkit.bidding import Auction, Call
from cardkit.bids import Bid, Ladder, row
from cardkit.cards import Suit
from cardkit.dealing import Shares, mixed
from cardkit.packs import Pack, down_to
from cardkit.scoring import Scoring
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
SIX, SEVEN, EIGHT, NINE, TEN = (
    row(6 + more, ORDER, bowers=True, value=40 + 100 * more, step=20) for more in range(5)
)
MISERE = Bid("Misère", 0, Trumps(bowers=True), alone=True, value=250, after=7)
OPEN = Bid("Open Misère", 0, Trumps(bowers=True), alone=True, opens=True, value=500, after=7)
LADDER = Ladder((*SIX, *SEVEN, MISERE, *EIGHT, *NINE, *TEN[:3], OPEN, *TEN[3:]))
SCORING = Scoring(target=500, each=10, all_won=100)


def auction(number: int, first: int = 0) -> Auction:
    """Return deal ``number``, ready to be bid for."""
    return Auction(HANDS.deal(mixed(PACK.cards, number)).laid(), PAIRS, LADDER, first)


def likely(stage: Auction) -> list[Call]:
    """Return the lowest few calls, and any that's alone."""
    calls = stage.choices()
    return [*calls[:4], *(call for call in calls[4:] if call.bid is not None and call.bid.alone)]
