"""A solitaire as it's seen and handled: a :class:`Tabletop` (no toolkit).

It's a round being played (:class:`~cardkit.solitaire.Round`) on a layout, and everything that's
only for the player's eyes and hand: cards gliding to where they've gone, cards lit for a moment,
and cards being dragged. A move is made at once, whatever's still gliding.

The game calls :meth:`Tabletop.step` once a step, and hands it the player's drags.
:attr:`Tabletop.changes` counts everything that changes how it looks.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import dataclass
from enum import Enum
from typing import Any, NamedTuple

from arcadekit.actions import Action
from arcadekit.core import steps
from arcadekit.effects import Effect, Effects
from arcadekit.glides import Glide, gliding
from arcadekit.vector import Vec
from cardkit.cards import Card
from cardkit.layout import Layout
from cardkit.solitaire import Move, Round, TurnStock
from cardkit.table import Spot, Table
from hudkit.carrying import Carried, landing

GLIDE = steps(0.14)
HINT = steps(2.5)
REFUSED = steps(0.4)
DOUBLE = steps(0.3)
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


@dataclass
class Sent(Effect):
    """A tap has just sent a card from ``spot``: another so soon is the same tap."""

    spot: Spot

    @property
    def key(self) -> Hashable:
        """Return its kind: only the last tap counts."""
        return Sent


class Held(NamedTuple):
    """Cards picked up: where from, and how many."""

    source: Spot
    size: int


class Found(NamedTuple):
    """What's at a point: the pile, how many of its cards from there up, and that card's corner."""

    spot: Spot
    size: int  # 0: the pile's empty
    corner: Vec


class Tabletop:
    """A round, laid out, with the cards that are moving, lit or in hand."""

    def __init__(self, play: Round, layout: Layout) -> None:
        """Lay ``play`` out."""
        self.play = play
        self.layout = layout
        self.effects: Effects[Hashable] = Effects()
        self.carried: Carried[Held] | None = None
        self.changes = 0
        self._pointer = Vec()

    @property
    def table(self) -> Table:
        """Return where the cards lie now."""
        return self.play.now

    # ----- moves -----

    def do(self, action: Action[Round, Any]) -> bool:
        """Do ``action``, if it can be done, and set its cards gliding; return whether it was."""
        return self._made(lambda: self.play.do(action))

    def undo(self) -> bool:
        """Take the last move back; return whether there was one."""
        return self._made(self.play.undo)

    def restart(self) -> bool:
        """Put the cards back as they were dealt; return whether that's a change."""
        return self._made(self.play.restart)

    def _made(self, make: Callable[[], bool]) -> bool:
        before = self.where()
        if not make():
            return False
        self.carried = None
        self.dim()
        self._land()
        for card, now in self.where().items():
            if (now - before[card]).length > NEAR:
                self.effects.replace(Glide(GLIDE, card, before[card]))
        self.changes += 1
        return True

    # ----- light -----

    def refuse(self, spot: Spot, count: int) -> None:
        """Light the cards that would lift, of ``count`` at ``spot``: they've nowhere to go."""
        lifts = self.play.solitaire.lifts(self.table, spot) or 1
        self._light(Glow(REFUSED, Light.REFUSED, self.table[spot].last(count)[:lifts]))

    def hint(self, action: Action[Round, Any]) -> None:
        """Light ``action``: the cards it moves, and where they'd go (or the stock, to turn)."""
        cards: tuple[Card, ...] = ()
        stock = self.play.solitaire.stock
        if isinstance(action, Move):
            cards, end = self.table[action.source].last(action.size), action.to
        elif isinstance(action, TurnStock) and stock is not None:
            end = stock.source
        else:
            return
        top = self.table[end].top
        if top is None:
            self._light(Glow(HINT, Light.HINT, cards, (end,)))
        else:
            self._light(Glow(HINT, Light.HINT, (*cards, top)))

    def _light(self, glow: Glow) -> None:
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
        return sum(key is not Sent for key in self.effects.left)

    @property
    def moving(self) -> set[Card]:
        """Return the cards gliding or in hand, which go over the rest."""
        return self.gliding | set(self.in_hand)

    @property
    def gliding(self) -> set[Card]:
        """Return the cards still on their way."""
        glides = map(self.effects.get, self.effects.left)
        return {glide.thing for glide in glides if isinstance(glide, Glide)}  # type: ignore[misc]  # (only cards glide here)

    def _land(self) -> None:
        for card in self.gliding:
            self.effects.end(gliding(card))

    # ----- where the cards are -----

    def where(self) -> dict[Card, Vec]:
        """Return each card's top left corner, as it's seen now: at rest, gliding or in hand."""
        found: dict[Card, Vec] = {}
        for spot, pile in self.table.piles.items():
            found.update(zip(pile.cards, self.layout.corners(self.table, spot), strict=True))
        for card in self.gliding:
            glide = self.effects.get(gliding(card))
            if isinstance(glide, Glide):
                found[card] = glide.at(found[card])
        if self.carried is not None:
            cards = self.in_hand
            shift = self.carried.corner(self._pointer) - found[cards[0]]
            for card in cards:
                found[card] += shift
        return found

    def under(self, at: Vec) -> Found | None:
        """Return what's ``at`` a point, as the cards lie (``None``: the bare table)."""
        for spot, bare in self.layout.spots.items():
            corners = self.layout.corners(self.table, spot)
            for number in range(len(corners) - 1, -1, -1):
                if self.layout.box(corners[number]).holds(at):
                    return Found(spot, len(corners) - number, corners[number])
            if self.layout.box(bare).holds(at):
                return Found(spot, 0, bare)
        return None

    # ----- the player's hand -----

    @property
    def in_hand(self) -> tuple[Card, ...]:
        """Return the cards being dragged, the lowest first."""
        if self.carried is None:
            return ()
        source, size = self.carried.what
        return self.table[source].last(size)

    def pick_up(self, at: Vec) -> bool:
        """Pick up the cards ``at`` a point, if they lift; return whether they did."""
        found = self.under(at)
        if found is None:
            return False
        spot, count, corner = found
        if not 1 <= count <= self.play.solitaire.lifts(self.table, spot):
            return False
        self.dim(Light.HINT)
        self._land()
        self.carried = Carried(Held(spot, count), at - corner)
        self._pointer = at
        self.changes += 1
        return True

    def carry(self, at: Vec) -> None:
        """Take the cards in hand along, the pointer now ``at`` a point."""
        if self.carried is not None:
            self._pointer = at
            self.changes += 1

    def put_down(self, at: Vec) -> bool:
        """Put them down on the pile they cover most that takes them; return whether one did.

        If none does, they go back.
        """
        if self.carried is None:
            return False
        self._pointer = at
        box = self.layout.box(self.where()[self.in_hand[0]])
        reaches = [(spot, self.layout.reach(self.table, spot)) for spot in self.layout.spots]
        spot = landing(box, reaches, lambda spot: self._meant(spot) is not None)
        move = None if spot is None else self._meant(spot)
        if move is not None and self.do(move):
            return True
        self.let_go()
        return False

    def _meant(self, spot: Spot) -> Move | None:
        """Return the move meant by dropping what's in hand on ``spot``, if there is one.

        On a home that won't take them, it's to the first home of its kind that will.
        """
        if self.carried is None:
            return None
        game, (source, size) = self.play.solitaire, self.carried.what
        others = self.table.spots(spot.kind) if game.by_name[spot.kind].home else []
        for to in (spot, *others):
            if game.allows(self.table, source, size, to):
                return Move(source, size, to)
        return None

    def let_go(self) -> None:
        """Let the cards in hand go: they glide back where they were."""
        if self.carried is None:
            return
        cards, at = self.in_hand, self.where()
        self.carried = None
        self._land()
        for card in cards:
            self.effects.replace(Glide(GLIDE, card, at[card]))
        self.changes += 1

    # ----- taps -----

    def sent(self, spot: Spot) -> None:
        """Note that a tap has just sent a card from ``spot``."""
        self.effects.replace(Sent(DOUBLE, spot))

    def just_sent(self, spot: Spot) -> bool:
        """Return whether a tap on ``spot`` is the second half of a double one.

        The first half has sent its card, so the second would send the one under it.
        """
        sent = self.effects.get(Sent)
        return isinstance(sent, Sent) and sent.spot == spot
