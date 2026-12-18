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

    def draw(self, sketch: Sketch, stage: Stage) -> None:
        """Draw the words in the middle, one under another, and the bar below."""
        tall = sum(line.size * 1.6 for line in self.lines)
        y = stage.height * 0.45 - tall / 2
        for line in self.lines:
            y += line.size * 0.8
            sketch.text(stage.middle, y, line.words, colour=line.colour or sketch.colours.text,
                        points=sketch.points(line.size), bold=line.bold)  # fmt: skip
            y += line.size * 0.8
        if self.bar:
            left = stage.middle - BAR_WIDTH / 2
            top = y + 60.0
            colours = sketch.colours
            sketch.box(left, top, BAR_WIDTH, BAR_HEIGHT, fill=colours.track,
                       radius=BAR_HEIGHT / 2)  # fmt: skip
            filled = BAR_WIDTH * self.progress
            if filled > 0:
                sketch.box(left, top, max(filled, BAR_HEIGHT), BAR_HEIGHT,
                           fill=colours.primary, radius=BAR_HEIGHT / 2)  # fmt: skip
