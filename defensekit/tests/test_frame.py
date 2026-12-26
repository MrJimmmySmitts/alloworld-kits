"""Tests for a tower defence's screen: everything on it fits, and nothing overlaps."""

from __future__ import annotations

import itertools
import unittest

from defensekit.frame import ABOUT, CARD, COIN, FIELD, POWER, SEND, Frame, Shows, upright, wide
from defensekit.track import Track

ROAD = Track.of([(0, 2), (20, 2), (20, 9)])


def shapes() -> list[tuple[Shows, Frame]]:
    """Return frames of every shape a game might ask for."""
    asked = [
        Shows(kinds, paths, power)
        for kinds in (1, 2, 3, 5, 6, 7, 9, 13)
        for paths in (1, 2, 3)
        for power in (True, False)
    ]
    return [(shows, make(24, 16, shows)) for shows in asked for make in (wide, upright)]


class FrameTests(unittest.TestCase):
    def test_everything_is_on_the_screen(self) -> None:
        for shows, frame in shapes():
            whole = frame.screen.box
            for key, place in frame.places.items():
                with self.subTest(shows=shows, upright=frame.upright, key=key):
                    box = whole.put(place)
                    self.assertGreaterEqual(min(box.x, box.y), 0)
                    self.assertLessEqual(box.right, whole.right + 1e-9)
                    self.assertLessEqual(box.bottom, whole.bottom + 1e-9)

    def test_nothing_that_shows_at_once_overlaps(self) -> None:
        for shows, frame in shapes():
            boxes = {key: frame.screen.put(place) for key, place in frame.places.items()}
            card = boxes.pop(CARD)
            on_card = {key for key in boxes if key.startswith("path") or key in ("aim", "sell")}
            turns = {key for key in boxes if key.startswith("kind") or key == ABOUT}
            for one, other in itertools.combinations(boxes, 2):
                if frame.upright and {one, other} & on_card and {one, other} & turns:
                    continue  # (upright, they take turns)
                with self.subTest(shows=shows, upright=frame.upright, pair=(one, other)):
                    self.assertAlmostEqual(boxes[one].shared(boxes[other]), 0.0)
            for key in on_card:
                its = boxes[key]
                self.assertAlmostEqual(card.shared(its), its.width * its.height)
            for key in (FIELD, COIN, SEND):
                self.assertAlmostEqual(card.shared(boxes[key]), 0.0)

    def test_there_is_a_place_for_each_thing_asked_for(self) -> None:
        for shows, frame in shapes():
            self.assertEqual(sum(key.startswith("kind") for key in frame.places), shows.kinds)
            self.assertEqual(sum(key.startswith("path") for key in frame.places), shows.paths)
            self.assertEqual(POWER in frame.places, shows.power)

    def test_rows_of_towers_are_as_even_as_they_go(self) -> None:
        frame = wide(24, 16, Shows(7))
        rows = [frame.screen.put(frame.places[f"kind {n}"]).y for n in range(7)]
        self.assertEqual([rows.count(y) for y in sorted(set(rows))], [3, 2, 2])

    def test_a_road_is_laid_on_the_field_and_stood_on_its_side_for_a_phone(self) -> None:
        for make, end in ((wide, (20.5, 9.5)), (upright, (9.5, 20.5))):
            frame = make(24, 16, Shows(2))
            field = frame.laid(ROAD, 1.2, keep=2.0)
            self.assertEqual((field.track.end.x, field.track.end.y), end)
            self.assertEqual((field.area, field.road), (frame.field.area, 1.2))
            self.assertEqual(field.stands, ((field.track.end, 2.0),))
        self.assertEqual(wide(24, 16, Shows(2)).laid(ROAD).stands, ())


if __name__ == "__main__":
    unittest.main()
