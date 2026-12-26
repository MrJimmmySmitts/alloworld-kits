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

from alloengine.keeper import Keeper
from arcadekit.core import Phase
from arcadeshell.spec import GameSpec
from cardkit.frame import WIDE, Frame
from cardkit.game import KEYS, SolitaireGame
from cardkit.trickgame import KEYS as TRICK_KEYS
from cardkit.trickgame import TrickGame
from savekit.unfinished import Unfinished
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


def carried(make: Callable[[int, str, Any], M]) -> Callable[[int, str, Any], M]:
    """Return ``make``, with each match kept as it goes, and one left partway carried on.

    Whoever plays is the :class:`~alloengine.keeper.Keeper` (the progression's ``player`` returns
    it, and it ``carries_on``), or ``None``, who keeps nothing. A match the rules no longer allow
    (a save that was changed, or from another version) isn't gone back to: a new one's dealt.
    It was picked from a menu, so it's dealt at once, with no tap to start it.
    """

    def made(seed: int, variant: str, keeper: Keeper | None) -> M:
        if keeper is None:
            return make(seed, variant, keeper)
        left = keeper.carried_on()
        game = make(seed if left is None else left.seed, variant, keeper)
        if left is not None:
            try:
                game.carry_on(left.moves)
            except ValueError:
                keeper.say("That match couldn't be carried on, so here's a new one.")
                game = make(seed, variant, keeper)
        game.keep = lambda: keeper.leave_off(Unfinished(variant, game.seed, tuple(game.moves)))
        if game.phase is Phase.READY:
            game.start()
        return game

    return made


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
