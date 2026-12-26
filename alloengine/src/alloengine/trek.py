"""A line on squares as the screens show it: :func:`trek_spec` (no toolkit).

It's arcadeshell's :class:`~arcadeshell.spec.GameSpec` for any :class:`~trekkit.filing.FileGame`
(a trek, or the classic), all but its name and how to play::

    SPEC = trek_spec("mytrek", "My Trek", make, LOOK.draw)

:func:`alloengine.alone.alone` makes an app of it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any, TypeVar

from arcadeshell.spec import GameSpec
from sketchkit.sketch import Sketch
from trekkit.filing import FileGame

F = TypeVar("F", bound=FileGame)


def trek_spec(
    key: str,
    name: str,
    make: Callable[[int, str, Any], F],
    draw: Callable[[Sketch, F], None],
    **more: Any,
) -> GameSpec[F]:
    """Return the spec of a game of a line drawn by ``draw``, with ``more`` of a spec's own."""
    spec = GameSpec(
        key=key,
        name=name,
        make=make,
        draw=draw,
        ready="Press an arrow key to set off",
        controls="Arrow keys or WASD lead the way",
        touch_ready="Tap, or an arrow, to set off",
        taps=True,
        pad=True,
        restarts=True,
    )
    return replace(spec, **more)
