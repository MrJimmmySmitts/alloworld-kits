"""Walls made up by chance, from a recipe (no toolkit).

A :class:`Recipe` says what a wall is mostly made of, the chance of each other kind, and whether
it has runs of one kind side by side, or gaps. :func:`made` writes out a map's rows from it with
the game's seeded randomness, so the same seed makes the same wall. A game makes its recipes
harder as it goes on.
"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

from ballkit.blocks import EMPTY, Kind


@dataclass(frozen=True)
class Run:
    """A run of one kind, at most one a row and none in the top one.

    Of a kind that can't be broken, it never shuts a block in: there's a way round each, and to
    the top row from above.
    """

    kind: Kind
    chance: float  # of one in each row
    shortest: int
    longest: int


@dataclass(frozen=True)
class Gap:
    """An empty stretch, at most one a row."""

    chance: float  # of one in each row
    width: int


@dataclass(frozen=True)
class Recipe:
    """What a made-up wall is like."""

    rows: int
    common: Kind  # wherever no other kind falls
    chances: tuple[tuple[Kind, float], ...] = ()  # of each other kind, for each block
    run: Run | None = None
    gap: Gap | None = None


def made(recipe: Recipe, columns: int, random: Random) -> tuple[str, ...]:
    """Return the rows of a wall ``columns`` across, made to ``recipe``."""
    return tuple(_row(recipe, row, columns, random) for row in range(recipe.rows))


def _row(recipe: Recipe, row: int, columns: int, random: Random) -> str:
    line = [_one(recipe, random).mark for _ in range(columns)]
    run, gap = recipe.run, recipe.gap
    if run and row and random.random() < run.chance:
        length = random.randint(run.shortest, run.longest)
        start = random.randrange(columns - length + 1)
        line[start : start + length] = [run.kind.mark] * length
    if gap and random.random() < gap.chance:
        start = random.randrange(columns - gap.width + 1)
        line[start : start + gap.width] = [EMPTY] * gap.width
    return "".join(line)


def _one(recipe: Recipe, random: Random) -> Kind:
    roll = random.random()
    for kind, chance in recipe.chances:
        if roll < chance:
            return kind
        roll -= chance
    return recipe.common
