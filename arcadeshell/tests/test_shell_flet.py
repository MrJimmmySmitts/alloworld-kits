"""Tests for the phone's game screen (Flet), with a fake page."""

from __future__ import annotations

import unittest
from dataclasses import dataclass, field
from typing import Any
from unittest import mock

try:
    import flet as ft
except ImportError:  # the Flet back end is optional
    ft = None  # type: ignore[assignment]  # (the tests skip)

from shell_toy import App, Draggable, spec

from arcadekit.core import Control, Stick
from arcadekit.vector import Vec
from arcadeshell.spec import GameSpec


def walk(control: object) -> list[object]:
    """Return ``control`` and everything inside it, depth first."""
    found = [control]
    for name in ("content", "controls", "title", "actions"):
        child = getattr(control, name, None)
        for item in child if isinstance(child, list) else [child]:
            if item is not None and not isinstance(item, str):
                found += walk(item)
    return found


def texts(control: object) -> list[str]:
    """Return every piece of text in ``control``."""
    return [n.value for n in walk(control) if ft is not None and isinstance(n, ft.Text)]


def fire(handler: Any) -> None:
    """Call a Flet event handler as the page would (handlers are typed ``... | None``)."""
    handler(None)


def check(control: object) -> None:
    """Run Flet's own checks on ``control`` and what's in it, as a page does on update."""
    for node in walk(control):
        if ft is not None and isinstance(node, ft.BaseControl):
            node._before_update_safe()


@dataclass
class PhoneApp(App):
    """The toy app, on a fake page, with a control of its own beside the name."""

    page: Any = field(default_factory=mock.Mock)
    added: list[Any] = field(default_factory=list)

    def extras(self, spec: GameSpec[Any]) -> list[Any]:
        button = ft.TextButton("Prizes")
        self.added.append(button)
        return [button]


