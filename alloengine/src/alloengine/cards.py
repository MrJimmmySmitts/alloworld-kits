"""A card game as the screens show it: :func:`card_spec` and :func:`trick_spec` (no toolkit).

It's arcadeshell's :class:`~arcadeshell.spec.GameSpec` for a
:class:`~cardkit.game.SolitaireGame`, all but its name and how to play::

    SPEC = card_spec("yukon", "Yukon", make, controls="Drag a card, or tap it to send it")

:func:`trick_spec` is the same for a :class:`~cardkit.trickgame.TrickGame`, a match against
machines. :func:`alloengine.alone.alone` makes an app of either.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import replace
from typing import Any, TypeVar

from arcadeshell.spec import GameSpec
from cardkit.frame import WIDE, Frame
from cardkit.game import KEYS, SolitaireGame
from cardkit.trickgame import KEYS as TRICK_KEYS
from cardkit.trickgame import TrickGame
from sketchkit.sketch import Sketch

T = TypeVar("T", bound=SolitaireGame)
M = TypeVar("M", bound=TrickGame)


def card_spec(
    key: str,
    name: str,
    make: Callable[[int, str, Any], T],
    frame: Frame = WIDE,
    **more: Any,
) -> GameSpec[T]:
    """Return the spec of a solitaire laid out in ``frame``, with ``more`` of a spec's own."""
    spec = GameSpec(
        key=key,
        name=name,
        make=make,
        draw=_draw,
        timed=True,
        ready="",
        counter="MOVES",
        shown=_moves,
        status_caption="HOME",
        status=_home,
        over_banner=False,
        banner_at=frame.banner_at,
        says=_note,
        keys=KEYS,
        drags=True,
        taps=True,
        new_label="New deal",
        look=_seen,
    )
    return replace(spec, **more)


def trick_spec(
    key: str, name: str, make: Callable[[int, str, Any], M], **more: Any
) -> GameSpec[M]:
    """Return the spec of a match played by tricks, with ``more`` of a spec's own."""
    spec = GameSpec(
        key=key,
        name=name,
        make=make,
        draw=_draw,
        ready="Tap the table to deal",
        counter="POINTS",
        over_banner=False,
        keys=TRICK_KEYS,
        taps=True,
        controls="Tap a card to play it",
        new_label="New match",
        look=_seen,
    )
    return replace(spec, **more)


def _draw(sketch: Sketch, game: SolitaireGame | TrickGame) -> None:
    game.draw(sketch)


def _moves(game: SolitaireGame) -> int:
    return game.moves


def _home(game: SolitaireGame) -> str:
    return str(game.home)


def _note(game: SolitaireGame) -> str:
    return game.note


def _seen(game: SolitaireGame | TrickGame) -> Hashable:
    return game.seen
