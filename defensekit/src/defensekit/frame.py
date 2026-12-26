"""The shape of a tower defence's screen: a :class:`Frame`, wide or upright (no toolkit).

It says where the field goes, and each piece of the panel (:mod:`defensekit.panel`): down the side
of a :func:`wide` one, for a computer, and under the field of an :func:`upright` one, for a phone.
Both are worked out from the size of the field, and how many towers and paths there are to show.

A map is drawn once, laid out wide from (0, 0): :meth:`Frame.laid` puts its road where the field
is, and stands it on its side when it's upright, so it fills a phone's screen too. Upright, the
towers and the card of the one picked share a place, and take turns.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from math import ceil

from arcadekit.vector import Vec
from defensekit.battle import Field
from defensekit.track import Track
from hudkit.place import Box, Place, Screen

MARGIN = 0.5
GAP = 0.3
ROOMY = 0.8  # between the field and the panel beside it
PANEL = 6.2  # how wide that panel is

FIELD, COIN, WAVE = "field", "coin", "wave"
CARD, ABOUT = "card", "about"  # the tower picked; and, upright, what the one to place does
AIM, SELL = "aim", "sell"
SEND, SPEED, POWER = "send", "speed", "power"


def kind_key(n: int) -> str:
    """Return the key of the button for the ``n``-th kind of tower."""
    return f"kind {n}"


def path_key(n: int) -> str:
    """Return the key of the button for the ``n``-th path of upgrades."""
    return f"path {n}"


@dataclass(frozen=True)
class Shows:
    """What a panel has to show."""

    kinds: int
    paths: int = 2  # the most any kind has
    power: bool = True


@dataclass(frozen=True)
class Frame:
    """A screen, and the place on it of the field and of each piece of the panel."""

    screen: Screen
    field: Box
    upright: bool  # for a phone: tapped with a thumb, and stood on its side
    places: Mapping[str, Place]
    words: float  # how tall the panel's words are
    title: float  # how far down the card its title is
    banner_at: float  # how far down the screen's own notes sit

    def laid(self, road: Track, width: float = 1.0, keep: float = 0.0) -> Field:
        """Return the field with ``road`` (from a map laid out wide) on it, ``width`` wide.

        ``keep`` is the room round the road's end where no tower may stand: what they're
        defending is there.
        """
        track = road.transposed() if self.upright else road
        track = track.moved(_corner(self.field))
        return Field(track, self.field.area, width, ((track.end, keep),) if keep else ())


def _corner(box: Box) -> Vec:
    return Vec(box.x, box.y)


def _row(box: Box, count: int) -> list[Place]:
    """Return ``count`` places side by side across ``box``, a gap between each."""
    return [Place.fixed(each) for each in box.across(count, GAP)] if count else []


def _shared(count: int, most: int) -> list[int]:
    """Return ``count`` things in rows of at most ``most``, as even as they go, longest first."""
    rows = max(ceil(count / most), 1)
    return [count // rows + (n < count % rows) for n in range(rows)]


def _keyed(keys: list[str], places: list[Place]) -> dict[str, Place]:
    return dict(zip(keys, places, strict=True))


def _kinds(shows: Shows) -> list[str]:
    return [kind_key(n) for n in range(shows.kinds)]


def _paths(shows: Shows) -> list[str]:
    return [path_key(n) for n in range(shows.paths)]


def wide(across: float, down: float, shows: Shows) -> Frame:
    """Return the frame for a computer: a field ``across`` by ``down``, the panel beside it."""
    field = Box(MARGIN, MARGIN, across, down)
    left, width = field.right + ROOMY, PANEL
    kinds: list[Place] = []
    top = 2.8
    for count in _shared(shows.kinds, 3):
        kinds += _row(Box(left, top, width, 1.8), count)
        top += 2.1
    inside, within = left + GAP, width - 2 * GAP
    last = [SPEED, POWER] if shows.power else [SPEED]
    foot = top + 9.5  # (the panel's)
    return Frame(
        screen=Screen(left + width + MARGIN, max(field.bottom, foot) + MARGIN),
        field=field,
        upright=False,
        places={
            FIELD: Place.fixed(field),
            COIN: Place.fixed(Box(left, 0.6, width, 0.9)),
            WAVE: Place.fixed(Box(left, 1.55, width, 0.9)),
            **_keyed(_kinds(shows), kinds),
            CARD: Place.fixed(Box(left, top, width, 6.0)),
            **_keyed(_paths(shows), _row(Box(inside, top + 1.5, within, 2.0), shows.paths)),
            **_keyed([AIM, SELL], _row(Box(inside, top + 3.8, within, 1.6), 2)),
            SEND: Place.fixed(Box(left, top + 6.4, width, 1.5)),
            **_keyed(last, _row(Box(left, top + 8.2, width, 1.3), len(last))),
        },
        words=0.5,
        title=0.75,
        banner_at=field.y + field.height * 0.82,
    )


def upright(across: float, down: float, shows: Shows) -> Frame:
    """Return the frame for a phone: the same field on its side, and the panel under it."""
    field = Box(MARGIN, MARGIN, down, across)
    left, width = field.x, field.width
    top = field.bottom + 0.4
    card = top + 1.2
    inside, within = left + 0.2, width - 0.4
    kinds: list[Place] = []
    under = card + 0.2
    for count in _shared(shows.kinds, 6):
        kinds += _row(Box(inside, under, within, 2.2), count)
        under += 2.2 + 0.2
    under -= 0.2  # (right under the last row)
    height = under + 2.2 - card
    foot = card + height + 0.4
    last = [SEND, SPEED, POWER] if shows.power else [SEND, SPEED]
    return Frame(
        screen=Screen(width + 2 * MARGIN, foot + 1.6 + MARGIN),
        field=field,
        upright=True,
        places={
            FIELD: Place.fixed(field),
            COIN: Place.fixed(Box(left, top + 0.1, width / 2, 0.9)),
            WAVE: Place.fixed(Box(left + width / 2, top + 0.1, width / 2, 0.9)),
            **_keyed(_kinds(shows), kinds),
            CARD: Place.fixed(Box(left, card, width, height)),
            ABOUT: Place.fixed(Box(left, under, width, 2.2)),
            **_keyed(_paths(shows), _row(Box(inside, card + 1.4, within, 1.7), shows.paths)),
            **_keyed([AIM, SELL], _row(Box(inside, card + 3.3, within, 1.1), 2)),
            **_keyed(last, _row(Box(left, foot, width, 1.6), len(last))),
        },
        words=0.62,
        title=0.7,
        banner_at=field.y + field.height * 0.88,
    )