@unittest.skipIf(ft is None, "Flet isn't installed")
class GameScreenTests(unittest.TestCase):
    def screen(self, **changes: Any) -> Any:
        from arcadeshell.flet.screen import GameScreen

        screen = GameScreen(self.host, spec(**changes), seed=2)
        screen.play.width, screen.play.height = 360.0, 360.0
        return screen

    def setUp(self) -> None:
        self.host = PhoneApp(remembered={"toy": "hard"}, best=4)

    def test_it_builds_with_the_apps_controls_and_draws(self) -> None:
        screen = self.screen()
        self.assertEqual(screen.play.variant, "hard")
        self.assertIn("* Toy", texts(screen.control))
        self.assertTrue(self.host.added, "the app's Prizes")
        self.assertNotIn("Tap to score", texts(screen.control), "behind the help")
        check(screen.control)
        screen.start()
        self.host.page.run_task.assert_called_once()
        screen.frame(1 / 60)
        self.assertTrue(any(canvas.shapes for canvas in screen.board.tiles.canvases()))
        self.assertEqual(screen.record.value, "4")
        screen.stop()

    def test_help_pops_up_how_to_play(self) -> None:
        screen = self.screen()
        helper = next(n for n in walk(screen.control) if isinstance(n, ft.IconButton))
        fire(helper.on_click)
        dialog = self.host.page.show_dialog.call_args.args[0]
        self.assertEqual(texts(dialog.content), ["Tap to score"])
        fire(dialog.actions[0].on_click)
        self.host.page.pop_dialog.assert_called_once()

    def test_a_finished_game_and_its_prizes_go_to_the_app(self) -> None:
        screen = self.screen()
        screen.play.tap(180, 180)
        screen.frame(1 / 60)
        self.assertEqual(self.host.prizes, 1)
        screen.play.tap(180, 180)
        screen.frame(1 / 60)
        self.assertEqual(self.host.kept, [("toy", 4, "hard")])
        self.assertIn("Scored 4", self.host.said)
        best = screen.records.best
        self.assertEqual(best.score if best is not None else 0, 4)

    def test_a_win_pops_up_the_records_and_any_other_variants_a_pick_away(self) -> None:
        self.host.best = 0  # nothing played before
        screen = self.screen()
        screen.play.tap(180, 180)
        screen.play.tap(180, 180)
        screen.frame(1 / 60)
        popup = screen.standings
        assert popup is not None
        self.assertIs(self.host.page.show_dialog.call_args.args[0], popup.dialog)
        self.assertEqual(popup.heading.value, "Won! New record!")
        self.assertEqual(
            texts(popup.rows), ["✦ 1st", "4", popup.rows.controls[0].controls[2].value]
        )  # type: ignore[attr-defined]
        popup.pick("easy")
        self.assertEqual(self.host.asked[-1], "easy")
        self.assertEqual(popup.heading.value, "Your top 10")
        self.assertEqual(popup.note.value, "No games here yet")
        popup.pick("hard")
        self.assertEqual(popup.heading.value, "Won! New record!", "back to the game played")
        first = screen.play.game
        fire(popup.dialog.actions[1].on_click)  # Play again
        self.host.page.pop_dialog.assert_called()
        self.assertIsNot(screen.play.game, first)

    def test_a_game_that_sums_itself_up_pops_up_no_records_but_keeps_them(self) -> None:
        screen = self.screen(pops_records=False)
        screen.play.tap(180, 180)
        screen.play.tap(180, 180)
        screen.frame(1 / 60)
        self.assertTrue(screen.play.game.won)
        self.assertIsNone(screen.standings)
        self.assertEqual(len(self.host.kept), 1)

    def test_a_tap_once_its_over_starts_again_where_the_spec_says(self) -> None:
        screen = self.screen(restarts=True)
        screen.play.tap(180, 180)
        screen.play.tap(180, 180)
        first = screen.play.game

        class Tap:
            local_position = mock.Mock(x=180.0, y=180.0)

        screen._tapped(Tap())
        self.assertIsNot(screen.play.game, first)
        self.assertEqual(screen.play.game.score, 2, "and the tap played on")

    def test_a_finger_drags_what_it_first_touched(self) -> None:
        def at(x: float) -> Any:
            return mock.Mock(local_position=mock.Mock(x=x, y=180.0))

        screen = self.screen(make=Draggable, drags=True)
        check(screen.control)
        game = screen.play.game
        screen.touch.on_pan_down(at(180.0))
        screen.touch.on_pan_start(at(200.0))  # (Flutter tells of a drag once it's under way)
        screen.touch.on_pan_update(at(250.0))
        screen.touch.on_pan_end(at(283.2))
        self.assertEqual(game.drags, ["grabbed 5 5", "dropped 8 5"])
        self.assertEqual(len(game.aims), 2)
        screen.touch.on_pan_down(at(180.0))
        screen.touch.on_pan_cancel(None)
        self.assertEqual(len(game.drags), 2, "a tap: nothing was picked up")
        screen.play.set_paused(True)
        screen.touch.on_pan_start(at(200.0))
        self.assertFalse(screen.play.paused, "the touch only carried on")
        self.assertEqual(len(game.drags), 2)

    def test_centred_notes_sit_in_the_middle_of_the_screen_zoomed_or_not(self) -> None:
        import flet.canvas as cv
        from shell_toy import BigToy

        def written_at(screen: Any) -> list[float]:
            screen.frame(1 / 60)
            board = screen.board
            return [shape.y for canvas in [*board.tiles.canvases(), board.overlay]
                    for shape in canvas.shapes
                    if isinstance(shape, cv.Text) and shape.value == "News"]  # fmt: skip

        plain = self.screen(says=lambda _game: "News", centred_notes=True)
        self.assertEqual(written_at(plain), [180.0], "not zoomed: the middle of the screen")
        zoomed = self.screen(says=lambda _game: "News", centred_notes=True, zooms=True,
                             make=BigToy)  # fmt: skip
        zoomed.play.camera.zoom(4.0, 0.0, 0.0)
        self.assertEqual(written_at(zoomed), [180.0], "zoomed: the middle of the screen")
        below = self.screen(says=lambda _game: "News", zooms=True, make=BigToy)
        below.play.camera.zoom(4.0, 0.0, 0.0)
        self.assertNotEqual(written_at(below), [180.0], "otherwise, as ever")

    def test_variants_pause_and_new_game(self) -> None:
        screen = self.screen()
        screen.pick("easy")
        self.assertEqual((screen.play.variant, self.host.remembered["toy"]), ("easy", "easy"))
        screen.play.tap(180, 180)
        screen.toggle_pause()
        self.assertTrue(screen.play.paused)
        self.assertEqual(screen.pause_button.content, "Resume")
        first = screen.play.game
        screen.new_game()
        self.assertIsNot(screen.play.game, first)
        self.assertEqual(screen.play.width, 360.0, "the same play area")

    def test_modes_get_buttons_and_many_variants_a_list(self) -> None:
        modes = (("standard", "Standard"), ("zen", "Zen"), ("", "Hardcore"))
        sizes = tuple((f"s{n}", f"Size {n}") for n in range(6))
        self.host.remembered["toy"] = "s2.zen"
        screen = self.screen(variants=sizes, modes=modes)
        self.assertIsInstance(screen.variants, ft.Dropdown, "six won't fit side by side")
        self.assertEqual((screen.variants.value, screen.modes.selected), ("s2", ["zen"]))
        screen.pick_mode("")
        self.assertEqual(screen.play.variant, "s2", "Hardcore: the size alone")
        screen.pick_variant("s4")
        self.assertEqual(screen.play.variant, "s4", "the mode kept")
        screen.pick_mode("standard")
        self.assertEqual(self.host.remembered["toy"], "s4.standard")
        self.assertEqual((screen.variants.value, screen.modes.selected), ("s4", ["standard"]))
        check(screen.control)
        plain = self.screen()
        self.assertIsInstance(plain.variants, ft.SegmentedButton)
        self.assertIsNone(plain.modes)
        plain.pick_variant("easy")
        self.assertEqual(plain.play.variant, "easy")

    def test_a_variant_that_wont_open_has_a_lock_by_its_name(self) -> None:
        sizes = tuple((f"s{n}", f"Size {n}") for n in range(6))
        shut = {"s4", "s5"}
        screen = self.screen(variants=sizes, shut=lambda game: game.variant in shut)
        assert isinstance(screen.variants, ft.Dropdown)
        locks = [option.leading_icon for option in screen.variants.options]
        self.assertEqual(locks, [None] * 4 + [ft.Icons.LOCK_OUTLINE] * 2)
        shut.discard("s4")
        screen.new_game()
        self.assertIsNone(screen.variants.options[4].leading_icon, "a new game asks again")
        self.assertEqual(screen.variants.options[5].leading_icon, ft.Icons.LOCK_OUTLINE)

    def test_a_figure_of_the_games_own(self) -> None:
        screen = self.screen(status_caption="LIVES", status=lambda game: f"{5 - game.score}/5")
        screen.frame(1 / 60)
        self.assertIn("LIVES", texts(screen.control))
        self.assertEqual(screen.status.value, "5/5")
        self.assertNotIn("LIVES", texts(self.screen().control))

    def test_the_map_is_a_screen_of_its_own_behind_its_button(self) -> None:
        mapped: list[tuple[float, float, float, float]] = []

        def overview(sketch: Any, game: Any, seen: tuple[float, float, float, float]) -> None:
            mapped.append(seen)
            sketch.box(*seen, line="#000000")

        screen = self.screen(zooms=True, overview=overview, look=lambda game: game.score)
        screen.frame(1 / 60)
        self.assertEqual(screen.map_button.content, "Map")
        self.assertEqual(mapped, [], "no map while playing")
        screen.toggle_map()
        self.assertTrue(screen.play.mapping)
        self.assertFalse(screen.board.game.visible, "the game hidden behind it")
        self.assertTrue(screen.board.overlay.shapes, "the map drawn")
        self.assertEqual(screen.map_button.content, "Back to play")
        screen.play.tap(180, 180)
        screen.frame(1 / 60)
        self.assertFalse(screen.play.mapping, "a tap on it goes there")
        self.assertTrue(screen.board.game.visible)
        self.assertEqual(len(mapped), 1, "drawn once, while it was open")
        self.assertIsNone(self.screen().map_button, "only a game with a map has one")

    def test_the_controls_under_the_play_area(self) -> None:
        screen = self.screen(pad=True, slides=True, halves=False)
        self.assertIsNotNone(screen.pad)
        self.assertIsNotNone(screen.strip)
        check(screen.control)
        screen.play.tap_control(Control.RIGHT)
        self.assertEqual(screen.play.game.score, 1)
        halves = self.screen(halves=True)
        self.assertEqual(len(halves.halves), 2)
        zooming = self.screen(zooms=True)
        self.assertIsNotNone(zooming.play.camera)

    def test_thumb_sticks_lean_the_game_and_spring_back(self) -> None:
        from arcadeshell.flet.parts.stick import BASE, REACH

        screen = self.screen(sticks=True)
        self.assertIsNotNone(screen.sticks)
        check(screen.control)
        move, aim = screen.thumb_sticks
        edge = mock.Mock(x=BASE / 2 + REACH * 3, y=BASE / 2)
        move.moved(edge)
        self.assertEqual(screen.play.game.steering(), Vec(1.0, 0.0))
        self.assertEqual(move.knob.left, REACH * 2, "the knob stops at the base's edge")
        aim.moved(mock.Mock(x=BASE / 2, y=BASE / 2 - REACH))
        self.assertEqual(screen.play.game.aiming(Vec()), Vec(0.0, -1.0))
        move.lifted()
        self.assertEqual(screen.play.game.steering(), Vec())
        self.assertEqual((move.knob.left, move.knob.top), (REACH, REACH))
        screen.new_game()
        aim.moved(mock.Mock(x=BASE / 2 + REACH, y=BASE / 2))
        self.assertEqual(screen.play.game.tilt_of(Stick.AIM), Vec(1.0, 0.0), "the new game's")
        self.assertIsNone(self.screen().sticks, "only a game with sticks has them")


