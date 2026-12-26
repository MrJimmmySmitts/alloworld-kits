"""A game of pinball as the screens show it: :func:`pinball_spec` (no toolkit).

It's arcadeshell's :class:`~arcadeshell.spec.GameSpec` for a :class:`~ballkit.pinball.PinballGame`,
all but its name and how to play::

    SPEC = pinball_spec("mytable", "My Table", make, TableLook(usual(TABLE)))

:func:`alloengine.alone.alone` makes an app of it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any, TypeVar

from arcadekit.core import Control
from arcadeshell.spec import GameSpec, TouchButton
from ballkit.pinball import PinballGame
from ballkit.tablelook import TableLook

P = TypeVar("P", bound=PinballGame)

KEYS: Mapping[str, Control] = {
    "Left": Control.LEFT,
    "A": Control.LEFT,
    "Z": Control.LEFT,
    "Right": Control.RIGHT,
    "D": Control.RIGHT,
    "Slash": Control.RIGHT,
    "Down": Control.ACTION,
    "S": Control.ACTION,
    "Return": Control.ACTION,  # once a game is over, Enter starts a new one
    "Enter": Control.ACTION,
    "Up": Control.UP,
    "W": Control.UP,
}
"""The flippers on either side of the keyboard, the plunger below, a nudge above."""


def pinball_spec(
    key: str, name: str, make: Callable[[int, str, Any], P], look: TableLook, **more: Any
) -> GameSpec[P]:
    """Return the spec of a game of pinball drawn by ``look``, with ``more`` of a spec's own."""
    spec = GameSpec(
        key=key,
        name=name,
        make=make,
        draw=look.draw,
        ready="Hold ↓ or Enter to pull the plunger, then let go",
        waiting=_waiting,
        controls="← and → (or Z and /) flip  ·  hold ↓ or Enter to pull the plunger, let go to"
        " launch  ·  ↑ nudges (not too often)",
        keys=KEYS,
        touch_ready="Hold Launch to pull the plunger, then let go",
        halves=True,
        buttons=(
            TouchButton("Launch", Control.ACTION, hold=True),
            TouchButton("Nudge", Control.UP),
        ),
    )
    return replace(spec, **more)


def _waiting(game: PinballGame) -> bool:
    return game.serving and game.pull == 0 and not game.over
