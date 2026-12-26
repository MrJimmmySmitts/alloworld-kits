"""Tests for a whole tower defence: its waves, what it pays, losing and winning, and buying."""

from __future__ import annotations

import unittest
from dataclasses import replace
from typing import Any

from arcadekit.core import Phase, steps
from arcadekit.vector import Vec
from defensekit.attacks import Pulse, Sweep
from defensekit.battle import Field
from defensekit.defence import Defence, Setup
from defensekit.foes import Ladder, Rank
from defensekit.news import News, plain
from defensekit.placing import Blocked
from defensekit.stats import EarnStats, Stats, adds
from defensekit.tiers import Paths, Tier
from defensekit.towers import Kind
from defensekit.track import Track
from defensekit.waves import Group, Wave

LADDER = Ladder(
    [
        Rank("page", 12.0),
        Rank("knight", 12.0, becomes=("page",)),
        Rank("post", 0.0, toughness=1000),
    ]
)
FIELD = Field(Track.of([(0, 5), (6, 5)]), (0, 0, 20, 10))  # half a second from end to end
PULSER = Kind(
    "pulser", "Pulser", 100, Stats(reach=3.0, wait=0.1), does=Pulse(key="ring", name="Ring"),
    paths=Paths(((Tier("More", 40, "", (adds(damage=1),)), Tier("Most", 60)),
                 (Tier("Far", 40), Tier("Farther", 60)))),
)  # fmt: skip
BANK = Kind("bank", "Bank", 50, EarnStats(1.0, gold=30, mends=2), level=3)
LENDER = Kind("lender", "Lender", 50, EarnStats(1.0, interest=0.1))
ONE = Wave.of(Group("page", 1))
SETUP = Setup(
    LADDER, [ONE, Wave.of(Group("knight", 2, 0.1)), ONE], (PULSER, BANK, LENDER),
    lives=5, power=Sweep(key="roar", name="Roar"), recharge=0.25, says=lambda *_: "",
)  # fmt: skip
NEAR, FAR = Vec(3, 3), Vec(15, 5)


def play(seed: int = 1, **changes: Any) -> Defence[Any]:
    """Return a new game of ``SETUP``, changed so."""
    return Defence(seed, replace(SETUP, **changes), FIELD)


def run(game: Defence[Any], seconds: float) -> None:
    for _ in range(steps(seconds)):
        game.step()


def hold(game: Defence[Any]) -> None:
    """Send the next wave, and step till it's over."""
    game.send()
    for _ in range(steps(10.0)):
        if not game.fighting or game.over:
            return
        game.step()
    raise AssertionError("the wave never ended")


class Heard:
    """What a game was told, to say."""

    def __init__(self) -> None:
        self.news: list[tuple[News, Any]] = []

    def __call__(self, news: News, about: Any, game: Defence[Any]) -> str:
        """Note it, and say it plainly."""
        self.news.append((news, about))
        return plain(news, about, game)


class SetupTests(unittest.TestCase):
    def test_a_wave_of_nobody_known_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "wave 2 brings 'pgae'"):
            replace(SETUP, waves=[ONE, Wave.of(Group("pgae", 1))])
        with self.assertRaises(ValueError):
            replace(SETUP, waves=[])


class WaveTests(unittest.TestCase):
    def test_nothing_moves_till_the_first_is_sent(self) -> None:
        game = play()
        run(game, 1)
        self.assertEqual((game.phase, game.ticks, game.wave), (Phase.READY, 0, 0))
        game.send()
        self.assertEqual((game.phase, game.wave, game.fighting), (Phase.PLAYING, 1, True))
        game.send()  # (one's on)
        self.assertEqual((game.wave, game.waves_held), (1, 0))

    def test_a_wave_held_pays_a_little_more_each_time(self) -> None:
        game = play(coin=100)
        game.place(PULSER, NEAR)
        hold(game)
        self.assertEqual((game.coin, game.score, game.waves_held), (102, 26, 1))  # 1 beaten, 101
        hold(game)
        self.assertEqual((game.coin, game.score), (102 + 4 + 102, 26 + 4 + 25))
        self.assertFalse(game.over)

    def test_the_field_is_cleared_when_its_held(self) -> None:
        game = play(coin=100)
        game.place(PULSER, NEAR)
        game.send()
        game.battle.flying.append(_Hangs())
        hold(game)
        self.assertEqual(game.battle.flying, [])

    def test_it_isnt_held_till_theyve_all_come_and_gone(self) -> None:
        game = play(waves=[Wave.of(Group("page", 2, gap=2.0)), ONE])
        game.place(PULSER, NEAR)
        game.send()
        run(game, 1.5)
        self.assertTrue(game.battle.horde.clear and game.fighting)
        run(game, 1.5)
        self.assertFalse(game.fighting)

    def test_auto_sends_the_next_after_a_rest(self) -> None:
        game = play()
        game.place(PULSER, NEAR)
        game.send()
        game.send_or_auto()
        self.assertTrue(game.auto)
        while game.fighting:
            game.step()
        run(game, 1.5 - 1 / 120)
        self.assertEqual((game.wave, game.fighting), (1, False))
        game.step()
        self.assertEqual((game.wave, game.fighting), (2, True))
        game.send_or_auto()
        self.assertFalse(game.auto)

    def test_sending_early_uses_up_the_rest(self) -> None:
        game = play()
        game.place(PULSER, NEAR)
        game.auto = True
        hold(game)
        game.auto = False
        hold(game)  # (well before the rest would have been over)
        run(game, 3)
        self.assertEqual((game.wave, game.fighting), (2, False))

    def test_towers_rest_between_waves(self) -> None:
        game = play()
        tower = game.place(PULSER, NEAR)
        assert tower is not None
        game.start()
        run(game, 0.1)
        self.assertEqual((game.battle.ticks, tower.waiting), (steps(0.1), 0))

    def test_without_auto_it_waits(self) -> None:
        game = play()
        game.place(PULSER, NEAR)
        hold(game)
        run(game, 5)
        self.assertEqual((game.wave, game.fighting), (1, False))

    def test_fast_is_the_same_game_sooner(self) -> None:
        slow, fast = play(), play()
        fast.fast = True
        for game in (slow, fast):
            game.place(PULSER, Vec(5, 3))
            hold(game)
        self.assertEqual((slow.coin, slow.score), (fast.coin, fast.score))
        self.assertAlmostEqual(slow.ticks / fast.ticks, 2.0, delta=0.1)


