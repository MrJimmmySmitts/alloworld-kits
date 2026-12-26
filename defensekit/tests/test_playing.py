"""Tests for playing a tower defence on its screen: placing, the card, a sale, keys, drawing."""

from __future__ import annotations

import unittest
from dataclasses import replace
from typing import Any, cast

from test_defence import BANK, FIELD, LENDER, ONE, PULSER, SETUP, Heard

from arcadekit.actions import Shoot
from arcadekit.core import Control, Phase, steps
from arcadekit.vector import Vec
from defensekit.attacks import Bolt, Lay
from defensekit.defence import Setup
from defensekit.foes import Ladder, Rank
from defensekit.frame import Shows, upright, wide
from defensekit.look import DefenceLook
from defensekit.news import News, plain
from defensekit.panel import Labels
from defensekit.playing import KEYS, DefenceGame
from defensekit.stats import BoltStats, ShotStats, TrapStats
from defensekit.targeting import Aim
from defensekit.towers import Kind
from defensekit.track import Track
from defensekit.waves import Group, Wave
from hudkit.pieces import Piece
from sketchkit.palette import Palette

ROAD = Track.of([(0, 8), (24, 8)])
SHOWS = Shows(kinds=3)
WIDE, PHONE = wide(24, 16, SHOWS), upright(24, 16, SHOWS)
SPOT = Vec(6, 5)
PLAY = replace(SETUP, coin=1000, says=plain)
HUES = Palette("dark", *(f"#0000{n:02X}" for n in range(19)))


class Drawn:
    """A sketch that notes what's drawn."""

    def __init__(self) -> None:
        self.colours = HUES
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        if name in {"pixels", "points"}:
            return lambda units: units
        return lambda *args, **more: self.calls.append((name, args, more))

    def words(self) -> list[str]:
        """Return all that's written."""
        return [args[2] for name, args, _ in self.calls if name == "text"]

    def colour_of(self, words: str) -> str:
        """Return the colour ``words`` are written in."""
        return next(more["colour"] for name, args, more in self.calls
                    if name == "text" and args[2] == words)  # fmt: skip


def playing(*, phone: bool = False, setup: Setup = PLAY, **more: Any) -> DefenceGame[Any]:
    """Return a game that's begun."""
    frame = PHONE if phone else WIDE
    game: DefenceGame[Any] = DefenceGame(1, setup, frame, frame.laid(ROAD, 1.2, keep=2.0), **more)
    game.start()
    return game


def click(game: DefenceGame[Any], key: str) -> None:
    """Press the piece ``key``, in its middle."""
    at = game.page.box_of(key, game.frame.screen.box).centre
    game.point(at.x, at.y)


def tap(game: DefenceGame[Any], spot: Vec) -> None:
    game.point(spot.x, spot.y)


def seen(game: DefenceGame[Any]) -> Drawn:
    sketch: Any = Drawn()
    game.draw(sketch)
    return cast(Drawn, sketch)


def with_tower(**more: Any) -> DefenceGame[Any]:
    """Return a game with a pulser standing, its card open."""
    game = playing(**more)
    game.place(PULSER, SPOT)
    tap(game, SPOT)
    return game


