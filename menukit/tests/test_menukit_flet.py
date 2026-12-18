"""Tests for menukit's Flet back end: a flow on a canvas, with a fake page."""

from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

try:
    import flet as ft

    from menukit.flet import view
except ImportError:  # the Flet back end is optional
    ft = None  # type: ignore[assignment]

from menukit.flow import Flow
from menukit.menu import Item, Menu
from menukit.screen import Quit

sys.path.insert(0, str(Path(__file__).parent))
from menu_sketches import THEME


def menu() -> Menu:
    return Menu("Title", (Item("Play", lambda: Quit(4)), Item("Quit", Quit)))


def at(x: float, y: float) -> Any:
    return SimpleNamespace(local_position=SimpleNamespace(x=x, y=y))


@unittest.skipIf(ft is None, "Flet isn't installed")
class FletViewTests(unittest.TestCase):
    def made(self, finished: Any = None) -> view.FlowView:
        shown = view.FlowView(Flow(menu()), THEME, finished or (lambda _status: None))
        shown.canvas.update = mock.Mock()  # type: ignore[method-assign]
        shown._resized(SimpleNamespace(width=800, height=450))  # type: ignore[arg-type]
        return shown

    def test_key_names(self) -> None:
        self.assertEqual(
            [view.key_name(key) for key in ("Arrow Up", " ", "Enter", "Escape", "w", "F1", "")],
            ["Up", "Space", "Enter", "Escape", "W", "", ""],
        )

    def test_it_draws_the_backdrop_then_the_screen_and_sends_only_changes(self) -> None:
        shown = self.made()
        first = shown.canvas.shapes
        self.assertGreater(len(first), 3)
        self.assertEqual(shown.marks()[0][:5], ("rect", 0.0, 0.0, 800.0, 450.0))
        shown.canvas.update.reset_mock()  # type: ignore[attr-defined]
        shown.step(0.016)
        shown.canvas.update.assert_not_called()  # type: ignore[attr-defined]  # (still)
        self.assertIs(shown.canvas.shapes, first)

    def test_nothing_is_drawn_before_the_canvas_has_a_size(self) -> None:
        shown = view.FlowView(Flow(menu()), THEME)
        shown.redraw()
        self.assertEqual(shown.canvas.shapes, [])

    def test_keys_hover_and_taps_reach_the_flow(self) -> None:
        heard: list[int] = []
        shown = self.made(heard.append)
        screen = shown.flow.screen
        assert isinstance(screen, Menu)
        shown.key("Arrow Down")
        shown.key("F1")
        self.assertEqual(screen.focus, 1)
        play = screen.boxes(shown.flow.stage)[0]
        left, top = shown.fit().to_screen(play.x + 10, play.y + 10)
        shown._hovered(at(left, top))  # type: ignore[arg-type]
        self.assertEqual(screen.focus, 0)
        shown._hovered(SimpleNamespace(local_position=None))  # type: ignore[arg-type]
        shown._tapped(SimpleNamespace(local_position=None))  # type: ignore[arg-type]
        shown._tapped(at(left, top))  # type: ignore[arg-type]
        self.assertEqual((heard, shown.done), ([4], True))
        shown.key("Enter")
        shown.step(0.1)
        self.assertEqual(heard, [4], "heard once")

    def test_the_clock_runs_on_the_page_until_stopped(self) -> None:
        shown = self.made()
        tasks: list[Any] = []
        page = SimpleNamespace(run_task=tasks.append)
        shown.start(page)  # type: ignore[arg-type]
        shown.start(page)  # type: ignore[arg-type]
        self.assertEqual(len(tasks), 1)
        steps: list[float] = []

        def step(seconds: float) -> None:
            steps.append(seconds)
            shown.stop()

        shown.step = step  # type: ignore[method-assign]
        asyncio.run(tasks[0]())
        self.assertEqual(len(steps), 1)

    def test_a_long_stall_counts_as_a_short_tick(self) -> None:
        shown = self.made()
        with mock.patch.object(shown.flow, "tick") as tick:
            shown.step(5.0)
            shown.step(-1.0)
        self.assertEqual([call.args[0] for call in tick.call_args_list], [0.25, 0.0])

    def test_off_the_page_it_still_draws(self) -> None:
        shown = self.made()
        shown.canvas.update = mock.Mock(side_effect=RuntimeError)  # type: ignore[method-assign]
        shown.key("Arrow Down")  # (no error)


if __name__ == "__main__":
    unittest.main()
