"""Australian 500 for four players, described: :data:`FIVE_HUNDRED` (no toolkit).

Partners sit opposite, with ten cards each and three in the kitty, from a pack of 43. The joker's
the top trump, then the right bower, the left bower, and the ace down. Without trumps the joker
still wins, but only goes on a trick once its player's out of the suit led, and whoever leads it
names a suit. These are the house's rules, where they differ from others':

- Nobody may bid either misère until the bidding's got to seven.
- If everyone passes it's dealt again, and the same player bids first.
- All ten tricks are worth 100 more, but not on a bid of ten.
- A match is won only by making a bid of your own, and lost 500 points down.
"""

from __future__ import annotations

from arcadekit.seats import Seats
from cardkit.bidding import Auction
from cardkit.bids import Bid, Ladder, row
from cardkit.cards import Suit
from cardkit.dealing import Shares, mixed
from cardkit.packs import Pack, down_to
from cardkit.scoring import Scoring
from cardkit.seeing import Secrets, Seen
from cardkit.trickgame import TrickRules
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


FIVE_HUNDRED = TrickRules(auction, PAIRS, SECRETS, LADDER, SCORING)
"""The whole game, for a :class:`~cardkit.trickgame.TrickGame`."""

HELP = (
    ("The game", (
        "Four players, in two pairs: you, and your partner across the table.",
        "Everyone's dealt ten cards, and three go in the middle: the kitty.",
        "Players bid how many of the ten tricks their side will win, and with which trumps.",
        "Whoever bids highest takes the kitty, puts any three cards down, and leads.",
        "Make your bid and you score it. Miss it and you lose as much.",
        "The first side to 500 wins, but only by making a bid of its own.",
        "A side that falls to 500 below nothing loses.",
    )),
    ("Bidding", (
        "Bids go up by suit, then by tricks: spades, clubs, diamonds, hearts, no trumps.",
        "Each bid must beat the last. Once you pass, you're out of the bidding.",
        "If everyone passes, the cards are dealt again.",
        "Misère: win no tricks at all, alone, while your partner sits out.",
        "Open misère: the same, with your cards face up for all to see.",
        "Nobody may bid either misère until someone has bid seven.",
        "Any bid of eight beats misère. Only 10 hearts and 10 no trumps beat open misère.",
    )),
    ("Trumps and the joker", (
        "Any trump beats any card that isn't one.",
        "The joker is the highest trump.",
        "Next is the jack of trumps, the right bower.",
        "Then the other jack of the same colour, the left bower: it counts as a trump.",
        "After those come the ace, king, queen, ten, and so on down.",
        "With no trumps, the joker still beats everything,",
        "but you may play it only when you have none of the suit that was led.",
        "Lead the joker without trumps, and you name the suit the others must follow.",
    )),
    ("Playing", (
        "Follow the suit that was led if you can. If you can't, play anything.",
        "The highest trump wins the trick, or the highest of the suit led if there's none.",
        "Whoever wins a trick leads the next.",
        "Tap a card to play it. There's no taking it back.",
        "With the kitty, tap three cards to raise them, then Put down.",
    )),
    ("Scoring", (
        "Six spades is worth 40. Each suit up adds 20, and each trick more adds 100.",
        "So six hearts is worth 100, seven spades 140, and ten no trumps 520.",
        "Misère is worth 250, and open misère 500.",
        "The other side scores 10 for each trick it wins, but nothing against a misère.",
        "Win all ten tricks and it's 100 more, unless ten is what you bid.",
        "A lost misère stops as soon as its bidder wins a trick.",
    )),
)  # fmt: skip
"""How it's played: each part's name, and a line for each thing to know."""