class PlacingTests(unittest.TestCase):
    def test_a_click_places_the_kind_picked(self) -> None:
        game = playing()
        click(game, "kind 0")
        self.assertIs(game.placing, PULSER)
        tap(game, SPOT)
        self.assertEqual([tower.position for tower in game.battle.towers], [SPOT])
        self.assertIsNone(game.placing)
        self.assertEqual(game.coin, 900)

    def test_the_mouse_shows_where_it_would_go(self) -> None:
        game = playing()
        game.aim(SPOT.x, SPOT.y)
        self.assertIsNone(game.ghost)
        click(game, "kind 0")
        game.aim(SPOT.x, SPOT.y)
        self.assertEqual(game.ghost, SPOT)
        game.aim(26, 5)  # off the field, over the panel
        self.assertIsNone(game.ghost)

    def test_on_a_phone_the_second_tap_places_it_where_the_first_showed(self) -> None:
        heard = Heard()
        game = playing(phone=True, setup=replace(PLAY, says=heard))
        click(game, "kind 0")
        tap(game, SPOT)
        self.assertEqual((game.ghost, game.battle.towers), (SPOT, []))
        self.assertEqual(heard.news[-1], (News.AGAIN, PULSER))
        tap(game, Vec(8.5, 5))  # too far off, and on the road: another first tap
        self.assertEqual((game.ghost, game.battle.towers), (Vec(8.5, 5), []))
        self.assertIs(heard.news[-1][0], News.BLOCKED)
        tap(game, SPOT)
        tap(game, SPOT + Vec(0.8, 0))
        self.assertEqual([tower.position for tower in game.battle.towers], [SPOT])
        self.assertIsNone(game.ghost)

    def test_a_phone_shows_nothing_under_a_mouse(self) -> None:
        game = playing(phone=True)
        click(game, "kind 0")
        game.aim(SPOT.x, SPOT.y)
        self.assertIsNone(game.ghost)

    def test_where_it_cant_go_it_stays_picked(self) -> None:
        game = playing()
        click(game, "kind 0")
        tap(game, Vec(6, 8.5))  # on the road
        self.assertEqual((game.battle.towers, game.placing), ([], PULSER))

    def test_one_not_open_yet_says_so(self) -> None:
        game = playing()
        click(game, "kind 1")
        self.assertIsNone(game.placing)
        self.assertEqual(game.note, plain(News.LOCKED, BANK, game))

    def test_picked_again_it_is_let_go(self) -> None:
        game = playing()
        click(game, "kind 0")
        click(game, "kind 0")
        self.assertIsNone(game.placing)

    def test_the_second_button_lets_go_of_everything(self) -> None:
        game = with_tower()
        click(game, "sell")
        game.point(1, 1, alt=True)
        self.assertEqual((game.picked, game.selling), (None, 0))
        click(game, "kind 0")
        game.aim(6, 11)
        game.point(1, 1, alt=True)
        self.assertEqual((game.placing, game.ghost), (None, None))


class CardTests(unittest.TestCase):
    def test_a_click_opens_a_towers_card_and_one_elsewhere_closes_it(self) -> None:
        game = with_tower()
        self.assertIs(game.picked, game.battle.towers[0])
        tap(game, Vec(12, 13))
        self.assertIsNone(game.picked)
        tap(game, SPOT + Vec(PULSER.radius + 0.15, 0))  # just outside it
        self.assertIsNotNone(game.picked)

    def test_its_buttons_upgrade_it(self) -> None:
        game = with_tower()
        click(game, "path 0")
        click(game, "path 1")
        click(game, "path 1")
        self.assertEqual(game.battle.towers[0].levels, (1, 2))
        self.assertEqual(game.coin, 1000 - 100 - 40 - 40 - 60)

    def test_its_aim_turns(self) -> None:
        game = with_tower()
        tower = game.battle.towers[0]
        first = tower.aim
        self.assertIs(first, Aim.FIRST)
        click(game, "aim")
        self.assertIs(tower.aim, first.next())

    def test_a_sale_asks_and_forgets_it_asked(self) -> None:
        game = with_tower()
        worth = game.battle.towers[0].worth
        click(game, "sell")
        self.assertEqual(game.note, plain(News.SURE, worth, game))
        for _ in range(steps(3.0)):
            game.step()
        click(game, "sell")  # (too late: it asks again)
        self.assertEqual(len(game.battle.towers), 1)
        click(game, "sell")
        self.assertEqual((game.battle.towers, game.picked), ([], None))
        self.assertEqual(game.coin, 900 + worth)

    def test_opening_a_card_forgets_a_sale(self) -> None:
        game = with_tower()
        click(game, "sell")
        tap(game, SPOT)
        self.assertEqual(game.selling, 0)

    def test_picking_a_kind_closes_the_card(self) -> None:
        game = with_tower()
        click(game, "kind 0")
        self.assertIsNone(game.picked)

    def test_its_buttons_do_nothing_with_no_card(self) -> None:
        game = playing()
        game.place(PULSER, SPOT)
        for key in ("path 0", "path 1", "aim", "sell"):
            click(game, key)
        for control in (Control.UP, Control.DOWN, Control.DASH):
            game.press(control)
        game.sell_picked()
        self.assertEqual((game.coin, len(game.battle.towers)), (900, 1))
        self.assertEqual((game.battle.towers[0].levels, game.selling), ((0, 0), 0))

    def test_upright_the_towers_and_the_card_take_turns(self) -> None:
        game = with_tower(phone=True)
        shows = {piece.key for piece in game.page.showing(game)}
        self.assertTrue({"card", "path 0", "sell"} <= shows)
        self.assertFalse({"kind 0", "about", "behind"} & shows)
        tap(game, Vec(12, 13))
        shows = {piece.key for piece in game.page.showing(game)}
        self.assertFalse({"card", "path 0", "sell"} & shows)
        self.assertTrue({"kind 0", "about", "behind"} <= shows)

    def test_a_tower_with_fewer_paths_shows_fewer(self) -> None:
        game = playing()
        game.place(LENDER, SPOT)
        tap(game, SPOT)
        shows = {piece.key for piece in game.page.showing(game)}
        self.assertFalse({"path 0", "path 1"} & shows)
        game.press(Control.UP)  # (nothing to buy)
        self.assertEqual(game.coin, 950)


