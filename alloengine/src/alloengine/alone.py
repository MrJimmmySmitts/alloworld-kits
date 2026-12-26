"""A game as an app of its own, with nothing written for it but the game (no toolkit).

:func:`alone` makes arcadeshell's :class:`~arcadeshell.app.App` from the game's spec, its two
themes and its name. Its host is a :class:`~alloengine.keeper.Keeper`: it keeps the records (a top
10 for each variant) and the variant last picked, in a small checked file on this device, and
whatever more the game's :class:`~alloengine.progress.Progression` says (a level, what it opens).
"""

from __future__ import annotations

from functools import partial
from typing import Any

from alloengine.keeper import Keeper
from alloengine.progress import Progression
from arcadeshell.app import App
from arcadeshell.spec import GameSpec
from savekit import place
from sketchkit.palette import Palette

__all__ = ["App", "GameSpec", "Keeper", "Progression", "alone"]

NAME = "save.json"


def alone(
    spec: GameSpec[Any],
    light: Palette,
    dark: Palette,
    size: tuple[int, int] = (1000, 800),
    progression: Progression | None = None,
) -> App[Keeper]:
    """Return ``spec``'s game as an app of its own, in a window of ``size``.

    Its save is in the app's folder on this device, named for the spec's ``key``; the
    environment's ``<KEY>_HOME`` puts it elsewhere (a throwaway save, to try the game).
    """
    folder = "".join(letter for letter in spec.name if letter.isalnum())
    return App(
        title=spec.name,
        name=spec.key,
        spec=spec,
        light=light,
        dark=dark,
        make_host=partial(Keeper, spec, progression or Progression()),
        save_path=lambda: place.save_dir(f"{spec.key.upper()}_HOME", folder, spec.key) / NAME,
        level_text=Keeper.level_text,
        record_lines=Keeper.lines,
        size=size,
    )
