"""Tests for menukit's screens and their flow, drawn on a sketch that takes notes."""

from __future__ import annotations

import itertools
import sys
import unittest
from pathlib import Path
from unittest import mock

from menukit.flow import Flow
from menukit.loading import Line, Loading, fitful, steady
from menukit.look import PLAIN, Look
from menukit.menu import Item, Menu
from menukit.options import OptionsScreen
from menukit.pieces import Control
from menukit.reading import LINE, Reading
from menukit.screen import Back, Box, Move, Push, Quit, Screen, Stage, Swap
from settingskit.options import Choice, KeyBind, Steps, Toggle
from settingskit.sheet import Sheet
from sketchkit.sketch import XY

sys.path.insert(0, str(Path(__file__).parent))
from menu_sketches import Notes

STAGE = Stage()
SHEET = Sheet("toy", (Choice("theme", "Theme", ("Dark", "Light")), Toggle("full", "Full"),
                      Steps("music", "Music", 0, 100, 10, 50, "%")))  # fmt: skip


def middle(box: Box, across: float = 0.5) -> XY:
    return XY(box.x + box.width * across, box.centre_y)


class PieceTests(unittest.TestCase):
    def test_a_screen_s_controls_are_pieces_where_its_boxes_are(self) -> None:
        items = (Item("Play", Quit), Item("Gone", Quit, enabled=False))
        for screen in (Menu("T", items), OptionsScreen("S", SHEET.defaults(), extra=items)):
            with self.subTest(type(screen).__name__):
                page = screen.layout(STAGE)
                controls = [piece for piece in page.pieces if isinstance(piece, Control)]
                places = [page.box_of(piece.key, STAGE.box) for piece in controls]
                self.assertEqual(places, screen.boxes(STAGE))

    def test_a_button_that_can_t_be_used_does_nothing(self) -> None:
        for screen, focused in (
            (Menu("T", (Item("Play", Quit), Item("Gone", Quit, enabled=False))), 0),
            (OptionsScreen("S", SHEET.defaults(), extra=(Item("Gone", Quit, enabled=False),)), 3),
        ):
            with self.subTest(type(screen).__name__):
                box = screen.boxes(STAGE)[1 if focused == 0 else 3]
                self.assertIsNone(screen.press(middle(box), STAGE))
                self.assertEqual(screen.focus, focused)


class FlowTests(unittest.TestCase):
    def test_moves_push_swap_go_back_and_quit(self) -> None:
        first, second, third = Screen(), Screen(), Screen()
        flow = Flow(first)
        flow.apply(Push(second))
        flow.apply(Swap(third))
        self.assertEqual(flow.stack, [first, third])
        flow.apply(Back())
        self.assertIs(flow.screen, first)
        flow.apply(None)
        flow.apply(Quit(3))
        self.assertEqual((flow.finished, flow.status), (True, 3))
        flow.apply(Push(second))  # nothing more, once quit
        self.assertIs(flow.screen, first)

    def test_back_from_the_last_screen_quits(self) -> None:
        flow = Flow(Screen())
        flow.apply(Back())
        self.assertEqual(flow.status, 0)

    def test_a_plain_screen_does_nothing(self) -> None:
        flow = Flow(Screen())
        flow.tick(1.0)
        flow.key("Enter")
        flow.point(XY(1, 1))
        flow.press(XY(1, 1))
        notes = Notes()
        flow.draw(notes)
        self.assertEqual((flow.finished, notes.marks), (False, []))

    def test_a_finished_flow_answers_nothing(self) -> None:
        pressed: list[str] = []

        def go() -> None:
            pressed.append("go")

        menu = Menu("T", (Item("Go", go),))
        flow = Flow(menu)
        flow.apply(Quit())
        flow.key("Enter")
        flow.press(middle(menu.boxes(STAGE)[0]))
        flow.tick(1.0)
        flow.point(XY(0, 0))
        self.assertEqual(pressed, [])