class ButtonAndKeyTests(unittest.TestCase):
    def test_send_then_auto_then_nothing(self) -> None:
        game = playing()
        click(game, "send")
        self.assertEqual((game.wave, game.fighting, game.auto), (1, True, False))
        click(game, "send")
        self.assertTrue(game.auto)

    def test_speed_and_power(self) -> None:
        game = playing()
        click(game, "speed")
        self.assertTrue(game.fast)
        click(game, "send")
        for _ in range(steps(0.15)):
            game.step()
        self.assertTrue(game.power and game.power.ready)
        click(game, "power")
        self.assertFalse(game.power and game.power.ready)

    def test_with_no_power_there_is_no_button(self) -> None:
        game = playing(setup=replace(PLAY, power=None))
        self.assertNotIn("power", [piece.key for piece in game.page.pieces])

    def test_the_keys_do_what_the_buttons_do(self) -> None:
        game = with_tower()
        for control in (Control.UP, Control.DOWN, Control.DASH, Control.BOOST, Control.ACTION):
            game.press(control)
        tower = game.battle.towers[0]
        self.assertEqual((tower.levels, tower.aim), ((1, 1), Aim.FIRST.next()))
        self.assertEqual((game.fast, game.wave), (True, 1))
        for _ in range(steps(0.15)):
            game.step()
        self.assertTrue(game.power and game.power.ready)
        game.press(Control.USE)
        self.assertFalse(game.power and game.power.ready)
        game.press(Control.ALT)
        self.assertIsNone(game.picked)

    def test_left_and_right_go_through_the_kinds_that_are_open(self) -> None:
        game = playing()
        picked = []
        for control in (Control.RIGHT, Control.RIGHT, Control.RIGHT, Control.LEFT):
            game.press(control)
            game.release(control)
            picked.append(game.placing)
        self.assertEqual(picked, [PULSER, LENDER, PULSER, LENDER])
        game = playing()
        game.press(Control.LEFT)
        self.assertIs(game.placing, LENDER)

    def test_with_none_open_they_do_nothing(self) -> None:
        game = playing(setup=replace(PLAY, kinds=(BANK,)))
        game.press(Control.RIGHT)
        self.assertIsNone(game.placing)

    def test_every_key_does_something(self) -> None:
        self.assertEqual(
            set(KEYS.values()),
            {Control.ACTION, Control.ALT, Control.LEFT, Control.RIGHT, Control.UP, Control.DOWN,
             Control.DASH, Control.BOOST, Control.USE},
        )  # fmt: skip


