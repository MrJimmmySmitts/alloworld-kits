"""Tests for the spotlight tour: its stops, a game's own tour, on the desktop and the phone."""

from __future__ import annotations

import os
import unittest
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtCore import QPoint, QRect, QSize, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:  # the Qt back end is optional
    QApplication = None  # type: ignore[assignment,misc]

try:
    import flet as ft
except ImportError:  # the Flet back end is optional
    ft = None  # type: ignore[assignment]

from app_toy import TITLED_APP, TOY_APP, ToyKeeper
from shell_toy import GROUPED, Toy, spec

from arcadeshell.play import Play
from arcadeshell.tour import GameStop, GameTour, Part, Stop, step_text


def click(game: Toy) -> None:
    """Make a sample worth looking at: two points scored."""
    game.point(5, 5, alt=False)


TOUR = GameTour(
    (
        GameStop(Stop("pick", "What to play", "In this list"), Part.GROUPS, "m.standard"),
        GameStop(Stop("long", "The Long Game", "Very long"), Part.PLAY, "long.standard", click),
        GameStop(Stop("hard", "Difficulty", "How hard"), Part.MODES, "m.zen"),
    ),
    player="nobody",
)
KEYS = [each.stop.key for each in TOUR.stops]


def due_once() -> Any:
    """Return an app's ``tour``: due the first time it's asked, and never again."""
    tours = [TOUR]
    return lambda _keeper: tours.pop() if tours else None