@unittest.skipIf(ft is None, "Flet isn't installed")
class StillFrameTests(unittest.TestCase):
    """A game whose spec says how it looks is drawn only when that, or its place, changes."""

    def setUp(self) -> None:
        self.drawn = 0

    def draw(self, sketch: Any, game: Any) -> None:
        self.drawn += 1
        for x in range(int(game.width)):
            sketch.box(x, 0, 1, 1, fill="#00FF00")

    def screen(self, *, looks: bool, zooms: bool = False) -> Any:
        from arcadeshell.flet.screen import GameScreen

        changes: dict[str, Any] = {"draw": self.draw, "zooms": zooms}
        if looks:
            changes["look"] = lambda game: game.score
        screen = GameScreen(PhoneApp(), spec(**changes), seed=2)
        screen.play.width, screen.play.height = 360.0, 360.0
        screen.frame(1 / 60)
        self.drawn = 0
        return screen

    def test_a_still_game_is_not_drawn_again_until_it_changes(self) -> None:
        screen = self.screen(looks=True)
        for _ in range(5):
            screen.frame(1 / 60)
        self.assertEqual(self.drawn, 0, "still: nothing drawn")
        screen.play.tap_control(Control.RIGHT)
        screen.frame(1 / 60)
        screen.frame(1 / 60)
        self.assertEqual(self.drawn, 1, "drawn once for the change")
        screen.play.width = 300.0
        screen.frame(1 / 60)
        self.assertEqual(self.drawn, 2, "and once for a new size")

    def test_a_game_that_does_not_say_is_drawn_every_frame(self) -> None:
        screen = self.screen(looks=False)
        for _ in range(3):
            screen.frame(1 / 60)
        self.assertEqual(self.drawn, 3)

    def test_a_short_drag_moves_the_tiles_and_a_long_one_draws(self) -> None:
        screen = self.screen(looks=True, zooms=True)
        camera = screen.play.camera
        camera.zoom(3.0, 0.0, 0.0)
        for _ in range(10):  # (the tiles out of sight drawn, a frame at a time)
            screen.frame(1 / 60)
        self.drawn = 0
        board = screen.board
        left = board.tiles.control.left
        screen.play.pan(-5, 0)
        self.assertEqual(board.draw(screen.play), [board.control], "only moved, as one")
        self.assertEqual(self.drawn, 0, "within the margin: not drawn")
        self.assertNotEqual(board.tiles.control.left, left)
        for _ in range(20):
            screen.play.pan(-20, 0)
            screen.frame(1 / 60)
        self.assertGreaterEqual(self.drawn, 1, "past the margin: drawn")
        self.assertLess(self.drawn, 20, "but not every frame")

    def test_a_pinch_stretches_the_tiles_then_swaps_in_ones_drawn_at_its_scale(self) -> None:
        screen = self.screen(looks=True, zooms=True)
        screen.play.camera.zoom(3.0, 0.0, 0.0)
        for _ in range(10):
            screen.frame(1 / 60)
        board = screen.board
        front = board.tiles
        self.drawn = 0
        for _ in range(5):  # (pinching: the scale changes every frame)
            screen.play.zoom(0.95, 100, 100)
            self.assertEqual(board.draw(screen.play), [board.control], "only stretched")
        self.assertEqual(self.drawn, 0, "mid-pinch: not drawn")
        self.assertIsNotNone(front.control.scale, "stretched to the new scale")
        for _ in range(40):  # (held still: drawn behind, then swapped)
            screen.frame(1 / 60)
        self.assertEqual(self.drawn, 1, "drawn once, at the pinch's end")
        self.assertIsNot(board.tiles, front, "the tiles drawn behind are in front")
        self.assertTrue(board.tiles.control.visible)
        self.assertFalse(front.control.visible)
        self.assertIsNone(board.tiles.control.scale, "drawn at the scale shown")

    def test_after_a_pinch_what_is_bigger_than_a_tile_is_sent_at_its_scale(self) -> None:
        def rimmed(sketch: Any, game: Any) -> None:
            sketch.box(-0.5, -0.5, game.width + 1, game.height + 1, fill="#AA8800")  # (a rim)

        screen = self.screen(looks=True, zooms=True)
        screen.spec = screen.board.spec = spec(draw=rimmed, zooms=True, look=lambda g: g.score)
        board = screen.board
        sent: list[Any] = list(board.draw(screen.play))
        screen.play.camera.zoom(3.0, 0.0, 0.0)
        for _ in range(40):
            sent += board.draw(screen.play)
        front = board.tiles
        for _ in range(5):
            screen.play.zoom(0.95, 100, 100)
            sent += board.draw(screen.play)
        for _ in range(40):
            sent += board.draw(screen.play)
        self.assertIsNot(board.tiles, front, "swapped in")
        below = board.tiles.canvases()[0]
        self.assertTrue(below.shapes, "the rim is under the tiles")
        self.assertIn(below, sent, "and sent to the phone, not left as it was")

    def test_the_map_isnt_drawn_while_the_game_is_dragged(self) -> None:
        mapped: list[int] = []
        screen = self.screen(looks=True, zooms=True)
        screen.spec = screen.board.spec = spec(
            draw=self.draw, zooms=True, look=lambda game: game.score,
            overview=lambda sketch, game, seen: mapped.append(1),
        )  # fmt: skip
        screen.play.camera.zoom(3.0, 0.0, 0.0)
        for _ in range(10):
            screen.play.pan(-20, 0)
            screen.frame(1 / 60)
        self.assertEqual(mapped, [], "a drag costs the game's canvas only")