class _Hangs:
    """In the air for good."""

    def fly(self, battle: Any) -> bool:
        """Stay there."""
        del battle
        return False


class EarningTests(unittest.TestCase):
    def test_what_towers_earn_comes_in_with_the_wave(self) -> None:
        game = play(level=3, coin=1000)
        for kind, spot in ((PULSER, NEAR), (BANK, FAR), (BANK, Vec(15, 8))):
            self.assertIsNotNone(game.place(kind, spot))
        game.lives = 2
        hold(game)
        self.assertEqual(game.coin, 800 + 1 + 101 + 60)
        self.assertEqual(game.lives, 5)  # (mended, no more than it began with)

    def test_interest_is_on_whats_kept_to_a_limit_and_once(self) -> None:
        for coin, interest in ((700, 50), (3000, 120)):
            game = play(coin=coin)
            for kind, spot in ((PULSER, NEAR), (LENDER, FAR), (LENDER, Vec(15, 8))):
                game.place(kind, spot)
            hold(game)
            with self.subTest(coin=coin):
                self.assertEqual(game.coin, coin - 200 + 1 + 101 + interest)


class EndTests(unittest.TestCase):
    def test_whoever_gets_through_costs_a_life_a_layer(self) -> None:
        game = play()
        hold(game)
        self.assertEqual((game.lives, game.leaks, game.over), (4, 1, False))
        self.assertEqual((game.wave, game.waves_held), (1, 1))  # (it still counts as held)

    def test_with_none_left_its_lost(self) -> None:
        heard = Heard()
        game = play(lives=3, says=heard)
        hold(game)
        hold(game)
        self.assertEqual((game.lives, game.over, game.won), (0, True, False))
        self.assertEqual((game.wave, game.waves_held), (2, 1))
        self.assertEqual(heard.news[-1], (News.LOST, 2))
        game.send()
        self.assertEqual(game.wave, 2)

    def test_a_lost_wave_isnt_paid_for_even_the_last(self) -> None:
        game = play(lives=1, waves=[Wave.of(Group("knight", 1))])
        hold(game)
        self.assertEqual((game.over, game.won, game.lives), (True, False, 0))
        self.assertEqual((game.coin, game.score, game.waves_held), (500, 0, 0))

    def test_nothing_moves_once_its_over_fast_or_not(self) -> None:
        for start in (0.0, 1 / 120):  # (so it's lost on the first half of a fast step, or not)
            wave = Wave.of(Group("page", 1, start=start), Group("post", 1))
            slow, fast = play(lives=1, waves=[wave]), play(lives=1, waves=[wave])
            fast.fast = True
            hold(slow)
            hold(fast)
            with self.subTest(start=start):
                self.assertEqual(slow.battle.ticks, fast.battle.ticks)

    def test_holding_the_last_wins_with_a_score_for_each_life_left(self) -> None:
        heard = Heard()
        game = play(says=heard, lives=7)
        game.auto = True
        for _ in range(3):
            hold(game)
        self.assertEqual((game.over, game.won, game.waves_held), (True, True, 3))
        self.assertEqual((game.lives, game.score), (1, 3 * 25 + 10))
        self.assertEqual(heard.news[-1], (News.WON, 3))
        game.send()  # (there are no more)
        self.assertEqual(game.wave, 3)

    def test_the_score_for_winning(self) -> None:
        game = play()
        game.place(PULSER, NEAR)
        for _ in range(3):
            hold(game)
        self.assertEqual((game.won, game.lives), (True, 5))
        self.assertEqual(game.score, 6 + 3 * 25 + 5 * 10)


class BuyingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.heard = Heard()

    def told(self) -> tuple[News, Any]:
        return self.heard.news[-1]

    def test_a_tower_is_paid_for_and_stands_there(self) -> None:
        game = play(coin=100)
        tower = game.place(PULSER, NEAR)
        self.assertEqual((game.battle.towers, game.coin), ([tower], 0))

    def test_one_that_cant_be_placed_costs_nothing_and_says_why(self) -> None:
        game = play(says=self.heard, coin=60)
        for kind, spot, news in (
            (BANK, FAR, (News.LOCKED, BANK)),
            (LENDER, Vec(3, 5), (News.BLOCKED, Blocked.ROAD)),
            (PULSER, NEAR, (News.DEAR, 100)),
        ):
            with self.subTest(news=news):
                self.assertIsNone(game.place(kind, spot))
                self.assertEqual(self.told(), news)
        self.assertEqual((game.coin, game.battle.towers), (60, []))

    def test_tiers_are_bought_if_they_can_be(self) -> None:
        game = play(coin=250, says=self.heard)
        tower = game.place(PULSER, NEAR)
        assert tower is not None
        self.assertTrue(game.upgrade(tower, 0))
        self.assertEqual((game.coin, tower.stats.damage), (110, 2))
        self.assertTrue(game.upgrade(tower, 0))
        self.assertFalse(game.upgrade(tower, 0))
        self.assertEqual(self.told(), (News.TOP, tower))
        self.assertTrue(game.upgrade(tower, 1))
        self.assertFalse(game.upgrade(tower, 1))
        self.assertEqual(self.told(), (News.SHUT, tower))
        self.assertEqual((game.coin, tower.levels), (10, (2, 1)))

    def test_a_tier_too_dear_isnt_bought(self) -> None:
        game = play(coin=139, says=self.heard)
        tower = game.place(PULSER, NEAR)
        assert tower is not None
        self.assertFalse(game.upgrade(tower, 0))
        self.assertEqual((self.told(), game.coin, tower.tiers), ((News.DEAR, 40), 39, 0))

    def test_selling_brings_some_back(self) -> None:
        game = play(coin=140)
        tower = game.place(PULSER, NEAR)
        assert tower is not None
        game.upgrade(tower, 0)
        game.sell(tower)
        self.assertEqual((game.coin, game.battle.towers), (98, []))


class PowerTests(unittest.TestCase):
    WAVES = (Wave.of(Group("post", 1)),)

    def test_it_recharges_only_while_a_waves_on(self) -> None:
        heard = Heard()
        game = play(waves=[*self.WAVES, ONE], says=heard)
        power = game.power
        assert power is not None
        game.start()
        run(game, 1)
        self.assertEqual(power.held, 0)
        game.use_power()
        self.assertEqual(heard.news[-1], (News.RESTING, power))
        game.send()
        run(game, 0.25)
        self.assertTrue(power.ready)
        game.use_power()
        self.assertEqual((game.battle.horde.foes[0].health, power.held), (999, 0))

    def test_it_isnt_wasted_between_waves(self) -> None:
        game = play()
        power = game.power
        assert power is not None
        power.held = power.full
        game.use_power()
        self.assertTrue(power.ready)

    def test_a_game_neednt_have_one(self) -> None:
        game = play(power=None)
        game.send()
        game.use_power()
        run(game, 0.1)
        self.assertIsNone(game.power)


class WordsTests(unittest.TestCase):
    def test_every_news_has_plain_words(self) -> None:
        game = play()
        about = {News.SENT: 2, News.LOCKED: BANK, News.BLOCKED: Blocked.ROAD}
        for news in News:
            with self.subTest(news=news):
                self.assertTrue(plain(news, about.get(news), game))
        self.assertEqual(plain(News.SENT, 2, game), "Wave 2 of 3")
        self.assertEqual(plain(News.LOCKED, BANK, game), "Bank comes at level 3.")
        self.assertEqual(len({plain(News.BLOCKED, why, game) for why in Blocked}), 3)

    def test_its_words_stay_a_while_and_nothing_to_say_leaves_the_last(self) -> None:
        game = play(
            says=lambda news, _about, _game: "Off we go" if news is News.SENT else "",
            said_for=1.0,
            waves=[Wave.of(Group("post", 1))],
        )
        self.assertEqual(game.note, "")
        game.send()
        run(game, 0.5)
        game.tell(News.LEAKED, 1)
        self.assertEqual(game.note, "Off we go")
        run(game, 0.5 - 1 / 120)
        self.assertEqual(game.note, "Off we go")
        game.step()
        self.assertEqual(game.note, "")

    def test_a_leak_is_told_with_what_it_cost(self) -> None:
        heard = Heard()
        game = play(says=heard, waves=[Wave.of(Group("knight", 1)), ONE])
        hold(game)
        self.assertEqual(heard.news, [(News.SENT, 1), (News.LEAKED, 2)])


if __name__ == "__main__":
    unittest.main()