class StopTests(unittest.TestCase):
    def test_step_text_counts_from_one(self) -> None:
        self.assertEqual(step_text(0, 13), "1 of 13")
        self.assertEqual(step_text(12, 13), "13 of 13")

    def test_a_tour_needs_a_stop(self) -> None:
        with self.assertRaises(ValueError):
            GameTour(())

    def test_a_still_play_never_moves_pauses_or_writes_over_the_game(self) -> None:
        play = Play(spec(ready="Press to start"), 1, "easy")
        self.assertEqual(play.note(), "Press to start")
        play.still = True
        click(play.game)  # type: ignore[arg-type]  # (the toy)
        self.assertFalse(play.tick(5.0))
        self.assertEqual(play.game.ticks, 0)
        play.set_paused(True)
        self.assertFalse(play.paused, "so a timed game isn't hidden")
        self.assertEqual(play.note(), "")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class CardPlaceTests(unittest.TestCase):
    AREA = QRect(0, 0, 1000, 800) if QApplication is not None else None
    CARD = QSize(300, 150) if QApplication is not None else None

    def place(self, hole: QRect) -> QPoint:
        from arcadeshell.qt.tour.spotlight import card_place

        assert self.CARD is not None and self.AREA is not None
        return card_place(hole, self.CARD, self.AREA, 16)

    def test_below_a_part_with_room_under_it(self) -> None:
        point = self.place(QRect(400, 100, 200, 50))
        self.assertGreater(point.y(), 150)
        self.assertEqual(point.x(), 500 - 150)  # centred on the part

    def test_above_a_part_at_the_foot_of_the_window(self) -> None:
        self.assertLessEqual(self.place(QRect(400, 700, 200, 50)).y() + 150, 700)

    def test_beside_a_tall_part(self) -> None:
        self.assertGreaterEqual(self.place(QRect(50, 50, 300, 700)).x(), 350)

    def test_over_as_little_as_it_can_of_a_part_with_no_room_beside_it(self) -> None:
        hole = QRect(200, 20, 600, 760)  # (184 to spare either side of it, for 300)
        over = QRect(self.place(hole), QSize(300, 150)).intersected(hole)
        self.assertLessEqual(over.width(), 300 - 184 + 16)

    def test_inside_a_part_that_fills_the_window(self) -> None:
        assert self.AREA is not None
        point = self.place(QRect(20, 20, 960, 760))
        self.assertTrue(self.AREA.contains(QRect(point, QSize(300, 150))))
        self.assertGreater(point.y(), 400, "at its foot")

    def test_never_off_the_window(self) -> None:
        self.assertLessEqual(self.place(QRect(950, 10, 40, 30)).x() + 300, 1000)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class PageTourTests(unittest.TestCase):
    def setUp(self) -> None:
        from arcadeshell.qt.app import GameWindow

        self.qt = QApplication.instance() or QApplication([])
        app = replace(TITLED_APP, spec=spec(**GROUPED, timed=True), tour=due_once())
        self.window = GameWindow(app, Path("toy.json"), seed=1)
        self.addCleanup(self.window.close)
        self.window.show()
        self.qt.processEvents()
        self.page = self.window.page
        keeper = self.window.host
        assert isinstance(keeper, ToyKeeper)
        self.keeper = keeper

    def tour(self) -> Any:
        """Play, from the title menu, and return the tour that starts."""
        self.window.play()
        QTest.qWait(20)
        assert self.window.tour is not None
        self.window.tour._glide_ms = lambda: 0
        return self.window.tour

    def lit(self, tour: Any, part: Any) -> bool:
        corner = part.mapTo(self.window, QPoint(0, 0))
        return bool(tour.spotlight.hole.contains(QRect(corner, part.size())))

    def test_it_waits_for_play_and_is_taken_only_when_its_due(self) -> None:
        self.assertIsNone(self.window.tour, "not over the title menu")
        tour = self.tour()
        self.assertTrue(tour.running)
        tour.finish(seen=False)
        self.window.play()
        QTest.qWait(20)
        self.assertIs(self.window.tour, tour, "no other")

    def test_each_stop_lights_its_part_with_its_sample_on_the_page(self) -> None:
        tour, pickers = self.tour(), self.page.bar.pickers
        game = self.page.view.game
        assert isinstance(game, Toy)
        self.assertEqual((game.variant, game.player), ("m.standard", "nobody"))
        self.assertTrue(self.lit(tour, pickers.group_list))
        tour.card.next.click()
        long = self.page.view.game
        assert isinstance(long, Toy) and self.page.view.play is not None
        self.assertEqual((long.variant, long.score), ("long.standard", 2), "made ready")
        assert pickers.group_list is not None
        self.assertEqual(pickers.group_list.currentData(), "long")
        fit = self.page.view.fit()
        corner = self.page.view.mapTo(self.window, QPoint(round(fit.left), round(fit.top)))
        self.assertTrue(tour.spotlight.hole.contains(corner))
        self.page.view.tick(1.0)
        self.assertEqual(long.ticks, 0, "it stands still")
        QTest.keyClick(tour.spotlight, Qt.Key.Key_Right)
        self.assertTrue(self.lit(tour, pickers.mode_list), "a list just made is found")
        self.assertEqual(tour.card.next.text(), "Done")
        QTest.keyClick(tour.spotlight, Qt.Key.Key_Left)
        self.assertEqual(tour.stop.key, "long")

    def test_the_end_puts_a_real_game_on_the_page_and_nothing_was_kept(self) -> None:
        self.keeper.remembered["toy"] = "s.zen"
        for way in ("seen", "skipped"):
            self.window.app = replace(self.window.app, tour=due_once())
            tour = self.tour()
            if way == "seen":
                for _ in KEYS:
                    tour.card.next.click()
            else:
                tour.next()
                QTest.keyClick(tour.spotlight, Qt.Key.Key_Escape)
            QTest.qWait(20)
            self.assertFalse(tour.running, way)
            game, play = self.page.view.game, self.page.view.play
            assert isinstance(game, Toy) and play is not None
            self.assertEqual((game.variant, game.player), ("s.zen", 1), way)
            self.assertFalse(play.still)
            self.assertEqual(self.keeper.remembered, {"toy": "s.zen"})
            self.assertEqual((self.keeper.kept, self.keeper.prizes), ([], 0))

    def test_resizing_the_window_keeps_the_sample(self) -> None:
        tour = self.tour()
        tour.next()
        game = self.page.view.game
        self.window.resize(1100, 700)
        QTest.qWait(50)
        self.assertEqual(tour.spotlight.geometry(), self.window.rect())
        self.assertIs(self.page.view.game, game)

    def test_leaving_the_page_ends_it(self) -> None:
        tour = self.tour()
        self.window.show_title()
        tour.next()
        self.assertFalse(tour.running)
        self.assertIsNot(self.window.stack.currentWidget(), self.window.inside)

    def test_a_page_with_no_game_showing_has_no_tour(self) -> None:
        from arcadeshell.qt.page import GamePage
        from arcadeshell.qt.tour.game import tour_page

        self.assertIsNone(tour_page(GamePage(self.keeper, lambda: None), TOUR))