@unittest.skipIf(ft is None, "Flet isn't installed")
class ClockTests(unittest.TestCase):
    def test_late_wake_ups_are_made_up_so_it_keeps_sixty_a_second(self) -> None:
        import asyncio

        from arcadeshell.flet.parts import clock
        from arcadeshell.flet.screen import GameScreen

        screen = GameScreen(PhoneApp(), spec(), seed=2)
        screen.play.width, screen.play.height = 360.0, 360.0
        now = [100.0]
        frames: list[float] = []

        async def late_sleep(seconds: float) -> None:
            now[0] += seconds + 0.0035  # every wake-up comes 3.5 ms late, as on a phone

        def counted(seconds: float) -> None:
            frames.append(seconds)
            if len(frames) == 120:
                screen._running = False

        screen._running = True
        with (
            mock.patch.object(clock.time, "perf_counter", lambda: now[0]),
            mock.patch.object(clock.asyncio, "sleep", late_sleep),
            mock.patch.object(screen, "frame", counted),
        ):
            asyncio.run(screen._run())
        self.assertAlmostEqual(120 / sum(frames), 60.0, delta=1.0)

    def test_while_it_runs_what_the_app_made_is_frozen_out_of_collections(self) -> None:
        import gc

        from arcadeshell.flet.screen import GameScreen

        screen = GameScreen(PhoneApp(), spec(), seed=2)
        before = gc.get_freeze_count()
        screen.start()
        self.assertGreater(gc.get_freeze_count(), before, "a full collection skips it")
        screen.stop()
        self.assertEqual(gc.get_freeze_count(), 0, "the game's done with: it can go")


if __name__ == "__main__":
    unittest.main()