class MenuTests(unittest.TestCase):
    def make(self) -> tuple[Menu, list[str]]:
        pressed: list[str] = []

        def press(name: str) -> Quit:
            pressed.append(name)
            return Quit()

        items = (Item("Play", lambda: press("play")), Item("Locked", lambda: None, False),
                 Item("Quit", lambda: press("quit")))  # fmt: skip
        return Menu("Title", items, subtitle="Sub", leave=Quit(2)), pressed

    def test_it_draws_the_title_and_buttons(self) -> None:
        menu, _ = self.make()
        notes = Notes()
        menu.draw(notes, STAGE)
        self.assertEqual(notes.words, ["Title", "Sub", "Play", "Locked", "Quit"])

    def test_keys_skip_what_cant_be_pressed(self) -> None:
        menu, pressed = self.make()
        self.assertIsNone(menu.key("Down"))
        self.assertEqual(menu.focus, 2)
        menu.key("Down")
        self.assertEqual(menu.focus, 0)
        menu.key("Up")
        self.assertEqual(menu.key("Enter"), Quit())
        self.assertEqual(pressed, ["quit"])
        self.assertEqual(menu.key("Escape"), Quit(2))
        self.assertIsNone(menu.key("Q"))

    def test_the_pointer_focuses_and_clicks(self) -> None:
        menu, pressed = self.make()
        boxes = menu.boxes(STAGE)
        menu.point(middle(boxes[2]), STAGE)
        self.assertEqual(menu.focus, 2)
        menu.point(middle(boxes[1]), STAGE)  # locked: the focus stays
        self.assertEqual(menu.focus, 2)
        self.assertIsNone(menu.press(XY(1, 1), STAGE))
        self.assertIsNone(menu.press(middle(boxes[1]), STAGE))
        self.assertEqual(menu.press(middle(boxes[0]), STAGE), Quit())
        self.assertEqual(pressed, ["play"])

    def test_the_buttons_sit_on_the_stage(self) -> None:
        menu, _ = self.make()
        for box in menu.boxes(STAGE):
            self.assertTrue(box.y > 0 and box.y + box.height < STAGE.height)

    def test_too_many_for_its_half_start_higher_and_push_the_heading_up(self) -> None:
        few, nine = (
            Menu("Many", tuple(Item(str(n), lambda: None) for n in range(k))) for k in (3, 9)
        )
        boxes = nine.boxes(STAGE)
        self.assertLess(boxes[0].y, few.boxes(STAGE)[0].y)
        self.assertLess(boxes[-1].y + boxes[-1].height, STAGE.height)
        tops = []
        for menu in (few, nine):
            heading = mock.Mock(wraps=PLAIN)
            menu.look = heading
            menu.draw(Notes(), STAGE)
            tops.append(heading.heading.call_args.args[-1])
        self.assertLess(tops[1], tops[0])
        self.assertGreater(tops[1], 48, "the heading is still on the stage")

    def test_many_buttons_shrink_to_fit_on_the_stage(self) -> None:
        from menukit.menu import BUTTON_HEIGHT, LEAST_HEIGHT

        seven = Menu("T", tuple(Item(str(n), lambda: None) for n in range(7)))
        boxes = seven.boxes(STAGE)
        self.assertLess(boxes[0].height, BUTTON_HEIGHT)
        self.assertLessEqual(boxes[-1].y + boxes[-1].height, STAGE.height * 0.92 + 1e-6)
        self.assertGreaterEqual(boxes[0].y, STAGE.height * 0.42 - 1e-6)
        many = Menu("T", tuple(Item(str(n), lambda: None) for n in range(30)))
        self.assertEqual(many.boxes(STAGE)[0].height, LEAST_HEIGHT, "never smaller")
        three = Menu("T", tuple(Item(str(n), lambda: None) for n in range(3)))
        self.assertEqual(three.boxes(STAGE)[0].height, BUTTON_HEIGHT, "as they were")

    def test_escape_goes_back_by_default_and_a_menu_needs_a_button(self) -> None:
        self.assertEqual(Menu("T", (Item("A", lambda: None),)).key("Escape"), Back())
        with self.assertRaises(ValueError):
            Menu("T", (Item("A", lambda: None, False),))