@unittest.skipIf(ft is None, "Flet isn't installed")
class PhoneTourTests(unittest.TestCase):
    def setUp(self) -> None:
        from arcadeshell.flet.app import Phone

        self.page = mock.MagicMock()
        self.page.overlay = []
        app = replace(TOY_APP, spec=spec(**GROUPED), tour=due_once())
        self.phone = Phone(self.page, app, Path("toy.json"), seed=1)
        self.phone.open()
        tour, screen = self.phone.tour, self.phone.screen
        assert tour is not None and screen is not None
        self.tour, self.screen = tour, screen

    def dimmed(self, control: Any) -> bool:
        return control.opacity is not None and control.opacity < 1

    def test_each_stop_lights_its_part_and_fades_the_rest(self) -> None:
        screen, tour = self.screen, self.tour
        self.assertEqual(self.page.overlay, [tour.cover], "over everything, to take touches")
        self.assertIsNotNone(tour.cover.bgcolor, "without a colour, touches would pass")
        self.assertFalse(self.dimmed(screen.picking))
        self.assertFalse(self.dimmed(screen.groups.control))  # type: ignore[union-attr]
        self.assertTrue(self.dimmed(screen.modes.control))  # type: ignore[union-attr]
        self.assertTrue(self.dimmed(screen.area))
        self.assertFalse(tour.back_button.visible)
        tour.next()
        self.assertFalse(self.dimmed(screen.area))
        self.assertTrue(self.dimmed(screen.picking))
        self.assertEqual((tour.title.value, tour.step.value), ("The Long Game", "2 of 3"))
        game = screen.play.game
        assert isinstance(game, Toy)
        self.assertEqual((game.variant, game.score, game.player), ("long.standard", 2, "nobody"))
        screen.frame(1.0)
        self.assertEqual(game.ticks, 0)
        tour.next()
        self.assertFalse(self.dimmed(screen.modes.control))  # type: ignore[union-attr]
        self.assertEqual(tour.next_button.content, "Done")
        self.assertFalse(tour.skip_button.visible)
        tour.back()
        self.assertEqual(tour.stop.stop.key, "long")

    def test_the_end_puts_a_real_game_back_and_lights_everything(self) -> None:
        for _ in KEYS:
            self.tour.next()
        self.assertFalse(self.tour.running)
        self.assertEqual(self.page.overlay, [])
        screen = self.screen
        self.assertFalse(any(self.dimmed(row) for row in screen.control.controls))
        self.assertFalse(self.dimmed(screen.modes.control))  # type: ignore[union-attr]
        self.assertFalse(screen.play.still)
        self.assertEqual(screen.play.game.player, 1)  # type: ignore[attr-defined]
        self.assertEqual(self.phone.host.host.remembered, {})  # type: ignore[attr-defined]

    def test_skipping_ends_it_once_and_the_next_play_has_none(self) -> None:
        self.tour.finish(seen=False)
        self.tour.finish(seen=False)
        self.phone.play()
        self.assertIs(self.phone.tour, self.tour)

    def test_the_background_leaves_the_sample_in_sight(self) -> None:
        self.screen.stop()
        self.assertFalse(self.screen.play.paused)


if __name__ == "__main__":
    unittest.main()
