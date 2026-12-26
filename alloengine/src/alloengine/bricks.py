"""A game of bricks as the screens show it: :func:`brick_spec` (no toolkit).

It's arcadeshell's :class:`~arcadeshell.spec.GameSpec` for a :class:`~ballkit.bricks.BrickGame`,
all but its name and how to play::

    SPEC = brick_spec("mybricks", "My Bricks", make, BrickLook(KINDS))

:func:`alloengine.alone.alone` makes an app of it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any, TypeVar

from arcadeshell.spec import GameSpec
from ballkit.bricks import BrickGame
from ballkit.look import BrickLook

B = TypeVar("B", bound=BrickGame[Any])


def brick_spec(
    key: str, name: str, make: Callable[[int, str, Any], B], look: BrickLook, **more: Any
) -> GameSpec[B]:
    """Return the spec of a game of bricks drawn by ``look``, with ``more`` of a spec's own."""
    spec = GameSpec(
        key=key,
        name=name,
        make=make,
        draw=look.draw,
        ready="Press Enter or ↑, or click, to serve",
        waiting=_waiting,
        controls="Arrow keys, A and D, or the mouse move the paddle"
        "  ·  Enter, ↑ or a click serves",
        follows_mouse=True,
        touch_ready="Tap to serve",
        taps=True,
        slides=True,
        restarts=True,
    )
    return replace(spec, **more)


def _waiting(game: BrickGame[Any]) -> bool:
    return game.serving and not game.over
