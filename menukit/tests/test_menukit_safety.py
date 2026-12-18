"""Tests for the safety net: faults caught, logged and recovered from; input kept sane."""

from __future__ import annotations

import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

from menukit.faults import MOST_TRACE, NAME, Fault, FaultLog
from menukit.flow import (
    FAULT_STATUS,
    LONGEST_STEP,
    MOST_FAULTS,
    MOST_INPUTS_A_TICK,
    MOST_SCREENS,
    STORM_SECONDS,
    Flow,
)
from menukit.loading import Line, Loading
from menukit.menu import Item, Menu
from menukit.options import OptionsScreen
from menukit.recovery import recovery
from menukit.screen import Back, Move, Push, Quit, Reset, Screen, Stage, Swap
from settingskit.options import Choice, Steps, Toggle
from settingskit.sheet import Sheet
from sketchkit.sketch import XY, Point, Sketch

sys.path.insert(0, str(Path(__file__).parent))
from menu_sketches import Notes


class Broken(Screen):
    """Raises from whichever calls it's told to."""

    def __init__(self, *broken: str) -> None:
        self.broken = set(broken)
        self.heard: list[float] = []

    def _maybe(self, call: str) -> None:
        if call in self.broken:
            raise ValueError(f"{call} broke")

    def draw(self, sketch: Sketch, stage: Stage) -> None:
        self._maybe("draw")

    def tick(self, seconds: float) -> Move | None:
        self.heard.append(seconds)
        self._maybe("tick")
        return None

    def key(self, name: str) -> Move | None:
        self._maybe("key")
        return None

    def point(self, at: Point, stage: Stage) -> None:
        self._maybe("point")

    def press(self, at: Point, stage: Stage) -> Move | None:
        self._maybe("press")
        return None


class Junk(Screen):
    """Answers with what isn't a move."""

    def key(self, name: str) -> Move | None:
        return "not a move"  # type: ignore[return-value]


class Pusher(Screen):
    """Pushes another of itself forever."""

    def key(self, name: str) -> Move | None:
        return Push(Pusher())


