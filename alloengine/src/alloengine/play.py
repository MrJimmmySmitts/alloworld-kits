"""The game itself: its fixed steps, its chance, its controls, turns, and vectors (no toolkit)."""

from __future__ import annotations

import math
import random

from arcadekit.behaviours import World
from arcadekit.collide import Ball
from arcadekit.core import ArcadeGame, Control, Phase, per_step, replay, steps
from arcadekit.flashes import Flashes
from arcadekit.glides import Glide, gliding
from arcadekit.paths import Grid
from arcadekit.pops import Pops
from arcadekit.powers import Power
from arcadekit.seats import SeatedTurns, Seats
from arcadekit.turns import Turns
from arcadekit.vector import Vec

__all__ = [
    "ArcadeGame",
    "Ball",
    "Control",
    "Flashes",
    "Glide",
    "Phase",
    "Pops",
    "Power",
    "SeatedTurns",
    "Seats",
    "Turns",
    "Vec",
    "World",
    "gliding",
    "open_world",
    "per_step",
    "replay",
    "steps",
]


def open_world(
    width: float, height: float, rng: random.Random, target: Vec | None = None
) -> World:
    """Return what behaviours can know of a place with no walls, ``width`` by ``height``.

    ``target`` is who they're after, if anyone (it can be moved: ``world.target``).
    """
    return World(Grid.of(math.ceil(width), math.ceil(height), ()), target, rng)
