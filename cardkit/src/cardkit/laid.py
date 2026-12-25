"""Cards laid out on a screen, whatever's being played: :class:`Laid` (no toolkit).

It knows where each card is seen, which are face up, which are gliding to where they've gone and
which are lit. A move's made at once; only what's seen takes a moment to catch up. What inherits
from it says what's on the table: a solitaire's :class:`~cardkit.tabletop.Tabletop`, or one hand
of several, :class:`~cardkit.handtable.HandTable`.

Call :meth:`Laid.step` once a step. :attr:`Laid.changes` counts everything that changes how it
looks.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import NamedTuple

from arcadekit.core import steps
from arcadekit.effects import Effect, Effects
from arcadekit.element import Element
from arcadekit.glides import Glide, gliding
from arcadekit.vector import Vec
from cardkit.cards import Card
from cardkit.layout import Layout
from cardkit.table import Spot, Table

GLIDE = steps(0.14)
NEAR = 0.01  # units: a card that's moved less hasn't


class Light(Enum):
    """Why cards are lit, the later over the earlier."""

    REFUSED = "refused"  # they can't go there, or anywhere
    HINT = "hint"  # a move worth making


@dataclass
class Glow(Effect):
    """Light on ``cards``, and on empty ``spots``, for a moment."""

    why: Light
    cards: tuple[Card, ...] = ()
    spots: tuple[Spot, ...] = ()

    @property
    def key(self) -> Hashable:
        """Return why: there's one light of each sort."""
        return self.why


class Found(NamedTuple):
    """What's at a point: the pile, how many of its cards from there up, and that card's corner."""

    spot: Spot
    size: int  # 0: the pile's empty
    corner: Vec


class Laid(Element):
    """Cards on a layout, some of them moving or lit."""

    def __init__(self, layout: Layout) -> None:
        """Lay them out."""
        self.layout = layout
        self.effects: Effects[Hashable] = Effects()
        self.changes = 0

    @property
    @abstractmethod
    def table(self) -> Table:
        """Return where the cards lie now."""

    def faces(self, spot: Spot) -> list[bool]:
        """Return which cards at ``spot`` are seen face up, from the bottom."""
        pile = self.table[spot]
        return [number >= pile.down for number in range(len(pile))]

    # ----- light -----

    def light(self, glow: Glow) -> None:
        """Light what ``glow`` says, in place of any other of its sort."""
        self.effects.replace(glow)
        self.changes += 1

    def dim(self, *only: Light) -> None:
        """Put every light out (or ``only`` these)."""
        for why in only or Light:
            self.effects.end(why)

    def lit(self) -> tuple[dict[Card, Light], dict[Spot, Light]]:
        """Return the cards lit now, and the empty spots, each with why."""
        cards: dict[Card, Light] = {}
        spots: dict[Spot, Light] = {}
        for why in Light:
            glow = self.effects.get(why)
            if isinstance(glow, Glow):
                cards |= dict.fromkeys(glow.cards, why)
                spots |= dict.fromkeys(glow.spots, why)
        return cards, spots

    # ----- time -----

    def step(self) -> None:
        """Let the glides land and the lights fade."""
        before = self._seen()
        self.effects.tick()
        self.changes += before - self._seen()

    def _seen(self) -> int:
        """Return how many effects can be seen."""
        return sum(1 for _ in self.effects.left)

    @property
    def moving(self) -> set[Card]:
        """Return the cards on their way, which go over the rest."""
        return self.gliding

    @property
    def gliding(self) -> set[Card]:
        """Return the cards still on their way."""
        glides = map(self.effects.get, self.effects.left)
        return {glide.thing for glide in glides if isinstance(glide, Glide)}  # type: ignore[misc]  # (only cards glide here)

    def land(self) -> None:
        """Have every glide over at once."""
        for card in self.gliding:
            self.effects.end(gliding(card))

    def glide(self, before: Mapping[Card, Vec], long: int = GLIDE) -> None:
        """Set every card that isn't where it was ``before`` gliding there, for ``long`` steps."""
        self.land()
        for card, now in self.where().items():
            if card in before and (now - before[card]).length > NEAR:
                self.effects.replace(Glide(long, card, before[card]))
        self.changes += 1

    # ----- where the cards are -----

    def where(self) -> dict[Card, Vec]:
        """Return each card's top left corner, as it's seen now: at rest, or gliding."""
        found = self.resting()
        for card in self.gliding:
            glide = self.effects.get(gliding(card))
            if isinstance(glide, Glide):
                found[card] = glide.at(found[card])
        return found

    def resting(self) -> dict[Card, Vec]:
        """Return each card's top left corner once it's there."""
        found: dict[Card, Vec] = {}
        for spot, pile in self.table.piles.items():
            if spot in self.layout.spots:
                found.update(zip(pile.cards, self.layout.corners(self.table, spot), strict=True))
        return found

    def under(self, at: Vec) -> Found | None:
        """Return what's ``at`` a point, as the cards lie (``None``: the bare table)."""
        for spot, bare in self.layout.spots.items():
            corners = self.layout.corners(self.table, spot)
            for number in range(len(corners) - 1, -1, -1):
                if self.layout.box(corners[number], spot).holds(at):
                    return Found(spot, len(corners) - number, corners[number])
            if self.layout.box(bare, spot).holds(at):
                return Found(spot, 0, bare)
        return None