class DrawingTests(unittest.TestCase):
    def test_the_panel_says_how_it_stands(self) -> None:
        words = seen(playing()).words()
        for said in ("Coin 1,000", "3 waves", "Pulser", "100", "Level 3", "Send wave 1",
                     "Steady", "Roar 0%"):  # fmt: skip
            self.assertIn(said, words)
        self.assertIn("Pick a tower, then a spot", " ".join(words))

    def test_the_card_says_how_the_tower_stands(self) -> None:
        game = with_tower()
        self.assertIn("40  ○○", seen(game).words())
        for path in (0, 0, 1):
            click(game, f"path {path}")
        click(game, "sell")
        words = seen(game).words()
        for said in ("Pulser  ·  beaten 0", "●●", "Done", "●○", "Shut", "Aim: First"):
            self.assertIn(said, words)
        self.assertIn(f"Sure? {game.battle.towers[0].worth}", words)

    def test_a_path_shut_by_the_other_says_so(self) -> None:
        game = with_tower()
        for path in (0, 0, 1, 1):
            click(game, f"path {path}")
        self.assertEqual(game.battle.towers[0].levels, (2, 1))
        self.assertIn("Shut", seen(game).words())

    def test_what_is_too_dear_is_red(self) -> None:
        game = with_tower()
        self.assertEqual(seen(game).colour_of("100"), HUES.amber)
        self.assertEqual(seen(game).colour_of("40  ○○"), HUES.muted)
        for coin, hue in ((100, HUES.amber), (99, HUES.red)):
            game.coin = coin
            self.assertEqual(seen(game).colour_of("100"), hue)
        game.coin = 39
        self.assertEqual(seen(game).colour_of("100"), HUES.red)
        self.assertEqual(seen(game).colour_of("40  ○○"), HUES.red)

    def test_a_tower_with_no_aim_says_so(self) -> None:
        game = playing(setup=replace(PLAY, kinds=(replace(LENDER, aims=False),)))
        game.place(game.setup.kinds[0], SPOT)
        tap(game, SPOT)
        self.assertIn("No aim", seen(game).words())

    def test_a_games_own_labels(self) -> None:
        game = playing(labels=Labels(coin="Gold", hint="Hm.", steady="Slow", fast="Quick"))
        words = seen(game).words()
        self.assertTrue({"Gold 1,000", "Hm.", "Slow"} <= set(words))
        game.fast = True
        self.assertIn("Quick", seen(game).words())

    def test_the_send_button_says_what_it_does_next(self) -> None:
        game = playing()
        game.send()
        self.assertIn("Auto: off", seen(game).words())
        game.auto = True
        self.assertIn("Auto: on", seen(game).words())
        self.assertIn("Wave 1/3", seen(game).words())

    def test_what_a_tower_does_is_written_clear_of_its_name(self) -> None:
        game = playing(setup=replace(PLAY, kinds=(replace(PULSER, words="It pulses."),)))
        click(game, "kind 0")
        tops = {args[2]: (args[1], more["points"]) for name, args, more in seen(game).calls
                if name == "text"}  # fmt: skip
        (name_at, name_size), (words_at, words_size) = tops["Pulser"], tops["It pulses."]
        self.assertGreater(words_at - name_at, (name_size + words_size) * 0.8)

    def test_words_too_long_for_the_card_stop_at_its_foot(self) -> None:
        kind = replace(PULSER, words="far too many words " * 40)
        for phone in (False, True):
            game = playing(phone=phone, setup=replace(PLAY, kinds=(kind,)))
            click(game, "kind 0")
            foot = game.page.box_of("card", game.frame.screen.box).bottom
            lines = [args[1] for name, args, _ in seen(game).calls
                     if name == "text" and "many" in args[2]]  # fmt: skip
            self.assertTrue(lines)
            self.assertLess(max(lines), foot)

    def test_it_ends_with_how_it_went(self) -> None:
        game = playing(setup=replace(PLAY, lives=1, waves=[ONE]))
        self.assertNotIn("Held", " ".join(seen(game).words()))
        game.send()
        for _ in range(steps(10)):
            game.step()
        self.assertIs(game.phase, Phase.OVER)
        words = seen(game).words()
        self.assertIn("Game over", words)
        self.assertIn(f"Held 0 of 1 waves  ·  {game.score:,} points", words)
        self.assertIn(game.note, words)
        self.assertEqual(sum("Send" in said or "Auto" in said for said in words), 0)

    def test_a_match_won_has_no_wave_to_send(self) -> None:
        game = playing(setup=replace(PLAY, waves=[ONE]))
        game.send()
        for _ in range(steps(1.0)):
            game.battle.horde.foes.clear()
            game.step()
        self.assertTrue(game.won)
        self.assertEqual(seen(game).colour_of("Game over"), HUES.muted)

    def test_what_is_over_the_field_lets_a_press_through(self) -> None:
        game = with_tower(setup=replace(PLAY, lives=1, waves=[ONE]))
        game.phase = Phase.OVER
        found = game.page.find(SPOT, game.frame.screen.box, game)
        assert found is not None
        self.assertEqual(found[0].key, "field")

    def test_a_game_may_add_pieces_of_its_own(self) -> None:
        class More(DefenceGame[Any]):
            def pieces(self) -> list[Piece[Any]]:
                return [*super().pieces(), Piece("moon", None, lambda sketch, *_:
                        sketch.text(0, 0, "Moon"))]  # fmt: skip

        game = More(1, PLAY, WIDE, FIELD)
        self.assertIn("Moon", seen(game).words())