class ReadingTests(unittest.TestCase):
    def test_it_draws_the_title_the_lines_and_back(self) -> None:
        notes = Notes()
        Reading("Records", ("One", "Two"), subtitle="Sub").draw(notes, STAGE)
        self.assertEqual(notes.words, ["Records", "Sub", "One", "Two", "Back"])

    def test_keys_and_back_go_back_and_nothing_else_does(self) -> None:
        page = Reading("Records", ("One",), back_label="Done")
        for key in ("Enter", "Space", "Escape"):
            self.assertEqual(page.key(key), Back())
        self.assertIsNone(page.key("Down"))
        self.assertEqual(page.press(middle(page.button(STAGE)), STAGE), Back())
        self.assertIsNone(page.press(XY(1, 1), STAGE))
        notes = Notes()
        page.draw(notes, STAGE)
        self.assertEqual(notes.words[-1], "Done")

    def test_many_lines_or_a_long_one_shrink_to_fit_above_back(self) -> None:
        self.assertEqual(Reading("R", ("Short",)).line_size(STAGE), LINE)
        self.assertEqual(Reading("R", ()).line_size(STAGE), LINE)
        many = Reading("R", tuple(f"Line {n}" for n in range(40)))
        size = many.line_size(STAGE)
        self.assertLess(size, LINE)
        last = many.top(STAGE) + 40 * size * 1.5
        self.assertLessEqual(last, many.button(STAGE).y)
        titled = Reading("R", ("Short",), subtitle="Sub")
        self.assertGreater(titled.top(STAGE), many.top(STAGE), "room for the subtitle")
        long = Reading("R", ("x" * 400,))
        self.assertLessEqual(long.line_size(STAGE) * 0.62 * 400, STAGE.width * 0.9 + 1e-6)


class StretchedOptionsTests(unittest.TestCase):
    def test_a_game_can_stretch_a_setting(self) -> None:
        reached = Screen()

        class Stretched(OptionsScreen):
            def step(self, key: str, by: int) -> Move | None:
                if by > 0 and self.settings[key] == "y":
                    return Push(reached)
                return super().step(key, by)

            def shown(self, key: str) -> str:
                return super().shown(key).upper()

        sheet = Sheet("s", (Choice("a", "A", ("x", "y")),))
        screen = Stretched("S", sheet.defaults())
        self.assertIsNone(screen.key("Right"))
        self.assertEqual(screen.shown("a"), "Y")
        self.assertEqual(screen.key("Enter"), Push(reached))
        stage = Stage()
        box = screen.boxes(stage)[0]
        click = XY(box.x + box.width * 0.9, box.centre_y)
        self.assertEqual(screen.press(click, stage), Push(reached))
        notes = Notes()
        screen.draw(notes, stage)
        self.assertIn("‹  Y  ›", notes.words)


class LookTests(unittest.TestCase):
    def test_long_words_shrink_to_fit(self) -> None:
        from menukit.look import CHARACTER_WIDTH, fitted

        self.assertEqual(fitted("Short", 96, 1440), 96)
        long = "Even the Sorcerer didn't plan for that."
        self.assertLessEqual(fitted(long, 96, 1440) * CHARACTER_WIDTH * len(long), 1440)
        self.assertEqual(fitted("", 40, 100), 40)


class LoadingTests(unittest.TestCase):
    def test_it_takes_its_time_then_moves_on_once(self) -> None:
        after = Screen()
        loading = Loading((Line("Game Loading", 80, bold=True), Line("Go away")), 3.0,
                          lambda: Swap(after))  # fmt: skip
        flow = Flow(loading)
        for _ in range(29):
            flow.tick(0.1)
        self.assertIs(flow.screen, loading)
        self.assertAlmostEqual(loading.progress, 29 / 30)
        flow.key("Enter")  # keys don't hurry it
        flow.press(XY(800, 450))
        self.assertIs(flow.screen, loading)
        flow.tick(0.2)
        self.assertIs(flow.screen, after)
        self.assertIsNone(loading.tick(1.0))

    def test_it_draws_its_words_and_the_bar_on_black(self) -> None:
        loading = Loading((Line("Game Loading"), Line("Leave")), 2.0, Back)
        loading.tick(1.0)
        notes = Notes()
        loading.draw(notes, STAGE)
        self.assertEqual(notes.words, ["Game Loading", "Leave"])
        boxes = [what for kind, what in notes.marks if kind == "box"]
        self.assertEqual(boxes, [(900, notes.colours.track), (450, notes.colours.primary)])
        self.assertEqual(loading.backdrop, "#000000")

    def test_no_bar_and_no_time(self) -> None:
        notes = Notes()
        Loading((Line("Hi"),), 1.0, Back, bar=False).draw(notes, STAGE)
        self.assertEqual(notes.marks, [("text", "Hi")])
        with self.assertRaises(ValueError):
            Loading((), 0, Back)

    def test_a_steady_pace(self) -> None:
        self.assertEqual([steady(n) for n in (-1, 0.25, 2)], [0.0, 0.25, 1.0])

    def test_a_fitful_pace_lurches_only_forward_and_ends_full(self) -> None:
        pace = fitful(7)
        shares = [pace(n / 200) for n in range(201)]
        self.assertEqual(shares, sorted(shares))
        self.assertEqual((shares[0], shares[-1]), (0.0, 1.0))
        self.assertLess(max(shares[:-1]), 1.0)
        self.assertGreater(len(set(shares)), 10)
        flats = sum(1 for a, b in itertools.pairwise(shares) if a == b)
        self.assertGreater(flats, 50)  # it stalls
        self.assertEqual(shares, [fitful(7)(n / 200) for n in range(201)])


