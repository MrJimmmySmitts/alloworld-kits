"""Tests for the toolkit-free core: the spec, a play, and the records."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime
from typing import Any

from shell_toy import Toy, spec

from arcadekit.core import Control, Stick
from arcadekit.vector import Vec
from arcadeshell.play import DEAD_ZONE, DESKTOP, PHONE, Play, along, lean
from arcadeshell.records import (
    NO_TIME,
    Row,
    after_game,
    browsing,
    record_text,
    shows_after,
)
from arcadeshell.spec import join_variant, shut_variants, split_variant
from recordkit.board import Board
from recordkit.entry import Entry
from recordkit.ranking import Ranking
from recordkit.words import NO_DATE
from sketchkit.camera import CLICKABLE, TAPPABLE

MODES = (("standard", "Standard"), ("zen", "Zen"), ("", "Hardcore"))


def overview(sketch: object, game: object, seen: tuple[float, float, float, float]) -> None:
    """Draw nothing: a map's spec needs one."""


def toy(play: Play) -> Toy:
    """Return the play's game, as the toy it is."""
    assert isinstance(play.game, Toy)
    return play.game


def sized(play: Play) -> Play:
    play.width, play.height = 124.0, 124.0  # 12 pixels a unit, with a 2-pixel margin
    return play


class SpecTests(unittest.TestCase):
    def test_a_variant_that_isnt_the_games_falls_back_to_its_first(self) -> None:
        toy = spec()
        self.assertEqual(toy.variant_or_first("hard"), "hard")
        self.assertEqual(toy.variant_or_first("nightmare"), "easy")
        self.assertEqual(toy.variant_or_first(None), "easy")
        self.assertEqual(spec(variants=()).variant_or_first("x"), "")

    def test_a_variant_and_mode_are_joined_and_a_mode_keyed_empty_leaves_it_alone(self) -> None:
        self.assertEqual(join_variant("hard", "zen"), "hard.zen")
        self.assertEqual(join_variant("hard", ""), "hard", "an old key keeps its records")
        self.assertEqual(split_variant("hard.zen"), ("hard", "zen"))
        self.assertEqual(split_variant("hard"), ("hard", ""))

    def test_with_modes_the_first_is_the_first_variant_in_the_first_mode(self) -> None:
        toy = spec(modes=MODES)
        self.assertEqual(toy.first_variant(), "easy.standard")
        self.assertEqual(toy.variant_or_first("hard.zen"), "hard.zen")
        self.assertEqual(toy.variant_or_first("hard"), "hard", "Hardcore, the old key")
        self.assertEqual(toy.variant_or_first("hard.nightmare"), "easy.standard")
        self.assertEqual(toy.variant_or_first("vast.zen"), "easy.standard")
        self.assertEqual(spec(variants=(), modes=MODES).variant_or_first(".zen"), ".zen")


