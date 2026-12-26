"""A tower defence as the screens show it: :func:`defence_spec` (no toolkit).

It's arcadeshell's :class:`~arcadeshell.spec.GameSpec` for a
:class:`~defensekit.playing.DefenceGame`, all but its name and how to play::

    SPEC = defence_spec("mytower", "My Tower", make, WIDE, variants=ROADS)
    PHONE = replace(SPEC, make=make_upright, banner_at=UPRIGHT.banner_at)

:func:`alloengine.alone.alone` makes an app of it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, TypeVar

from arcadeshell.spec import GameSpec
from defensekit.challenge import Challenge
from defensekit.frame import Frame
from defensekit.playing import KEYS, DefenceGame
from sketchkit.sketch import Sketch

D = TypeVar("D", bound=DefenceGame[Any])
READY = "Place a tower or two, then send the first wave"


def defence_spec(
    key: str,
    name: str,
    make: Callable[[int, str, Any], D],
    frame: Frame,
    *,
    challenges: Sequence[Challenge] = (),
    **more: Any,
) -> GameSpec[D]:
    """Return the spec of a tower defence laid out in ``frame``, with ``more`` of a spec's own.

    ``challenges`` are how hard it can be, to pick from: ``make`` is given the one picked after
    its variant (:func:`~arcadeshell.spec.split_variant` parts them).
    """
    spec = GameSpec(
        key=key,
        name=name,
        make=make,
        draw=_draw,
        ready=READY + " (Enter)",
        touch_ready=READY,
        status_caption="LIVES",
        status=_lives,
        over_banner=False,
        banner_at=frame.banner_at,
        says=_note,
        modes=tuple((each.key, each.name) for each in challenges),
        keys=KEYS,
        follows_mouse=True,
        taps=True,
        controls="Pick a tower, then click where it goes; click it again to upgrade or sell it",
    )
    return replace(spec, **more)


def _draw(sketch: Sketch, game: DefenceGame[Any]) -> None:
    game.draw(sketch)


def _lives(game: DefenceGame[Any]) -> str:
    return str(game.lives)


def _note(game: DefenceGame[Any]) -> str:
    return game.note