class OptionsTests(unittest.TestCase):
    def make(self) -> tuple[OptionsScreen, list[str]]:
        pressed: list[str] = []
        settings = SHEET.defaults()

        def reset() -> None:
            pressed.append("reset")
            settings.reset()

        extra = (Item("Reset", reset),
                 Item("Hidden", lambda: Quit(), False))  # fmt: skip
        return OptionsScreen("Settings", settings, extra=extra), pressed

    def test_it_draws_each_setting_and_the_buttons(self) -> None:
        screen, _ = self.make()
        notes = Notes()
        screen.draw(notes, STAGE)
        self.assertEqual(notes.words, ["Settings", "Theme", "‹  Dark  ›", "Full",
                                       "‹  Off  ›", "Music", "‹  50%  ›", "Reset", "Hidden",
                                       "Back"])  # fmt: skip

    def test_arrows_change_the_focused_setting(self) -> None:
        screen, _ = self.make()
        settings = screen.settings
        screen.key("Right")
        self.assertEqual(settings["theme"], "Light")
        screen.key("Down")
        screen.key("Enter")
        self.assertTrue(settings["full"])
        screen.key("S")
        screen.key("A")
        self.assertEqual(settings["music"], 40)
        self.assertIsNone(screen.key("Q"))

    def test_buttons_press_and_escape_goes_back(self) -> None:
        screen, pressed = self.make()
        screen.key("Up")
        self.assertEqual(screen.key("Enter"), Back())
        screen.key("Up")
        self.assertIsNone(screen.key("Enter"))  # Hidden can't be pressed
        screen.key("Up")
        screen.key("Space")
        screen.key("Left")  # not a setting: nothing to step
        self.assertEqual(pressed, ["reset"])
        self.assertEqual(screen.settings.values, SHEET.defaults().values)
        self.assertEqual(screen.key("Escape"), Back())

    def test_clicks_step_a_value_back_or_on(self) -> None:
        screen, _ = self.make()
        music = screen.boxes(STAGE)[2]
        screen.press(middle(music, 0.6), STAGE)
        self.assertEqual(screen.settings["music"], 40)
        screen.press(middle(music, 0.9), STAGE)
        screen.press(middle(music, 0.9), STAGE)
        self.assertEqual(screen.settings["music"], 60)
        screen.press(middle(music, 0.2), STAGE)  # the label: focus only
        self.assertEqual((screen.settings["music"], screen.focus), (60, 2))
        self.assertIsNone(screen.press(XY(1, 1), STAGE))
        back = screen.boxes(STAGE)[-1]
        screen.point(middle(back), STAGE)
        self.assertEqual(screen.focus, screen.count - 1)
        screen.point(XY(1, 1), STAGE)
        self.assertEqual(screen.press(middle(back), STAGE), Back())

    def test_a_binding_listens_and_takes_the_next_key(self) -> None:
        sheet = Sheet("keys", (KeyBind("use", "Use", "E"), KeyBind("dash", "Dash", "Shift")))
        screen = OptionsScreen("Controls", sheet.defaults(), reserved=frozenset({"Space"}))
        settings = screen.settings
        screen.key("Right")  # not stepped
        self.assertEqual(settings["use"], "E")
        screen.key("Enter")
        self.assertEqual(screen.listening, "use")
        notes = Notes()
        screen.draw(notes, STAGE)
        self.assertIn("Press a key…", notes.words)
        self.assertIn("[  Shift  ]", notes.words)
        screen.key("Space")  # reserved: still listening
        self.assertEqual((settings["use"], screen.listening), ("E", "use"))
        screen.key("Down")  # bound, even a key that moves the focus
        self.assertEqual((settings["use"], screen.listening, screen.focus), ("Down", None, 0))
        screen.key("Enter")
        screen.key("Escape")  # stops listening, unchanged; and doesn't go back
        self.assertEqual((settings["use"], screen.listening), ("Down", None))

    def test_a_key_bound_elsewhere_swaps(self) -> None:
        sheet = Sheet("keys", (KeyBind("use", "Use", "E"), KeyBind("dash", "Dash", "Shift")))
        screen = OptionsScreen("Controls", sheet.defaults())
        dash = screen.boxes(STAGE)[1]
        screen.press(middle(dash, 0.2), STAGE)  # a click anywhere on its row listens
        self.assertEqual(screen.listening, "dash")
        screen.key("E")
        self.assertEqual((screen.settings["dash"], screen.settings["use"]), ("E", "Shift"))
        screen.press(middle(dash), STAGE)
        screen.press(middle(screen.boxes(STAGE)[-1]), STAGE)  # elsewhere: stops listening
        self.assertIsNone(screen.listening)

    def test_every_row_and_button_is_on_the_stage(self) -> None:
        screen, _ = self.make()
        self.assertLess(screen.boxes(STAGE)[-1].y + 84, STAGE.height)

    def test_many_rows_are_squeezed_to_fit(self) -> None:
        sheet = Sheet("many", tuple(KeyBind(f"k{n}", f"Key {n}", str(n)) for n in range(9)))
        screen = OptionsScreen("Controls", sheet.defaults())
        boxes = screen.boxes(STAGE)
        self.assertLess(boxes[-1].y + boxes[-1].height, STAGE.height)
        self.assertLess(boxes[0].height, 72)
        self.assertTrue(all(a.y + a.height < b.y for a, b in itertools.pairwise(boxes)))
        few, _ = self.make()
        self.assertEqual(few.boxes(STAGE)[0].height, 72, "a few: as tall as ever")


