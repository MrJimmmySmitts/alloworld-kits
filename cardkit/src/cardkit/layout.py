"""Where a table's piles go, and how the cards in each lie (no toolkit).

Rows of seats say where each pile is, a word for each: its kind, or ``.`` for a gap. The cards are
made as big as fit, so the same rows do for a wide screen and an upright one::

    seated(
        ("stock waste . home home home home", "column " * 7),
        Box(2, 2, 96, 120),
        lies={"waste": Side(0.42, shown=3), "column": Fanned(up=0.3, down=0.14)},
    )

A pile of a kind with no way of lying given is :class:`Stacked`: only its top card shows.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from arcadekit.element import Element
from arcadekit.vector import Vec
from cardkit.fan import fan
from cardkit.piles import Pile
from cardkit.table import Spot, Table
from hudkit.place import Box

RATIO = 1.42
"""A card's height for its width, unless it's told."""


@dataclass(frozen=True)
class Stacked(Element):
    """Cards squarely on top of each other. Other ways of lying inherit from it."""

    @property
    def showing(self) -> int:
        """Return how many cards, from the top, can be seen at all (0: every one)."""
        return 1

    def corners(self, pile: Pile, at: Vec, card: Vec, bottom: float) -> list[Vec]:
        """Return each card's top left corner, from the bottom of the pile up.

        The pile is ``at`` its spot, a ``card`` is that wide and high, and none may go below
        ``bottom``.
        """
        del card, bottom
        return [at] * len(pile)

    def reach(self, pile: Pile, at: Vec, card: Vec, bottom: float) -> Box:
        """Return where a card dropped lands on the pile."""
        del pile, bottom
        return Box(at.x, at.y, card.x, card.y)


@dataclass(frozen=True)
class Fanned(Stacked):
    """Cards down the table, each showing some of itself (a share of its height) past the next."""

    up: float  # those face up
    down: float  # and those face down

    @property
    def showing(self) -> int:
        """Return that every card shows."""
        return 0

    def corners(self, pile: Pile, at: Vec, card: Vec, bottom: float) -> list[Vec]:
        """Return them, squeezed together if they'd go too far down."""
        room = bottom - at.y - card.y
        starts = fan(pile.down, len(pile.up), room, down_step=self.down * card.y,
                     up_step=self.up * card.y)  # fmt: skip
        return [Vec(at.x, at.y + start) for start in starts]

    def reach(self, pile: Pile, at: Vec, card: Vec, bottom: float) -> Box:
        """Return all of the pile, top to bottom."""
        corners = self.corners(pile, at, card, bottom)
        last = corners[-1].y if corners else at.y
        return Box(at.x, at.y, card.x, last - at.y + card.y)


@dataclass(frozen=True)
class Side(Stacked):
    """The last few cards side by side, each showing ``step`` of its width past the next."""

    step: float
    shown: int

    @property
    def showing(self) -> int:
        """Return how many are seen."""
        return self.shown

    def corners(self, pile: Pile, at: Vec, card: Vec, bottom: float) -> list[Vec]:
        """Return them, those before the last few all under the first of them."""
        del bottom
        hidden, step = max(len(pile) - self.shown, 0), self.step * card.x
        return [Vec(at.x + max(n - hidden, 0) * step, at.y) for n in range(len(pile))]


@dataclass(frozen=True)
class Spread(Stacked):
    """A hand fanned out, centred on its spot: across, or ``upright`` down a side of the table."""

    step: float  # how much of itself each shows past the next, of its width (or height)
    room: float  # how far it may reach, in the table's units: it's squeezed together to fit
    upright: bool = False

    @property
    def showing(self) -> int:
        """Return that every card shows."""
        return 0

    def corners(self, pile: Pile, at: Vec, card: Vec, bottom: float) -> list[Vec]:
        """Return them, as many on each side of the middle."""
        del bottom
        size = card.y if self.upright else card.x
        step = self.step * size
        starts = fan(0, len(pile), self.room - size, down_step=step, up_step=step)
        middle = starts[-1] / 2 if starts else 0.0
        way = Vec(0.0, 1.0) if self.upright else Vec(1.0, 0.0)
        return [at + way * (start - middle) for start in starts]


STACKED = Stacked()


@dataclass(frozen=True)
class Layout:
    """Each pile's top left corner, a card's width and height, and how each kind lies."""

    spots: dict[Spot, Vec]
    card: Vec
    bottom: float  # how far down cards may reach
    lies: Mapping[str, Stacked] = field(default_factory=dict)
    own: Mapping[Spot, Stacked] = field(default_factory=dict)  # spots unlike others of their kind
    sizes: Mapping[Spot, float] = field(default_factory=dict)  # and those of smaller cards

    def lie(self, spot: Spot) -> Stacked:
        """Return how the pile at ``spot`` lies."""
        return self.own.get(spot) or self.lies.get(spot.kind, STACKED)

    def size(self, spot: Spot) -> Vec:
        """Return a card's width and height at ``spot``."""
        return self.card * self.sizes.get(spot, 1.0)

    def box(self, at: Vec, spot: Spot | None = None) -> Box:
        """Return the card whose top left corner is ``at``, as big as they are at ``spot``."""
        size = self.card if spot is None else self.size(spot)
        return Box(at.x, at.y, size.x, size.y)

    def corners(self, table: Table, spot: Spot) -> list[Vec]:
        """Return the top left corner of each card in the pile at ``spot``, bottom up."""
        return self.lie(spot).corners(table[spot], self.spots[spot], self.size(spot), self.bottom)

    def reach(self, table: Table, spot: Spot) -> Box:
        """Return where a card dropped lands on the pile at ``spot``."""
        return self.lie(spot).reach(table[spot], self.spots[spot], self.size(spot), self.bottom)


def seated(
    rows: Sequence[str],
    area: Box,
    *,
    gap: Vec = Vec(1.0, 4.0),  # noqa: B008 - never changed
    widest: float = 0.0,
    ratio: float = RATIO,
    lies: Mapping[str, Stacked] | None = None,
) -> Layout:
    """Return the piles named in ``rows`` laid out in ``area``, ``gap`` apart across and down.

    A card is as wide as lets the longest row fit, but no wider than ``widest`` (if given); then
    the rows are centred. The last row's cards may reach the area's foot.
    """
    names = [row.split() for row in rows]
    longest = max(len(row) for row in names)
    pitch, left = (area.width + gap.x) / longest, area.x
    wide = pitch - gap.x
    if 0 < widest < wide:
        wide, pitch = widest, widest + gap.x
        left += (area.width - pitch * longest + pitch - wide) / 2
    card = Vec(wide, wide * ratio)
    spots: dict[Spot, Vec] = {}
    y = area.y
    for row in names:
        for n, kind in enumerate(row):
            if kind != ".":
                number = sum(spot.kind == kind for spot in spots)
                spots[Spot(kind, number)] = Vec(left + n * pitch, y)
        y = y + card.y + gap.y
    return Layout(spots, card, area.bottom, lies or {})
