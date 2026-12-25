"""A solitaire as the screens show it: :func:`card_spec` (no toolkit).

It's arcadeshell's :class:`~arcadeshell.spec.GameSpec` for a
:class:`~cardkit.game.SolitaireGame`, all but its name and how to play::

    SPEC = card_spec("yukon", "Yukon", make, controls="Drag a card, or tap it to send it")

:func:`alloengine.alone.alone` makes an app of it.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import replace
from typing import Any, TypeVar

from arcadeshell.spec import GameSpec
from cardkit.frame import WIDE, Frame
from cardkit.game import KEYS, SolitaireGame
from sketchkit.sketch import Sketch

T = TypeVar("T", bound=SolitaireGame)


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


def _draw(sketch: Sketch, game: SolitaireGame) -> None:
    game.draw(sketch)


def _moves(game: SolitaireGame) -> int:
    return game.moves


def _home(game: SolitaireGame) -> str:
    return str(game.home)


def _note(game: SolitaireGame) -> str:
    return game.note


def _seen(game: SolitaireGame) -> Hashable:
    return game.seen