class Telling(Look):
    """A look that notes what it's asked to draw, and when."""

    def __init__(self) -> None:
        self.drawn: list[tuple[str, str, float]] = []

    def behind(self, sketch: object, stage: Stage) -> None:
        self.drawn.append(("behind", "", self.clock))

    def heading(self, sketch: object, stage: Stage, title: str, subtitle: str, top: float) -> None:
        self.drawn.append(("heading", title, self.clock))

    def button(self, sketch: object, box: Box, label: str, *, focused: bool = False,
               enabled: bool = True) -> None:  # fmt: skip
        self.drawn.append(("button", label, self.clock))

    def row(self, sketch: object, box: Box, label: str, value: str, *,
            focused: bool = False) -> None:  # fmt: skip
        self.drawn.append(("row", label, self.clock))


class GameLookTests(unittest.TestCase):
    def test_a_flow_s_look_draws_its_screens_with_the_time(self) -> None:
        told = Telling()
        flow = Flow(Menu("Title", (Item("Play", Quit), Item("Settings", Back))), look=told)
        flow.tick(0.25)
        flow.draw(Notes())  # type: ignore[arg-type]
        self.assertEqual(
            told.drawn,
            [("behind", "", 0.25), ("heading", "Title", 0.25), ("button", "Play", 0.25),
             ("button", "Settings", 0.25)],
        )  # fmt: skip

    def test_screens_pushed_take_the_flow_s_look_and_rows_are_its_too(self) -> None:
        told = Telling()
        settings = OptionsScreen("Settings", SHEET.defaults())
        flow = Flow(Menu("Title", (Item("Settings", lambda: Push(settings)),)), look=told)
        flow.key("Enter")
        flow.draw(Notes())  # type: ignore[arg-type]
        kinds = {kind for kind, _words, _when in told.drawn}
        self.assertEqual(kinds, {"behind", "heading", "row", "button"})
        self.assertIs(settings.look, told)

    def test_a_screen_s_own_look_stays_and_none_is_the_plain_look(self) -> None:
        own, flows = Telling(), Telling()
        menu = Menu("Title", (Item("Play", Quit),))
        menu.look = own
        Flow(menu, look=flows).draw(Notes())  # type: ignore[arg-type]
        self.assertTrue(own.drawn)
        self.assertFalse(flows.drawn)
        plain = Notes()
        Flow(Menu("Title", (Item("Play", Quit),))).draw(plain)  # type: ignore[arg-type]
        self.assertIn("Title", plain.words, "the plain look as ever")


if __name__ == "__main__":
    unittest.main()
