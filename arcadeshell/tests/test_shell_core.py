"""Tests for the toolkit-free core: the spec, a play, and the records."""

from __future__ import annotations

import unittest

from shell_toy import Toy, spec

from arcadekit.core import Control, Stick
from arcadekit.vector import Vec
from arcadeshell.play import DEAD_ZONE, DESKTOP, PHONE, Play, along, lean
from arcadeshell.records import NO_TIME, Records, clock_text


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
        self.assertEqual(play.note(), DESKTOP.paused)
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

    def test_a_game_that_zooms_has_a_camera_on_the_phone_only(self) -> None:
        self.assertIsNotNone(Play(spec(zooms=True), seed=1, touch=True).camera)
        self.assertIsNone(Play(spec(zooms=True), seed=1).camera)
        play = sized(Play(spec(zooms=True), seed=1, touch=True))
        before = play.fit()
        play.zoom(2.0, 62, 62)
        play.pan(-10, 0)
        self.assertGreater(play.fit().scale, before.scale)

    def test_paused_against_the_clock_hides_the_play(self) -> None:
        play = Play(spec(timed=True), seed=1)
        play.press(Control.UP)
        play.set_paused(True)
        self.assertTrue(play.hidden)
        self.assertFalse(Play(spec(), seed=1).hidden)

    def test_the_frame_rate_is_counted(self) -> None:
        play = Play(spec(), seed=1)
        for _ in range(30):
            play.tick(1 / 30)
        play.tick(1 / 30)
        self.assertGreater(play.fps, 25)


class RecordsTests(unittest.TestCase):
    def test_times_read_as_minutes_and_seconds(self) -> None:
        shown = (clock_text(5), clock_text(65.9), clock_text(600))
        self.assertEqual(shown, ("0:05", "1:05", "10:00"))

    def test_the_record_is_the_best_score_or_the_fastest_win(self) -> None:
        records = Records(best=10)
        self.assertEqual(records.text(timed=False, score=4), "10")
        self.assertEqual(records.text(timed=False, score=1200), "1,200", "the game on screen")
        self.assertEqual(records.text(timed=True, score=0), NO_TIME)
        records.note(3, 90.0, won=False)
        self.assertIsNone(records.fastest, "a loss sets no time")
        records.note(3, 90.0, won=True)
        records.note(3, 120.0, won=True)
        self.assertEqual(records.text(timed=True, score=0), "1:30")
        records.note(50, 1.0, won=False)
        self.assertEqual(records.best, 50)


if __name__ == "__main__":
    unittest.main()
