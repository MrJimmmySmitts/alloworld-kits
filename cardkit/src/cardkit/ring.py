"""The shape of a table with players round it: a :class:`Ring`, wide or upright (no toolkit).

The player whose screen it is sits at the foot, their cards big enough to read and to tap. The rest
go round clockwise: left, head and right for four, left and right for three, the head for two. In
the middle is the trick, each card on the side of whoever played it. It says where everything else
goes too: names, the scores, the buttons and any panel.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from arcadekit.seats import Seats
from arcadekit.vector import Vec
from cardkit.layout import RATIO, Layout, Spread
from cardkit.table import Spot
from hudkit.place import Box

FOOT, LEFT, HEAD, RIGHT = range(4)
SITTING = {2: (FOOT, HEAD), 3: (FOOT, LEFT, RIGHT), 4: (FOOT, LEFT, HEAD, RIGHT)}
"""Where each player sits, by how many there are: the one at the foot first, then clockwise."""
OPEN = 0.46  # how much of each card shows in a hand that's to be read
SHUT = 0.24  # and in one that's face down


@dataclass(frozen=True)
class Ring:
    """A table's size, and the middle of everything on it (sides: foot, left, head, right)."""

    width: float
    height: float
    card: float  # how wide the player's own cards are, and the trick's
    small: float  # how big everyone else's are, of that
    hands: tuple[Vec, Vec, Vec, Vec]
    reach: float  # how far the player's own hand may spread
    side: float  # and one down the side
    names: tuple[Vec, Vec, Vec, Vec]
    taken: tuple[Vec, Vec, Vec, Vec]  # the tricks each side has won
    middle: Vec
    apart: Vec  # how far a trick's cards are from the middle, across and down
    panel: Box  # what's chosen from, over the middle: a bid, a suit, the next hand
    board: Box  # the scores
    bidden: Vec  # what's been bid
    button: Box
    words: float  # how tall most words are

    @property
    def whole(self) -> Box:
        """Return the whole table."""
        return Box(0.0, 0.0, self.width, self.height)

    def side_of(self, seat: int, seats: Seats, me: int) -> int:
        """Return which side of the table ``seat`` is on, with ``me`` at the foot.

        Raises:
            ValueError: if there's no way to sit so many.
        """
        if seats.count not in SITTING:
            raise ValueError(f"{seats.count} players don't fit round the table")
        return SITTING[seats.count][(seat - me) % seats.count]

    def layout(self, seats: Seats, me: int, laid_open: Collection[Spot] = ()) -> Layout:
        """Return where every pile goes, ``me`` at the foot; hands ``laid_open`` spread wide."""
        full = Vec(self.card, self.card * RATIO)
        spots: dict[Spot, Vec] = {}
        sizes: dict[Spot, float] = {}
        own: dict[Spot, Spread] = {}

        def put(spot: Spot, middle: Vec, size: float) -> None:
            spots[spot] = middle - full * (size / 2)
            sizes[spot] = size

        put(Spot("kitty"), self.middle, 1.0)
        order = seats.round(me)
        for seat in order:
            near = next(other for other in order if seats.side(other) == seats.side(seat))
            taken = self.taken[self.side_of(near, seats, me)]
            put(Spot("won", seats.side(seat)), taken, self.small)
            put(Spot("down", seat), taken, self.small)
        for seat in order:
            place, hand = self.side_of(seat, seats, me), Spot("hand", seat)
            put(hand, self.hands[place], 1.0 if seat == me else self.small)
            step = 0.58 if seat == me else OPEN if hand in laid_open else SHUT
            upright = place in {LEFT, RIGHT}
            own[hand] = Spread(step, self.side if upright else self.reach, upright)
        for seat in order:  # (last, so a card on its way there goes over the hands)
            place = self.side_of(seat, seats, me)
            across = {LEFT: -self.apart.x, RIGHT: self.apart.x}.get(place, 0.0)
            down = {HEAD: -self.apart.y, FOOT: self.apart.y}.get(place, 0.0)
            put(Spot("trick", seat), self.middle + Vec(across, down), 1.0)
        return Layout(spots, full, self.height, own=own, sizes=sizes)


RING_WIDE = Ring(
    176.0, 96.0, card=14.0, small=0.6, reach=112.0, side=68.0, words=3.0,
    hands=(Vec(88, 83.5), Vec(8, 50), Vec(88, 15), Vec(168, 50)),
    names=(Vec(88, 67.5), Vec(15, 11), Vec(88, 5), Vec(161, 11)),
    taken=(Vec(22, 86), Vec(26, 50), Vec(120, 15), Vec(150, 50)),
    middle=Vec(88, 43), apart=Vec(16, 10.3),
    panel=Box(48, 23, 80, 41), board=Box(26, 1.5, 44, 10), bidden=Vec(134, 5),
    button=Box(148, 80, 26, 9),
)  # fmt: skip
RING_UPRIGHT = Ring(
    100.0, 150.0, card=16.0, small=0.56, reach=97.0, side=68.0, words=3.5,
    hands=(Vec(50, 131), Vec(6.5, 65), Vec(50, 27), Vec(93.5, 65)),
    names=(Vec(50, 111.5), Vec(14, 26), Vec(50, 17), Vec(86, 26)),
    taken=(Vec(7, 106), Vec(20, 60), Vec(72, 27), Vec(80, 60)),
    middle=Vec(50, 68), apart=Vec(17, 12),
    panel=Box(12.5, 37, 75, 67), board=Box(2, 1.5, 96, 10), bidden=Vec(50, 146.3),
    button=Box(64, 98, 34, 9),
)  # fmt: skip
