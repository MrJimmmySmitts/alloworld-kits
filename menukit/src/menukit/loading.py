"""A loading screen that takes as long as it's told to, then moves on (no toolkit).

:class:`Loading` shows its :class:`Line` words over a bar that fills in ``seconds``,
however little there is to load, then makes the move ``then`` gives. How the bar fills is
its ``pace``: :func:`steady`, or :func:`fitful` (stalls and lurches, as real loading bars
do), from 0 at the start to 1 at the end. Keys and clicks don't hurry it.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from hudkit.pieces import Page, Piece
from hudkit.place import Box, Place
from menukit.pieces import Words
from menukit.screen import Move, Screen, Stage
from sketchkit.sketch import Sketch

Pace = Callable[[float], float]
"""How full the bar is (0 to 1) when a share of the time (0 to 1) has gone."""

BAR_WIDTH = 900.0
BAR_HEIGHT = 14.0


@dataclass(frozen=True)
class Line:
    """Words on a loading screen: ``size`` units tall, in ``colour`` (the theme's text)."""

    words: str
    size: float = 40.0
    colour: str | None = None
    bold: bool = False


def steady(share: float) -> float:
    """Fill the bar evenly."""
    return min(max(share, 0.0), 1.0)


def fitful(seed: int, lurches: int = 6) -> Pace:
    """Return a pace that stalls and lurches, the same each time for ``seed``.

    The bar fills in ``lurches`` rushes of different sizes with waits between them, and
    always ends full.
    """
    chance = random.Random(seed)  # noqa: S311 - a loading bar's look, not a secret  # nosec B311
    sizes = [chance.uniform(0.2, 1.0) for _ in range(lurches)]
    total = sum(sizes)
    # Each lurch: when it starts and ends (shares of the time), and how full it leaves the bar.
    times = sorted(chance.uniform(0.0, 0.95) for _ in range(lurches))
    marks: list[tuple[float, float, float]] = []
    full = 0.0
    for start, size in zip(times, sizes, strict=True):
        full += size / total
        marks.append((start, min(start + 0.04, 1.0), full))

    def pace(share: float) -> float:
        share = steady(share)
        if share >= 1.0:
            return 1.0
        reached = 0.0
        for start, end, then in marks:
            if share < start:
                break
            if share < end:
                return reached + (then - reached) * (share - start) / (end - start)
            reached = then
        return min(reached, 0.999)

    return pace


class Bar(Piece["Loading"]):
    """The bar of a loading screen, filled as far as it's got."""

    def draw(self, sketch: Sketch, box: Box, game: Loading) -> None:
        """Draw the track, and what's filled of it."""
        colours, round_by = sketch.colours, box.height / 2
        sketch.box(*box.sides, fill=colours.track, radius=round_by)
        filled = box.width * game.progress
        if filled > 0:
            sketch.box(box.x, box.y, max(filled, box.height), box.height,
                       fill=colours.primary, radius=round_by)  # fmt: skip


class Loading(Screen):
    """``lines`` over a filling bar for ``seconds``; then the move ``then()`` gives."""

    def __init__(
        self,
        lines: tuple[Line, ...],
        seconds: float,
        then: Callable[[], Move],
        *,
        pace: Pace = steady,
        bar: bool = True,
        backdrop: str | None = "#000000",
    ) -> None:
        """Make the screen (a black one, unless ``backdrop`` says otherwise)."""
        if seconds <= 0:
            raise ValueError("a loading screen needs some time")
        self.lines = lines
        self.seconds = seconds
        self.then = then
        self.pace = pace
        self.bar = bar
        self.backdrop = backdrop
        self.elapsed = 0.0
        self.done = False

    @property
    def progress(self) -> float:
        """Return how full the bar is, from 0 to 1."""
        return self.pace(self.elapsed / self.seconds)

    def tick(self, seconds: float) -> Move | None:
        """Let the time go by; once it's all gone, move on (once)."""
        if self.done:
            return None
        self.elapsed = min(self.elapsed + max(seconds, 0.0), self.seconds)
        if self.elapsed >= self.seconds:
            self.done = True
            return self.then()
        return None

    def layout(self, stage: Stage) -> Page[Loading]:
        """Return the words in the middle, one under another, and the bar below."""
        y = stage.height * 0.45 - sum(line.size * 1.6 for line in self.lines) / 2
        pieces: list[Piece[Loading]] = []
        for index, line in enumerate(self.lines):
            y += line.size * 0.8
            pieces.append(Words(f"line {index}", line.words, y, stage, size=line.size,
                                colour=line.colour, bold=line.bold))  # fmt: skip
            y += line.size * 0.8
        if self.bar:
            box = Box(stage.middle - BAR_WIDTH / 2, y + 60.0, BAR_WIDTH, BAR_HEIGHT)
            pieces.append(Bar("bar", Place.fixed(box)))
        return Page(pieces)
