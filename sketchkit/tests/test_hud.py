"""The heads-up display's pieces: gauges, pips, tallies, prompts and the minimap."""

from __future__ import annotations

import unittest
from typing import Any

from sketchkit.hud import LETTER, gauge, minimap, pips, prompt, tally
from sketchkit.palette import Palette

COLOURS = Palette(
    *("test", "bg", "surface", "raised", "field", "track", "border", "shadow", "text"),
    *("muted", "faint", "hover", "primary", "primary_hover", "on_primary"),
    *("primary_soft", "green", "amber", "purple", "red"),
)


class Recorder:
    """A sketch that notes each call: (what, its arguments, its keywords)."""

    def __init__(self) -> None:
        self.colours = COLOURS
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def points(self, units: float) -> float:
        return units * 10

    def __getattr__(self, name: str) -> Any:
        def note(*args: Any, **kwargs: Any) -> None:
            self.calls.append((name, args, kwargs))

        return note

    def boxes(self) -> list[tuple[tuple[Any, ...], dict[str, Any]]]:
        return [(args, kwargs) for name, args, kwargs in self.calls if name == "box"]

    def words(self) -> list[str]:
        return [str(args[2]) for name, args, _kwargs in self.calls if name == "text"]


class GaugeTests(unittest.TestCase):
    def test_filled_as_far_as_the_value_goes_with_the_count(self) -> None:
        sketch = Recorder()
        gauge(sketch, 1, 0.3, 6, 0.4, value=15, most=20)  # type: ignore[arg-type]
        (back, _), (fill, kw) = sketch.boxes()
        self.assertEqual((back[2], fill[2], kw["fill"]), (6, 4.5, "green"))
        self.assertEqual(sketch.words(), ["15/20"])

    def test_empty_over_full_and_its_own_words(self) -> None:
        for value, most, fills in ((0, 20, 1), (30, 20, 2), (5, 0, 1)):
            sketch = Recorder()
            gauge(sketch, 0, 0, 4, 0.4, value=value, most=most, words="")  # type: ignore[arg-type]
            self.assertEqual(len(sketch.boxes()), fills, (value, most))
            self.assertEqual(sketch.words(), [])
        sketch = Recorder()
        gauge(sketch, 0, 0, 4, 0.4, value=30, most=20, fill="red", words="XP")  # type: ignore[arg-type]
        self.assertEqual(sketch.boxes()[1][0][2], 4, "never past its end")
        self.assertEqual((sketch.boxes()[1][1]["fill"], sketch.words()), ("red", ["XP"]))


class PipTests(unittest.TestCase):
    def test_a_row_centred_each_its_colour(self) -> None:
        sketch = Recorder()
        pips(sketch, 5, 1, 4, lambda n: "red" if n < 3 else None, size=0.2)  # type: ignore[arg-type]
        boxes = sketch.boxes()
        self.assertEqual([round(args[0], 6) for args, _ in boxes], [4.6, 4.8, 5.0, 5.2])
        self.assertEqual([kw["fill"] for _, kw in boxes], ["red", "red", "red", "faint"])
        sketch = Recorder()
        pips(sketch, 5, 1, 2, lambda n: "green", centred=False)  # type: ignore[arg-type]
        self.assertEqual(sketch.boxes()[0][0][0], 5)


class TallyTests(unittest.TestCase):
    def test_a_dot_and_its_count(self) -> None:
        sketch = Recorder()
        tally(sketch, 1, 1, 12)  # type: ignore[arg-type]
        tally(sketch, 1, 2, 3, 8, dot="green")  # type: ignore[arg-type]
        self.assertEqual(sketch.words(), ["12", "3/8"])
        dots = [kw["fill"] for name, _a, kw in sketch.calls if name == "circle"]
        self.assertEqual(dots, ["amber", "green"])


class PromptTests(unittest.TestCase):
    def test_a_key_in_a_badge_then_what_it_does(self) -> None:
        sketch = Recorder()
        prompt(sketch, 5, 2, "Open", "E")  # type: ignore[arg-type]
        bubble, badge = sketch.boxes()
        self.assertEqual(badge[1]["fill"], "amber")
        self.assertEqual(sketch.words(), ["E", "Open"])
        self.assertAlmostEqual(bubble[0][0] + bubble[0][2] / 2, 5, msg="centred")
        self.assertEqual(bubble[0][1], 2 - 0.42 / 2)

    def test_only_words_dim_and_wider_for_more(self) -> None:
        sketch = Recorder()
        prompt(sketch, 5, 2, "Locked", dim=True)  # type: ignore[arg-type]
        self.assertEqual(len(sketch.boxes()), 1, "no badge")
        self.assertEqual(sketch.calls[-1][2]["colour"], "muted")
        short, long = Recorder(), Recorder()
        prompt(short, 0, 0, "Go")  # type: ignore[arg-type]
        prompt(long, 0, 0, "Go further")  # type: ignore[arg-type]
        widen = long.boxes()[0][0][2] - short.boxes()[0][0][2]
        self.assertAlmostEqual(widen, 8 * LETTER * 0.42 * 0.62)


class MinimapTests(unittest.TestCase):
    ROOMS = frozenset({(0, 0), (1, 0), (2, 0), (1, 1), (1, -1)})

    def drawn(self, **kwargs: Any) -> dict[tuple[float, float], dict[str, Any]]:
        sketch = Recorder()
        minimap(sketch, 10, 1, self.ROOMS, cell=0.4, gap=0.1, **kwargs)  # type: ignore[arg-type]
        self.circles = [kw["fill"] for name, _a, kw in sketch.calls if name == "circle"]
        return {(round(a[0], 3), round(a[1], 3)): kw for a, kw in sketch.boxes()}

    def test_the_seen_rooms_and_outlines_of_those_beside(self) -> None:
        boxes = self.drawn(here=(0, 0), seen={(0, 0)})
        self.assertEqual(set(boxes), {(10, 1.5), (10.5, 1.5)}, "here, and the room beside")
        self.assertEqual(boxes[(10, 1.5)]["fill"], "primary")
        self.assertEqual(
            (boxes[(10.5, 1.5)].get("fill"), boxes[(10.5, 1.5)]["line"]), (None, "muted")
        )

    def test_cleared_filled_uncleared_faint_and_marks(self) -> None:
        boxes = self.drawn(
            here=(1, 0), seen={(0, 0), (1, 0), (2, 0)}, cleared={(0, 0)}, marks={(2, 0): "red"}
        )
        self.assertEqual(len(boxes), 5, "three seen, the two beside the middle outlined")
        self.assertEqual(boxes[(10, 1.5)]["fill"], "muted")
        self.assertEqual(boxes[(11, 1.5)]["fill"], "faint")
        self.assertEqual(self.circles, ["red"])

    def test_no_rooms_nothing(self) -> None:
        sketch = Recorder()
        minimap(sketch, 0, 0, (), here=(0, 0), seen=())  # type: ignore[arg-type]
        self.assertEqual(sketch.calls, [])


if __name__ == "__main__":
    unittest.main()