class PlayTests(unittest.TestCase):
    def test_a_game_is_made_from_the_seed_variant_and_player(self) -> None:
        play = Play(spec(), seed=5, variant="hard", player=7)
        self.assertIsInstance(play.game, Toy)
        self.assertEqual((play.game.seed, toy(play).variant, toy(play).player), (5, "hard", 7))
        self.assertIsInstance(Play(spec()).seed, int, "a random seed if none")

    def test_the_clock_moves_it_on_in_steps_unless_paused(self) -> None:
        play = Play(spec(), seed=1)
        play.press(Control.UP)  # (not a scoring key, but it starts the game)
        self.assertTrue(play.tick(0.1))
        moved = play.game.ticks
        play.set_paused(True)
        self.assertFalse(play.tick(1.0))
        self.assertEqual(play.game.ticks, moved, "time stands still")
        self.assertFalse(play.game.held(Control.UP), "pausing lets go")

    def test_a_game_not_being_played_cant_be_paused(self) -> None:
        play = Play(spec(), seed=1)
        play.set_paused(True)
        self.assertFalse(play.paused, "it hasn't started")

    def test_the_notes_say_how_to_start_paused_and_over(self) -> None:
        play = Play(spec(ready="Go!"), seed=1)
        self.assertEqual(play.note(), "Go!")
        play.press(Control.UP)
        self.assertEqual(play.note(), "")
        play.set_paused(True)
        self.assertEqual(play.note(), "Paused · click to resume")
        play.set_paused(False)
        play.press(Control.RIGHT)
        play.release(Control.RIGHT)
        play.press(Control.RIGHT)
        play.release(Control.RIGHT)
        play.press(Control.RIGHT)
        self.assertEqual(play.note(), DESKTOP.over)
        self.assertTrue(play.just_over)
        self.assertFalse(play.just_over, "reported once")
        quiet = sized(Play(spec(over_banner=False), seed=1))
        quiet.click(62, 62)
        quiet.click(62, 62)
        self.assertTrue(quiet.game.over)
        self.assertEqual(quiet.note(), "", "the field left in sight")

    def test_a_game_can_say_its_own_words_in_the_banner(self) -> None:
        def says(game: Toy) -> str:
            return "Locked" if game.variant == "hard" else ""

        play = sized(Play(spec(ready="Go!", says=says, zooms=True), seed=1, variant="hard"))
        play.zoom(0.1, 0, 0)
        self.assertEqual(play.note(), "Locked", "before how to start, and before zooming in")
        play.set_paused(True)
        self.assertEqual(play.note(), "Locked", "it hasn't started, so it isn't paused")
        self.assertEqual(Play(spec(ready="Go!", says=says), seed=1, variant="easy").note(), "Go!")

    def test_the_variants_that_wont_open_are_asked_of_a_game_made_at_each(self) -> None:
        modes = (("standard", "Standard"), ("zen", "Zen"))
        asked: list[str] = []

        def shut(game: Toy) -> bool:
            asked.append(game.variant)
            return game.variant.startswith("hard")

        self.assertEqual(shut_variants(spec(shut=shut), None, "easy"), frozenset({"hard"}))
        asked.clear()
        self.assertEqual(shut_variants(spec(shut=shut, modes=modes), None, "easy.zen"),
                         frozenset({"hard"}))  # fmt: skip
        self.assertEqual(asked, ["easy.zen", "hard.zen"], "in the mode being played")
        self.assertEqual(shut_variants(spec(), None, "easy"), frozenset(), "no shut: all open")

    def test_on_the_phone_the_notes_are_for_fingers(self) -> None:
        play = Play(spec(ready="Press", touch_ready="Tap", restarts=True), seed=1, touch=True)
        self.assertEqual(play.note(), "Tap")
        sized(play).tap(60, 60)
        self.assertEqual(play.note(), "")
        sized(play).tap(60, 60)
        self.assertEqual(play.note(), PHONE.over_tap)
        self.assertTrue(play.restarting)

    def test_a_click_reaches_the_game_in_its_units_only_on_it(self) -> None:
        play = sized(Play(spec(), seed=1))
        self.assertFalse(play.click(1, 1), "in the margin")
        self.assertTrue(play.click(62, 62, alt=True))
        ((x, y, alt),) = toy(play).clicks
        self.assertAlmostEqual(x, 5.0, places=1)
        self.assertAlmostEqual(y, 5.0, places=1)
        self.assertTrue(alt)

    def test_a_paused_game_takes_no_clicks_aims_or_presses(self) -> None:
        play = sized(Play(spec(), seed=1))
        play.press(Control.UP)
        play.set_paused(True)
        self.assertFalse(play.click(62, 62))
        play.aim(62, 62)
        play.press(Control.RIGHT)
        self.assertEqual((play.game.score, toy(play).aims), (0, []))
        play.set_paused(False)
        play.aim(62, 62)
        self.assertEqual(len(toy(play).aims), 1)

    def test_taps_flag_and_holds_uncover_where_the_spec_says(self) -> None:
        play = sized(Play(spec(tap_flags=True), seed=1, touch=True))
        play.tap(62, 62)
        play.hold(62, 62)
        self.assertEqual([alt for _x, _y, alt in toy(play).clicks], [True, False])
        holds = sized(Play(spec(hold_flags=True), seed=1, touch=True))
        holds.tap(62, 62)
        holds.hold(62, 62)
        self.assertEqual([alt for _x, _y, alt in toy(holds).clicks], [False, True])
        plain = sized(Play(spec(), seed=1, touch=True))
        plain.hold(62, 62)
        self.assertEqual(toy(plain).clicks, [], "neither flags: a hold does nothing")
        quiet = sized(Play(spec(taps=False), seed=1, touch=True))
        quiet.tap(62, 62)
        quiet.hold(62, 62)
        self.assertEqual(toy(quiet).clicks, [])

    def test_a_tapped_button_presses_and_lets_go(self) -> None:
        play = Play(spec(), seed=1)
        play.tap_control(Control.RIGHT)
        self.assertEqual(play.game.score, 1)
        self.assertFalse(play.game.held(Control.RIGHT))

    def test_the_strip_steers_and_serves_with_its_ends_against_the_walls(self) -> None:
        self.assertEqual((along(0.0), along(1.0), along(0.5)), (0.0, 1.0, 0.5))
        play = Play(spec(slides=True), seed=1, touch=True)
        play.slide(0.5)
        play.slide_tap(1.0)
        self.assertEqual(toy(play).aims, [(5.0, 10.0)])
        self.assertEqual(toy(play).clicks, [(10.0, 10.0, False)])
        still = Play(spec(), seed=1, touch=True)
        still.slide(0.5)
        still.slide_tap(0.5)
        self.assertEqual((toy(still).aims, toy(still).clicks), ([], []))

    def test_a_thumb_leans_a_stick_past_its_dead_zone(self) -> None:
        self.assertEqual(lean(DEAD_ZONE * 40 * 0.9, 0, 40), Vec(), "inside the dead zone")
        self.assertEqual(lean(40, 0, 40), Vec(1.0, 0.0), "at the edge, all the way")
        self.assertEqual(lean(0, -90, 40), Vec(0.0, -1.0), "past it, no further")
        half = lean(0, 40 * (DEAD_ZONE + (1 - DEAD_ZONE) / 2), 40)
        self.assertAlmostEqual(half.y, 0.5, msg="past the dead zone, the lean grows from nothing")
        self.assertEqual(lean(5, 5, 0), Vec(), "a stick with no reach doesn't lean")

    def test_the_sticks_reach_the_game_where_the_spec_has_them(self) -> None:
        play = Play(spec(sticks=True), seed=1, touch=True)
        play.tilt(Stick.MOVE, 40, 0, 40)
        play.tilt(Stick.AIM, 0, 40, 40)
        self.assertEqual(play.game.steering(), Vec(1.0, 0.0))
        self.assertEqual(play.game.aiming(Vec()), Vec(0.0, 1.0))
        play.let_go_of(Stick.MOVE)
        self.assertEqual(play.game.steering(), Vec(), "the thumb lifted: back to the middle")
        play.game.start()
        play.set_paused(True)
        self.assertEqual(play.game.tilt_of(Stick.AIM), Vec(), "pausing lets the sticks go")
        play.tilt(Stick.AIM, 0, 40, 40)
        self.assertEqual(play.game.tilt_of(Stick.AIM), Vec(), "and a paused game takes none")
        without = Play(spec(), seed=1, touch=True)
        without.tilt(Stick.MOVE, 40, 0, 40)
        self.assertEqual(without.game.steering(), Vec())

    def test_a_game_that_zooms_has_a_camera_finer_for_the_mouse(self) -> None:
        phone = Play(spec(zooms=True), seed=1, touch=True).camera
        desktop = Play(spec(zooms=True), seed=1).camera
        assert phone is not None and desktop is not None
        self.assertEqual((phone.tap, desktop.tap), (TAPPABLE, CLICKABLE))
        self.assertIsNone(Play(spec(), seed=1).camera)
        play = sized(Play(spec(zooms=True), seed=1, touch=True))
        before = play.fit()
        play.zoom(2.0, 62, 62)
        play.pan(-10, 0)
        self.assertGreater(play.fit().scale, before.scale)

    def test_a_game_too_far_out_to_touch_is_drawn_its_distant_way(self) -> None:
        def near(_sketch: Any, _game: Any) -> None: ...
        def far(_sketch: Any, _game: Any) -> None: ...

        zoomed = spec(zooms=True, draw=near, distant=far, look=lambda game: game.score)
        play = sized(Play(zoomed, seed=1, touch=True))
        play.fit()  # (it opens as far in as a finger needs)
        self.assertFalse(play.too_far)
        self.assertIs(zoomed.drawing(too_far=play.too_far), near)
        before = play.look()
        play.zoom(0.01, 62, 62)  # (all the way out: too small to tap)
        self.assertTrue(play.too_far)
        self.assertIs(zoomed.drawing(too_far=play.too_far), far)
        self.assertNotEqual(play.look(), before, "the screens redraw as it crosses over")
        self.assertIs(spec(zooms=True, draw=near).drawing(too_far=True), near, "none: as ever")
        finger, mouse = sized(Play(zoomed, seed=1, touch=True)), sized(Play(zoomed, seed=1))
        finger.fit()  # (opening at a finger's size)
        mouse.fit()  # (and the mouse's)
        finger.zoom(20 / TAPPABLE, 62, 62)
        mouse.zoom(20 / CLICKABLE, 62, 62)  # (both at 20 pixels a unit)
        self.assertEqual((finger.fit().scale, mouse.fit().scale), (20, 20))
        self.assertEqual((finger.too_far, mouse.too_far), (True, False), "a mouse is finer")
        self.assertFalse(sized(Play(spec(), seed=1)).too_far, "one that doesn't zoom never is")

    def test_what_the_game_draws_past_its_edge_goes_to_its_camera(self) -> None:
        camera = Play(spec(zooms=True, edge=0.5), seed=1).camera
        assert camera is not None
        self.assertEqual(camera.edge, 0.5)

    def mapped(self, **changes: object) -> Play:
        play = sized(Play(spec(zooms=True, overview=overview, **changes), seed=1, touch=True))
        play.zoom(10.0, 0, 0)  # (zoomed in: a part of it in view)
        return play

    def test_only_a_game_that_zooms_and_draws_a_map_has_one(self) -> None:
        self.assertTrue(self.mapped().has_map)
        plain = sized(Play(spec(zooms=True), seed=1, touch=True))
        plain.show_map(True)
        self.assertFalse(plain.mapping, "no overview: no map")

    def test_a_tap_on_the_map_goes_there_and_closes_it(self) -> None:
        play = self.mapped()
        play.show_map(True)
        self.assertEqual(play.note(), "", "nothing over the map")
        before = play.seen()
        play.pan(30, 30)
        play.zoom(0.5, 0, 0)
        self.assertEqual(play.seen(), before, "the map doesn't drag or zoom")
        x, y = play.map_fit().to_screen(9.0, 9.0)
        play.tap(x, y)
        self.assertFalse(play.mapping)
        left, top, width, height = play.seen()
        self.assertAlmostEqual(left + width / 2, 9.0, delta=1.5)
        self.assertAlmostEqual(top + height / 2, 9.0, delta=1.5)
        self.assertEqual(toy(play).clicks, [], "the tap went to the map, not the game")

    def test_a_click_on_the_map_goes_there_and_a_hold_does_nothing(self) -> None:
        play = self.mapped(tap_flags=True)
        play.show_map(True)
        play.hold(10, 10)
        self.assertTrue(play.mapping)
        self.assertTrue(play.click(62, 62))
        self.assertFalse(play.mapping)
        self.assertEqual(toy(play).clicks, [])

    def test_its_look_says_whether_the_map_is_open(self) -> None:
        play = self.mapped(look=lambda game: game.score)
        closed = play.look()
        play.show_map(True)
        self.assertNotEqual(play.look(), closed)
        self.assertIsNone(sized(Play(spec(), seed=1)).look(), "a spec that doesn't say")

    def test_paused_against_the_clock_hides_the_play(self) -> None:
        play = Play(spec(timed=True), seed=1)
        play.press(Control.UP)
        play.set_paused(True)
        self.assertTrue(play.hidden)
        self.assertFalse(Play(spec(), seed=1).hidden)

    def test_a_timed_game_may_leave_its_pause_in_sight(self) -> None:
        play = Play(spec(timed=True, pause_hides=False, pause_key="Escape"), seed=1)
        play.press(Control.UP)
        play.set_paused(True)
        self.assertFalse(play.hidden)
        self.assertEqual(play.note(), "Paused · click to resume")
        self.assertEqual(Play(spec(), seed=1).spec.pause_label, "Space")

    def test_the_frame_rate_is_counted(self) -> None:
        play = Play(spec(), seed=1)
        for _ in range(30):
            play.tick(1 / 30)
        play.tick(1 / 30)
        self.assertGreater(play.fps, 25)