class LookTests(unittest.TestCase):
    """The plain look draws everything there can be on a field."""

    def busy(self) -> DefenceGame[Any]:
        """Return a game with every kind of thing on the field."""
        ladder = Ladder([
            Rank("slow", 0.5), Rank("shell", 0.5, toughness=9000, shrugs=frozenset({"x"})),
            Rank("sneak", 0.5, hidden=True),
        ])  # fmt: skip
        kinds = (
            Kind("bow", "Bow", 1, ShotStats(reach=9, wait=0.5), does=Shoot(key="a", name="A")),
            Kind("zap", "Zap", 1, BoltStats(reach=9, wait=0.5, leaps=3, leap=5),
                 does=Bolt(key="b", name="B")),
            Kind("nail", "Nail", 1, TrapStats(reach=9, wait=0.5, foes=9, most=9, lasts=60),
                 does=Lay(key="c", name="C")),
            replace(PULSER, base=replace(PULSER.base, stun_for=2.0, reach=9.0)),
        )  # fmt: skip
        waves = [Wave.of(Group("slow", 3, 0.2), Group("shell", 2, 0.2), Group("sneak", 1))]
        frame = wide(24, 16, Shows(kinds=4))
        setup = Setup(ladder, waves, kinds, lives=77)
        game: DefenceGame[Any] = DefenceGame(1, setup, frame, frame.laid(ROAD, 1.2))
        game.start()
        for n, kind in enumerate(kinds):
            game.place(kind, Vec(3 + 2 * n, 5))
        game.send()
        return game

    def test_each_thing_is_drawn_by_its_own_part(self) -> None:
        asked: set[str] = set()

        class Noting(DefenceLook):
            def __getattribute__(self, name: str) -> Any:
                asked.add(name)
                return super().__getattribute__(name)

        game = self.busy()
        game.look = Noting()
        for _ in range(steps(2)):
            game.step()
            seen(game)
        click(game, "kind 0")
        game.aim(12, 13)
        seen(game)
        parts = {"ground", "trap", "foe", "keep", "tower", "flying", "flash", "ghost", "shape"}
        self.assertLessEqual(parts, asked)

    def test_marks_tell_things_apart(self) -> None:
        game = self.busy()
        for _ in range(steps(1.2)):
            game.step()
        words = seen(game).words()
        for mark in ("B", "Z", "N", "P", "77"):
            self.assertIn(mark, words)
        for foe in game.battle.horde.foes:
            self.assertIn(str(game.battle.horde.strength(foe)), words)

    def test_the_ghost_is_red_where_it_wont_fit(self) -> None:
        game = playing()
        click(game, "kind 0")
        for spot, hue in ((SPOT, HUES.green), (Vec(6, 8.5), HUES.red)):
            game.aim(spot.x, spot.y)
            rings = [more.get("line") for name, args, more in seen(game).calls
                     if name == "circle" and args[1] == PULSER.base.reach]  # fmt: skip
            self.assertEqual(rings, [hue])

    def test_a_picked_towers_reach_is_shown(self) -> None:
        game = with_tower()
        rings = [args for name, args, _ in seen(game).calls if name == "circle" and args[1] == 3]
        self.assertEqual(rings, [(SPOT, 3.0)])

    def test_the_road_stays_on_the_field(self) -> None:
        for phone in (False, True):
            game = playing(phone=phone)
            field = game.frame.field
            for name, args, more in seen(game).calls:
                if name == "line":
                    for end in args[:2]:
                        inside = min(end.x - field.x, end.y - field.y)
                        self.assertGreaterEqual(inside, more["width"] / 2 - 1e-9)


class ReplayTests(unittest.TestCase):
    def test_the_same_presses_play_the_same(self) -> None:
        def played() -> tuple[Any, ...]:
            game = playing(phone=True)
            click(game, "kind 0")
            tap(game, Vec(6, 5))
            tap(game, Vec(6, 5))
            click(game, "send")
            click(game, "send")
            for _ in range(steps(20)):
                game.step()
            return game.coin, game.lives, game.wave, game.score, game.phase, game.ticks

        self.assertEqual(played(), played())


if __name__ == "__main__":
    unittest.main()
