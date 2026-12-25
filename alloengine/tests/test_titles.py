"""Tests for the menus round a game that fills its window, pressed by their words."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import Any

from alloengine.alone import GameSpec, alone
from alloengine.cards import carried
from alloengine.keeper import Keeper
from alloengine.progress import Progression
from alloengine.screen import Palette
from alloengine.titles import SETTINGS, Titles, Topic
from arcadekit.core import Phase
from arcadeshell.app import PLAY, RESUME, TO_MENU, Frame
from cardkit.five_hundred import FIVE_HUNDRED
from cardkit.machine import Machine
from cardkit.trickgame import TrickGame
from menukit.flow import Flow
from menukit.menu import Menu
from menukit.reading import Reading
from savekit.unfinished import Unfinished

DARK, LIGHT = (Palette(name, *["#112233"] * 19) for name in ("dark", "light"))
QUICK = Machine(FIVE_HUNDRED.scoring, deals=1, leaning=1, sets=1)
SPEC: GameSpec[Any] = GameSpec(
    "toy", "Toy", carried(lambda seed, _v, _p: TrickGame(seed, FIVE_HUNDRED, machine=QUICK)),
    lambda _sketch, _game: None, variants=(("low", "Low"), ("high", "High")),
)  # fmt: skip
KEEPING = Progression(carries_on=True, also=SETTINGS, player=lambda keeper: keeper)


def left_at(keeper: Keeper) -> str:
    """Say where the match left partway was."""
    return f"Left at {keeper.left.variant}" if keeper.left else ""


TITLES = Titles("Toy", (Topic("The cards", ("Tap one.",)),), says=lambda _keeper: "Hello",
                noun="match", leaves=left_at)  # fmt: skip


class KeepingTests(unittest.TestCase):
    keeper: Keeper

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path, self.said = Path(folder.name) / "save.json", list[str]()
        self.done: list[tuple[str, bool]] = []
        self.frame = Frame(
            full_screen=lambda on: self.done.append(("full", on)),
            light=lambda on: self.done.append(("light", on)),
        )
        self.keeper = self.opened()

    def opened(self, progression: Progression = KEEPING) -> Keeper:
        return Keeper(SPEC, progression, self.path, DARK, self.said.append)


class TitlesTests(KeepingTests):
    def labels(self, flow: Flow) -> list[str]:
        """Return the buttons on the screen shown."""
        screen = flow.screen
        assert isinstance(screen, Menu)
        items = screen._make() if hasattr(screen, "_make") else screen.items
        return [item.label for item in items]

    def press(self, flow: Flow, *labels: str) -> Any:
        """Press each button in turn; return the screen then shown."""
        for label in labels:
            screen: Any = flow.screen
            if hasattr(screen, "_make"):
                screen.items = screen._make()
            screen.focus = [item.label for item in screen.items].index(label)
            flow.key("Enter")
            flow.tick(0.01)
        return flow.screen

    def test_a_match_picked_from_the_menu_is_dealt_at_once(self) -> None:
        self.assertIs(SPEC.make(1, "low", self.keeper).phase, Phase.PLAYING)
        self.assertIs(SPEC.make(1, "low", None).phase, Phase.READY)

    def test_the_title_has_all_there_is_and_plays(self) -> None:
        flow = TITLES.title(self.keeper, self.frame)
        self.assertEqual(
            self.labels(flow), ["New match", "How to play", "Records", "Settings", "Quit"]
        )
        self.assertEqual(flow.screen.subtitle, "Hello")  # type: ignore[attr-defined]  # a menu
        self.press(flow, "New match")
        self.assertEqual(flow.status, PLAY)
        self.assertIsNone(self.keeper.carried_on())

    def test_a_phone_has_no_quit_and_no_window_to_set(self) -> None:
        flow = TITLES.title(self.keeper, Frame(touch=True))
        self.assertEqual(self.labels(flow), ["New match", "How to play", "Records"])

    def test_one_left_partway_is_carried_on(self) -> None:
        self.keeper.leave_off(Unfinished("high", 4, (0,)))
        flow = TITLES.title(self.keeper, self.frame)
        self.assertEqual(self.labels(flow)[:2], ["Continue", "New match"])
        self.assertEqual(flow.screen.subtitle, "Left at high")  # type: ignore[attr-defined]  # a menu
        self.press(flow, "Continue")
        self.assertEqual((flow.status, self.keeper.variant(SPEC)), (PLAY, "high"))
        game = SPEC.make(99, "high", self.keeper)
        self.assertEqual((game.seed, game.moves), (4, [0]))
        self.assertEqual(SPEC.make(99, "high", self.keeper).seed, 99, "only the once")

    def test_it_asks_before_one_left_partway_is_replaced(self) -> None:
        self.keeper.leave_off(Unfinished("high", 4, (0,)))
        flow = TITLES.title(self.keeper, self.frame)
        asked = self.press(flow, "New match")
        self.assertEqual(asked.title, "Leave your match?")
        self.press(flow, "Go back")
        self.assertIsNone(flow.status)
        self.press(flow, "New match", "Start a new match")
        self.assertEqual(flow.status, PLAY)
        self.assertIsNone(self.keeper.carried_on())

    def test_starting_at_a_variant_picks_it(self) -> None:
        TITLES.start(self.keeper, "high")
        self.assertEqual(self.opened().variant(SPEC), "high")

    def test_each_topic_is_read(self) -> None:
        read = self.press(TITLES.title(self.keeper, self.frame), "How to play", "The cards")
        assert isinstance(read, Reading)
        self.assertEqual((read.title, read.lines), ("The cards", ("Tap one.",)))

    def test_the_settings_are_kept_and_used_as_it_opens(self) -> None:
        flow = TITLES.title(self.keeper, self.frame)
        self.assertEqual(self.done, [("full", False)], "dark is how it opens")
        self.press(flow, "Settings", "Theme: dark", "Full screen: off")
        self.assertEqual(self.labels(flow), ["Theme: light", "Full screen: on", "Back"])
        self.assertEqual(self.done[1:], [("light", True), ("full", True)])
        self.done.clear()
        TITLES.title(self.opened(), self.frame)
        self.assertEqual(self.done, [("full", True), ("light", True)])

    def test_a_game_that_keeps_no_settings_has_none(self) -> None:
        self.path.unlink(missing_ok=True)
        flow = TITLES.title(self.opened(Progression()), self.frame)
        self.assertNotIn("Settings", self.labels(flow))

    def test_the_pause_menu_goes_on_or_back(self) -> None:
        for label, status in (("Resume", RESUME), ("Back to the menu", TO_MENU)):
            flow = TITLES.pause(self.keeper, self.frame)
            self.press(flow, label)
            self.assertEqual(flow.status, status)
        self.assertEqual(TITLES.pause(self.keeper, self.frame).screen.backdrop, "#D0112233")

    def test_it_goes_round_an_app(self) -> None:
        app = TITLES.round(alone(SPEC, LIGHT, DARK, progression=KEEPING))
        self.assertTrue(app.full_window and app.menu and app.pause_menu)


class CarriedTests(KeepingTests):
    def test_a_match_is_kept_as_it_goes(self) -> None:
        game = SPEC.make(4, "low", self.keeper)
        game.start()
        while not game.my_turn:
            game.step()
        game.bid(None)
        self.assertEqual(self.opened().left, Unfinished("low", 4, tuple(game.moves)))

    def test_one_that_cannot_be_gone_back_to_is_a_new_match(self) -> None:
        self.keeper.leave_off(Unfinished("low", 4, (999,)))
        self.keeper.carry_on()
        game = SPEC.make(7, "low", self.keeper)
        self.assertEqual((game.seed, game.moves, len(self.said)), (7, [], 1))

    def test_with_nobody_to_keep_it_nothing_is(self) -> None:
        self.assertIsNone(SPEC.make(7, "low", None).keep)


if __name__ == "__main__":
    unittest.main()
