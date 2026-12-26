"""How cards and the table under them look: a :class:`CardLook`, plain until a game has its own.

A game with art of its own inherits from it and draws what it likes its own way: the faces, the
backs, the empty places. No toolkit.
"""

from __future__ import annotations

import math

from arcadekit.element import Element
from cardkit.cards import Card, Suit
from cardkit.laid import Light
from cardkit.table import Spot
from hudkit.place import Box
from sketchkit.palette import Palette, mix
from sketchkit.sketch import XY, Sketch

RIM = 0.055  # how wide the light round a card is, of its width


class CardLook(Element):
    """Plain cards, in the theme's colours."""

    round = 0.08
    """How round a card's corners are, of its width."""
    under = False
    """Whether a card's suit is under its letter, not beside it: a hand fanned across needs it."""

    def cloth(self, colours: Palette) -> str:
        """Return the colour of the table under the cards."""
        return colours.surface

    def face(self, sketch: Sketch, card: Card, box: Box, *, covered: bool) -> None:
        """Draw ``card`` face up in ``box`` (only its top shows, if the next has it covered)."""
        if card.suit is None:
            self.joker(sketch, box, covered=covered)
            return
        ink = self.ink(card, sketch.colours)
        self.blank(sketch, box)
        top = box.y + box.height * 0.15
        sketch.text(box.x + box.width * 0.27, top, card.letter, colour=ink, bold=True,
                    points=sketch.points(box.height * 0.23))  # fmt: skip
        small = XY(box.x + box.width * 0.76, top)
        if self.under:
            small = XY(box.x + box.width * 0.27, box.y + box.height * 0.36)
        draw_suit(sketch, card.suit, small, box.height * 0.085, ink)
        if not covered:
            middle = XY(box.centre.x, box.y + box.height * 0.64)
            draw_suit(sketch, card.suit, middle, box.height * 0.2, ink)

    def joker(self, sketch: Sketch, box: Box, *, covered: bool) -> None:
        """Draw a joker face up in ``box``: a star, where the others have a letter and a suit."""
        ink, top = sketch.colours.primary, box.y + box.height * 0.15
        self.blank(sketch, box)
        draw_star(sketch, XY(box.x + box.width * 0.27, top), box.height * 0.1, ink)
        if not covered:
            middle = box.centre.x
            draw_star(sketch, XY(middle, box.y + box.height * 0.55), box.height * 0.22, ink)
            sketch.text(middle, box.y + box.height * 0.86, "JOKER", colour=sketch.colours.text,
                        bold=True, points=sketch.points(box.height * 0.11))  # fmt: skip

    def blank(self, sketch: Sketch, box: Box) -> None:
        """Draw the card itself, with nothing on it."""
        colours = sketch.colours
        sketch.box(*box.sides, fill=colours.raised, line=mix(colours.border, colours.text, 0.35),
                   radius=box.width * self.round)  # fmt: skip

    def back(self, sketch: Sketch, box: Box, *, covered: bool) -> None:
        """Draw a card face down in ``box``."""
        colours, rim = sketch.colours, box.width * 0.09
        radius = box.width * self.round
        edge = mix(colours.border, colours.text, 0.35)
        sketch.box(*box.sides, fill=colours.raised, line=edge, radius=radius)
        if not covered:
            sketch.box(box.x + rim, box.y + rim, box.width - 2 * rim, box.height - 2 * rim,
                       fill=mix(colours.primary, colours.raised, 0.35),
                       radius=radius)  # fmt: skip

    def spot(self, sketch: Sketch, spot: Spot, box: Box) -> None:
        """Draw where the pile at ``spot`` goes, while there's nothing on it."""
        del spot
        colours = sketch.colours
        line = mix(colours.surface, colours.text, 0.32)
        sketch.box(*box.sides, fill=colours.surface, line=line, radius=box.width * self.round)

    def glow(self, sketch: Sketch, box: Box, why: Light) -> None:
        """Light the card in ``box``: a rim round it, drawn before the card."""
        rim = box.width * RIM
        colour = sketch.colours.amber if why is Light.HINT else sketch.colours.red
        sketch.box(box.x - rim, box.y - rim, box.width + 2 * rim, box.height + 2 * rim,
                   fill=colour, radius=box.width * self.round + rim)  # fmt: skip

    def ink(self, card: Card, colours: Palette) -> str:
        """Return what ``card`` is printed in."""
        return mix(colours.red, colours.text, 0.32) if card.red else colours.text


ROUNDS = {
    Suit.CLUBS: (0.46, ((0.0, -0.54), (-0.5, 0.2), (0.5, 0.2))),
    Suit.HEARTS: (0.48, ((-0.44, -0.4), (0.44, -0.4))),
    Suit.SPADES: (0.45, ((-0.42, 0.25), (0.42, 0.25))),
}  # how big the circles in a suit's mark are, and where
POINTS = {
    Suit.CLUBS: ((-0.25, -0.35), (0.25, -0.35), (0.12, 0.4), (0.32, 1), (-0.32, 1), (-0.12, 0.4)),
    Suit.HEARTS: ((0, 1), (-0.84, -0.13), (0, -0.55), (0.84, -0.13)),
    Suit.SPADES: ((0, -1), (0.8, 0.02), (0.12, 0.45), (0.32, 1), (-0.32, 1), (-0.12, 0.45),
                  (-0.8, 0.02)),
    Suit.DIAMONDS: ((0, -1), (0.72, 0), (0, 1), (-0.72, 0)),
}  # fmt: skip


def draw_star(sketch: Sketch, at: XY, size: float, ink: str) -> None:
    """Draw a star of five points ``at`` its middle, ``size`` from there to each."""
    reach = [(size if n % 2 == 0 else size * 0.42, math.tau * n / 10) for n in range(10)]
    sketch.shape([XY(at.x + far * math.sin(turn), at.y - far * math.cos(turn))
                  for far, turn in reach], fill=ink)  # fmt: skip


def draw_suit(sketch: Sketch, suit: Suit, at: XY, size: float, ink: str) -> None:
    """Draw ``suit``'s usual mark ``at`` its middle, ``size`` from there to its top."""
    radius, middles = ROUNDS.get(suit, (0.0, ()))
    for x, y in middles:
        sketch.circle(XY(at.x + x * size, at.y + y * size), size * radius, fill=ink)
    sketch.shape([XY(at.x + x * size, at.y + y * size) for x, y in POINTS[suit]], fill=ink)