class FaultTests(unittest.TestCase):
    def test_every_call_into_a_screen_is_guarded(self) -> None:
        for call in ("draw", "tick", "key", "point", "press"):
            with self.subTest(call=call):
                heard: list[Fault] = []
                flow = Flow(Broken(call), faulted=heard.append)
                flow.draw(Notes())
                flow.tick(0.1)
                flow.key("Q")  # (a key the recovery screen ignores)
                flow.point(XY(1, 1))
                flow.press(XY(1, 1))  # (off every button)
                self.assertEqual(len(heard), 1)
                self.assertEqual((heard[0].kind, heard[0].screen), ("ValueError", "Broken"))
                self.assertIn(f"{call} broke", heard[0].trace)
                self.assertIsInstance(flow.screen, Menu)  # the recovery screen
                self.assertFalse(flow.finished)

    def test_a_failed_draw_draws_the_recovery_screen_at_once(self) -> None:
        notes = Notes()
        Flow(Broken("draw")).draw(notes)
        self.assertIn("Something broke", notes.words)

    def test_carry_on_goes_back_to_the_screen_underneath(self) -> None:
        under = Screen()
        flow = Flow(under)
        flow.apply(Push(Broken("key")))
        flow.key("Enter")
        flow.key("Enter")  # Carry on
        self.assertIs(flow.screen, under)

    def test_bad_moves_and_endless_pushes_are_faults(self) -> None:
        for screen, kind in ((Junk(), "FlowError"), (Pusher(), "FlowError")):
            with self.subTest(screen=type(screen).__name__):
                heard: list[Fault] = []
                flow = Flow(screen, faulted=heard.append)
                for _ in range(MOST_SCREENS + 2):
                    if flow.screen is screen or isinstance(flow.screen, Pusher):
                        flow.key("X")
                        flow.tick(0.1)
                self.assertEqual(heard[0].kind, kind)
                self.assertLessEqual(len(flow.stack), MOST_SCREENS)

    def test_a_recovery_screen_that_fails_gives_up_cleanly(self) -> None:
        flow = Flow(Broken("key"), recover=lambda fault: Broken("key"))
        flow.key("A")
        self.assertFalse(flow.finished)
        flow.tick(0.1)
        flow.key("A")
        self.assertEqual(flow.status, FAULT_STATUS)
        flow.key("A")  # nothing more
        flow.draw(Notes())

    def test_no_recovery_screen_at_all_gives_up_cleanly(self) -> None:
        def none(fault: Fault) -> Screen:
            raise RuntimeError("no screen")

        flow = Flow(Broken("tick"), recover=none)
        flow.tick(0.1)
        self.assertEqual(flow.status, FAULT_STATUS)

    def test_a_storm_of_faults_gives_up(self) -> None:
        flow = Flow(Broken("key"), recover=lambda fault: Broken("key"))
        flow.recovering = None
        for _ in range(MOST_FAULTS + 1):
            flow.recovering = None  # as if each were a fresh screen
            flow.key("A")
        self.assertEqual(flow.status, FAULT_STATUS)

    def test_faults_far_apart_are_no_storm(self) -> None:
        under = Screen()
        flow = Flow(under)
        for _ in range(MOST_FAULTS * 3):
            flow.apply(Push(Broken("key")))
            flow.key("A")
            flow.key("Enter")  # Carry on
            for _ in range(int(STORM_SECONDS / LONGEST_STEP) + 1):
                flow.tick(1.0)
        self.assertFalse(flow.finished)
        self.assertEqual(flow.fault_count, MOST_FAULTS * 3)

    def test_a_failing_log_doesnt_take_the_game_down(self) -> None:
        def log(fault: Fault) -> None:
            raise OSError("disk full")

        flow = Flow(Broken("key"), faulted=log)
        flow.key("A")
        self.assertIsInstance(flow.screen, Menu)

    def test_faults_from_outside_a_screen(self) -> None:
        heard: list[Fault] = []
        flow = Flow(Screen(), faulted=heard.append)
        flow.report(KeyError("gone"), "event")
        self.assertEqual((heard[0].where, heard[0].screen), ("event", "outside"))
        self.assertIsInstance(flow.screen, Menu)

    def test_reset_clears_every_screen(self) -> None:
        flow = Flow(Screen())
        flow.apply(Push(Screen()))
        fresh = Screen()
        flow.apply(Reset(fresh))
        self.assertEqual(flow.stack, [fresh])


class SaneInputTests(unittest.TestCase):
    def test_time_comes_in_sane_steps(self) -> None:
        screen = Broken()
        flow = Flow(screen)
        for seconds in (-5.0, math.inf, math.nan, 100.0, 0.1):
            flow.tick(seconds)
        self.assertEqual(screen.heard, [0.0, 0.0, 0.0, LONGEST_STEP, 0.1])

    def test_a_flood_of_keys_is_capped_between_ticks(self) -> None:
        pressed: list[int] = []

        class Counter(Screen):
            def key(self, name: str) -> Move | None:
                pressed.append(1)
                return None

        flow = Flow(Counter())
        for _ in range(1000):
            flow.key("Space")
        self.assertEqual(len(pressed), MOST_INPUTS_A_TICK)
        self.assertEqual(flow.dropped, 1000 - MOST_INPUTS_A_TICK)
        flow.tick(0.016)
        flow.key("Space")
        self.assertEqual(len(pressed), MOST_INPUTS_A_TICK + 1)

    def test_odd_keys_and_points_are_ignored(self) -> None:
        heard: list[Fault] = []
        flow = Flow(Broken("key", "point", "press"), faulted=heard.append)
        for name in ("", "x" * 33, None, 5):
            flow.key(name)  # type: ignore[arg-type]
        for at in (XY(math.nan, 1), XY(1, math.inf), object(), XY(-math.inf, 0)):
            flow.point(at)  # type: ignore[arg-type]
            flow.press(at)  # type: ignore[arg-type]
        self.assertEqual(heard, [])


class LogTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "deep" / NAME

    def fault(self) -> Fault:
        try:
            _ = 1 / 0
        except ZeroDivisionError as error:
            return Fault.of(error, "key('Enter')", "Title", 3.5)
        raise AssertionError("unreachable")

    def test_faults_are_appended_with_their_traceback(self) -> None:
        log = FaultLog(self.path)
        self.assertTrue(log.write(self.fault()))
        log(self.fault())
        text = self.path.read_text(encoding="utf-8")
        summary = "ZeroDivisionError in Title.key('Enter'): division by zero"
        self.assertEqual(text.count(summary), 2)
        self.assertIn("Traceback", text)
        self.assertEqual(log.written, 2)

    def test_a_big_log_is_moved_aside(self) -> None:
        log = FaultLog(self.path, most_bytes=100)
        log.write(self.fault())
        log.write(self.fault())
        self.assertTrue(self.path.with_name(NAME + ".old").exists())
        self.assertEqual(self.path.read_text(encoding="utf-8").count("==="), 1)

    def test_a_log_that_cant_be_written_says_so_and_carries_on(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.mkdir()  # a folder where the file should be
        log = FaultLog(self.path)
        self.assertFalse(log.write(self.fault()))
        self.assertEqual(log.failed, 1)

    def test_huge_and_hostile_errors_are_cut_short(self) -> None:
        class Rude(Exception):
            def __str__(self) -> str:
                raise RuntimeError("won't say")

        def deep(n: int) -> None:
            if n:
                deep(n - 1)
            raise ValueError("x" * 5000)

        try:
            deep(200)
        except ValueError as error:
            fault = Fault.of(error, "tick", "Deep")
        self.assertLessEqual(len(fault.trace), MOST_TRACE + 100)
        self.assertLessEqual(len(fault.message), 600)
        self.assertIn("couldn't be read", Fault.of(Rude(), "tick", "R").message)
        self.assertEqual(Fault("draw", "S", "E", "", "").summary, "E in S.draw")

    def test_the_recovery_screen_shows_the_fault_in_brief(self) -> None:
        long = Fault("tick", "S", "ValueError", "y" * 300, "")
        screen = recovery(long, title="Oops", items=(Item("Again", Back),))
        self.assertLessEqual(len(screen.subtitle), 90)
        self.assertEqual(screen.key("Escape"), Quit())
        self.assertEqual(recovery(long, detail=False).subtitle, "")


SHEET = Sheet("fuzz", (Choice("a", "A", ("x", "y")), Toggle("b", "B"),
                       Steps("c", "C", 0, 10, 1, 5)))  # fmt: skip
KEYS = ("Up", "Down", "Left", "Right", "Enter", "Space", "Escape", "Tab", "W", "A", "S",
        "D", "Backspace", "F13", "Q")  # fmt: skip


def screens(chance: random.Random) -> Screen:
    """Return a random one of menukit's screens, some of them broken."""
    pick = chance.randrange(6)
    if pick == 0:
        items = tuple(Item(str(n), lambda: chance.choice((None, Back(), Push(Screen()),
                      Swap(Screen()), Reset(Screen())))) for n in range(3))  # fmt: skip
        return Menu("M", items)
    if pick == 1:
        return Loading((Line("L"),), chance.uniform(0.1, 2.0), Back)
    if pick == 2:
        return OptionsScreen("O", SHEET.defaults())
    if pick == 3:
        return Broken(*chance.sample(["draw", "tick", "key", "point", "press"], 2))
    return Screen()


class FuzzTests(unittest.TestCase):
    def test_nothing_a_player_does_escapes_the_flow(self) -> None:
        for seed in range(150):
            chance = random.Random(seed)
            flow = Flow(screens(chance))
            for _ in range(400):
                roll = chance.random()
                if roll < 0.35:
                    flow.key(chance.choice(KEYS))
                elif roll < 0.55:
                    at = XY(chance.uniform(-200, 1800), chance.uniform(-200, 1100))
                    flow.press(at) if chance.random() < 0.5 else flow.point(at)
                elif roll < 0.8:
                    flow.tick(chance.choice((0.016, 0.1, 5.0, -1.0, math.nan)))
                elif roll < 0.9:
                    flow.draw(Notes())
                elif roll < 0.95:
                    flow.apply(Push(screens(chance)))
                else:
                    flow.press(XY(math.nan, math.inf))
                if flow.finished:
                    break
            with self.subTest(seed=seed):
                self.assertTrue(flow.finished or 1 <= len(flow.stack) <= MOST_SCREENS)


if __name__ == "__main__":
    unittest.main()
