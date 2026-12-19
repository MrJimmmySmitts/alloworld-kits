"""A sketch that notes what it's asked to draw, for testing screens without a toolkit."""

from __future__ import annotations

from collections.abc import Sequence

from sketchkit.palette import Palette
from sketchkit.sketch import Area, Point
from sketchkit.sprites import Frame

THEME = Palette("test", *[f"#0000{n:02X}" for n in range(19)])


class Notes:
    """Notes each mark: ``("text", words)``, ``("box", fill)`` and so on."""

    def __init__(self, colours: Palette = THEME) -> None:
        self.colours = colours
        self.marks: list[tuple[str, object]] = []

    @property
    def words(self) -> list[str]:
        return [str(what) for kind, what in self.marks if kind == "text"]

    def box(self, x: float, y: float, width: float, height: float, *,
            line: str | None = None, fill: str | None = None,
            radius: float = 0.0) -> None:  # fmt: skip
        self.marks.append(("box", (round(width), fill)))

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        self.marks.append(("frame", None))

    def seen(self) -> Area | None:
        return None

    def placeholder(self, x: float, y: float, width: float, height: float,
                    label: str = "") -> None:  # fmt: skip
        self.marks.append(("placeholder", label))

    def circle(self, centre: Point, radius: float, *, line: str | None = None,
               fill: str | None = None) -> None:  # fmt: skip
        self.marks.append(("circle", fill))

    def line(self, a: Point, b: Point, *, colour: str | None = None, width: float = 2.0) -> None:
        self.marks.append(("line", colour))

    def shape(self, points: Sequence[Point], *, line: str | None = None,
              fill: str | None = None, width: float = 1.5,
              smooth: bool = False) -> None:  # fmt: skip
        self.marks.append(("shape", fill))

    def pixels(self, units: float) -> float:
        return units

    def points(self, units: float) -> float:
        return units

    def text(self, x: float, y: float, words: str, *, colour: str | None = None,
             points: float = 10.0, bold: bool = False) -> None:  # fmt: skip
        self.marks.append(("text", words))

    def sprite(self, frame: Frame, x: float, y: float, width: float, height: float, *,
               flip: bool = False, smooth: bool = False) -> None:  # fmt: skip
        self.marks.append(("sprite", frame.sheet))
