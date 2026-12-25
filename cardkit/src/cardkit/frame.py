"""The shape of a card table: a :class:`Frame`, wide for a computer or upright for a phone.

It says how big the table is, where the cards go on it, and where its buttons are: down the side
of :data:`WIDE`, and along the foot of :data:`UPRIGHT`, in a thumb's reach. Any solitaire's rows
of seats do for either.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property

from arcadekit.vector import Vec
from cardkit.layout import Fanned, Layout, Side, Stacked, seated
from hudkit.place import Box

LIES: Mapping[str, Stacked] = {"waste": Side(0.42, shown=3), "column": Fanned(up=0.3, down=0.14)}
"""How the piles usually lie: the waste's last three side by side, and columns down the table."""


@dataclass(frozen=True)
class Frame:
    """A table's size, and where everything but the cards themselves goes."""

    width: float
    height: float
    cards: Box
    bar: Box  # the buttons, all of them if they're across, or the first if they're down the side
    across: bool
    button_gap: float
    words: float  # how tall the buttons' words are, and the caption's
    caption: Vec  # where the deal's number is written
    banner_at: float  # how far down the screen's notes sit
    gap: Vec  # between the cards, across and down
    widest: float = 15.6  # a card's width, at most

    @cached_property
    def whole(self) -> Box:
        """Return the whole table."""
        return Box(0.0, 0.0, self.width, self.height)

    def buttons(self, count: int) -> tuple[Box, ...]:
        """Return where each of ``count`` buttons goes."""
        if self.across:
            return self.bar.across(count, self.button_gap)
        x, y, wide, high = self.bar.sides
        pitch = high + self.button_gap
        return tuple(Box(x, y + n * pitch, wide, high) for n in range(count))

    def seated(
        self, rows: Sequence[str], lies: Mapping[str, Stacked], widest: float | None = None
    ) -> Layout:
        """Return the piles named in ``rows`` laid out where the cards go.

        ``widest`` is a card's width at most, for a solitaire whose columns grow long and need
        smaller cards than the frame's.
        """
        most = self.widest if widest is None else min(widest, self.widest)
        return seated(rows, self.cards, gap=self.gap, widest=most, lies=lies)


WIDE = Frame(
    176.0, 96.0, cards=Box(0.0, 2.0, 148.0, 92.0),
    bar=Box(150.0, 26.0, 24.0, 8.5), across=False, button_gap=2.5, words=2.9,
    caption=Vec(162.0, 8.0), banner_at=96.0 * 0.9, gap=Vec(2.6, 3.5),
)  # fmt: skip
UPRIGHT = Frame(
    100.0, 150.0, cards=Box(2.0, 2.0, 96.0, 129.0),
    bar=Box(2.0, 137.0, 96.0, 11.0), across=True, button_gap=1.5, words=3.3,
    caption=Vec(50.0, 134.0), banner_at=150.0 * 0.8, gap=Vec(1.0, 4.0),
)  # fmt: skip