class RecordsTests(unittest.TestCase):
    def board(self, *games: Entry, timed: bool = False) -> Board:
        return Board.of(games, Ranking.FASTEST if timed else Ranking.HIGHEST)

    def test_a_timed_game_ranks_by_the_fastest_win(self) -> None:
        self.assertIs(spec(timed=True).ranking, Ranking.FASTEST)
        self.assertIs(spec().ranking, Ranking.HIGHEST)

    def test_the_record_is_the_best_score_or_the_fastest_win(self) -> None:
        scores = self.board(Entry(10, 5.0))
        self.assertEqual(record_text(scores, 4), "10")
        self.assertEqual(record_text(scores, 1200), "1,200", "the game on screen")
        self.assertEqual(record_text(self.board(timed=True), 0), NO_TIME)
        times = self.board(Entry(3, 120.0, won=True), Entry(3, 90.0, won=True), timed=True)
        self.assertEqual(record_text(times, 0), "1:30")

    def test_a_win_always_shows_the_records_else_a_place_does(self) -> None:
        self.assertTrue(shows_after(Entry(0, 99.0, won=True), None))
        self.assertTrue(shows_after(Entry(5, 9.0), 3))
        self.assertFalse(shows_after(Entry(5, 9.0), None))

    def test_after_a_game_the_new_one_is_marked(self) -> None:
        at = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)
        game = Entry(0, 75.0, won=True, at=at)
        board, place = self.board(Entry(0, 60.0, won=True), timed=True).with_entry(game)
        shown = after_game(board, game, place, UTC)
        self.assertEqual(shown.heading, "Won! Your 2nd fastest")
        self.assertEqual(
            shown.rows,
            (Row("1st", "1:00", NO_DATE), Row("2nd", "1:15", "16 Dec 2026", new=True)),
        )
        self.assertEqual(shown.note, "")

    def test_a_first_place_is_a_new_record(self) -> None:
        game = Entry(50, 9.0)
        board, place = self.board(Entry(20, 9.0)).with_entry(game)
        self.assertEqual(after_game(board, game, place).heading, "New record!")
        self.assertEqual(after_game(board, game, 2).heading, "Your 2nd best")

    def test_a_win_off_the_board_says_so(self) -> None:
        full = self.board(*(Entry(0, float(n), won=True) for n in range(1, 11)), timed=True)
        game = Entry(0, 3600.0, won=True)
        shown = after_game(full, game, full.place(game))
        self.assertEqual(shown.heading, "Won!")
        self.assertEqual(shown.note, "This game: 1:00:00, not in your top 10")
        self.assertFalse(any(row.new for row in shown.rows))

    def test_browsing_a_board(self) -> None:
        self.assertEqual(browsing(self.board()).note, "No games here yet")
        shown = browsing(self.board(Entry(7, 1.0)))
        self.assertEqual((shown.heading, len(shown.rows), shown.note), ("Your top 10", 1, ""))


if __name__ == "__main__":
    unittest.main()
