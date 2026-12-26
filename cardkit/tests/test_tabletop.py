"""Tests for the table as it's seen and handled: layouts, glides, lights, drags, and drawing."""

from __future__ import annotations

import unittest
from typing import Any, cast

from test_solitaire import FREECELL, KLONDIKE, STOCK, WASTE, begun, column, home, pile

from arcadekit.vector import Vec
from cardkit.cards import Card, Suit, joker
from cardkit.layout import Fanned, Layout, Side, seated
from cardkit.look import CardLook
from cardkit.pieces import Cards
from cardkit.solitaire import TURN, Move, Round
from cardkit.table import Spot
from cardkit.tabletop import DOUBLE, GLIDE, HINT, REFUSED, Light, Tabletop
from hudkit.pieces import Page
from hudkit.place import Box
from sketchkit.palette import Palette
from sketchkit.sketch import XY, Sketch

LIES = {"waste": Side(0.5, shown=3), "column": Fanned(up=0.3, down=0.1)}
ROWS = ("stock waste . home home home home", "column " * 7)
LAYOUT = seated(ROWS, Box(0, 0, 76, 80), gap=Vec(1, 2), ratio=1.5, lies=LIES)
"""Cards 10 by 15, 11 apart; the columns start at 17."""


def topped(piles: dict[Spot, Any], layout: Layout = LAYOUT) -> Tabletop:
    """Return a Klondike table with only ``piles``."""
    return Tabletop(begun(KLONDIKE, piles), layout)


def card(name: str) -> Card:
    """Return the card ``name``."""
    return pile(name).cards[0]


class LayoutTests(unittest.TestCase):
    def test_cards_are_as_big_as_fit_the_longest_row(self) -> None:
        self.assertEqual(LAYOUT.card, Vec(10, 15))
        self.assertEqual(LAYOUT.spots[WASTE], Vec(11, 0))
        self.assertEqual(LAYOUT.spots[home(0)], Vec(33, 0), "past the gap")
        self.assertEqual(LAYOUT.spots[column(6)], Vec(66, 17))
        self.assertNotIn(Spot("."), LAYOUT.spots)

    def test_no_wider_than_they_are_told_and_centred(self) -> None:
        small = seated(ROWS, Box(4, 0, 76, 80), gap=Vec(1, 2), widest=8)
        self.assertEqual(small.card.x, 8)
        self.assertEqual((small.spots[column(0)].x, small.spots[column(6)].x + 8), (11, 73))
        same = seated(ROWS, Box(0, 0, 76, 80), gap=Vec(1, 2), widest=30, ratio=1.5, lies=LIES)
        self.assertEqual(same, LAYOUT, "they'd not fit that wide")

    def test_how_each_kind_lies(self) -> None:
        table = begun(KLONDIKE, {
            STOCK: pile("2C 3C", 2), WASTE: pile("AS 2S 3S 4S 5S"), column(1): pile("9H 8S 7H", 1),
        }).now  # fmt: skip
        self.assertEqual(LAYOUT.corners(table, STOCK), [Vec(0, 0)] * 2)
        self.assertEqual([at.x for at in LAYOUT.corners(table, WASTE)], [11, 11, 11, 16, 21])
        self.assertEqual([at.y for at in LAYOUT.corners(table, column(1))], [17, 18.5, 23])
        self.assertEqual(LAYOUT.reach(table, column(1)), Box(11, 17, 10, 21))
        self.assertEqual(LAYOUT.reach(table, column(2)), Box(22, 17, 10, 15))
        self.assertEqual(LAYOUT.reach(table, WASTE), Box(11, 0, 10, 15))

    def test_a_long_column_stays_above_the_foot(self) -> None:
        table = begun(KLONDIKE, {column(0): pile("KH QS " * 9)}).now
        self.assertAlmostEqual(LAYOUT.corners(table, column(0))[-1].y, 80 - 15)


class GlideTests(unittest.TestCase):
    def setUp(self) -> None:
        self.top = topped({column(0): pile("KC 9H", 1), column(1): pile("10S")})
        self.move = Move(column(0), 1, column(1))

    def test_a_card_is_moved_at_once_and_seen_on_its_way(self) -> None:
        was = self.top.where()[card("9H")]
        self.assertTrue(self.top.do(self.move))
        self.assertEqual(self.top.table[column(1)], pile("10S 9H"))
        self.assertEqual((self.top.where()[card("9H")], self.top.moving), (was, {card("9H")}))
        for _ in range(GLIDE):
            self.assertEqual(self.top.changes, 1)
            self.top.step()
        self.assertEqual((self.top.gliding, self.top.changes), (set(), 2))
        self.assertEqual(self.top.where()[card("9H")], Vec(11, 21.5))

    def test_one_moved_again_goes_on_from_where_it_is(self) -> None:
        self.top.do(self.move)
        self.top.step()
        midway = self.top.where()[card("9H")]
        self.assertTrue(self.top.undo())
        self.assertEqual(self.top.where()[card("9H")], midway)

    def test_a_move_elsewhere_leaves_it_gliding_not_jumping(self) -> None:
        self.top = topped({column(0): pile("9H"), column(1): pile("10S"), STOCK: pile("2C", 1)})
        self.top.do(self.move)
        self.top.step()
        midway = self.top.where()[card("9H")]
        self.top.do(TURN)
        self.assertEqual(self.top.where()[card("9H")], midway)
        self.assertEqual(self.top.gliding, {card("9H"), card("2C")})
        for _ in range(GLIDE - 1):
            self.top.step()
        self.assertEqual(len(self.top.gliding), 2, "they land together")

    def test_what_cannot_be_done_changes_nothing(self) -> None:
        self.assertFalse(self.top.do(Move(column(1), 1, column(0))))
        self.assertFalse(self.top.undo())
        self.assertFalse(self.top.restart())
        self.assertEqual((self.top.changes, self.top.moving), (0, set()))

    def test_beginning_again_glides_back(self) -> None:
        self.top.do(self.move)
        self.assertTrue(self.top.restart())
        self.assertEqual(self.top.table[column(1)], pile("10S"))


class LightTests(unittest.TestCase):
    def setUp(self) -> None:
        piles = {column(0): pile("9H"), column(1): pile("10S"), column(2): pile("2C KH 4S", 1),
                 STOCK: pile("5C", 1)}  # fmt: skip
        self.top = topped(piles)

    def test_a_hint_lights_the_cards_and_where_they_go_for_a_while(self) -> None:
        self.top.hint(Move(column(0), 1, column(1)))
        lit = {card("9H"): Light.HINT, card("10S"): Light.HINT}
        self.assertEqual(self.top.lit(), (lit, {}))
        for _ in range(HINT):
            self.assertEqual(self.top.lit(), (lit, {}))
            self.top.step()
        self.assertEqual((self.top.lit(), self.top.changes), (({}, {}), 2))

    def test_an_empty_place_is_lit_too_and_the_stock_to_turn(self) -> None:
        self.top.hint(Move(column(0), 1, column(4)))
        self.assertEqual(self.top.lit(), ({card("9H"): Light.HINT}, {column(4): Light.HINT}))
        self.top.hint(TURN)
        self.assertEqual(self.top.lit(), ({card("5C"): Light.HINT}, {}))

    def test_a_refusal_lights_only_what_would_lift(self) -> None:
        self.top.refuse(column(2), 2)
        self.assertEqual(self.top.lit()[0], {card("KH"): Light.REFUSED})
        for _ in range(REFUSED):
            self.top.step()
        self.assertEqual(self.top.lit(), ({}, {}))

    def test_a_hint_shows_over_a_refusal_and_a_move_puts_both_out(self) -> None:
        self.top.refuse(column(0), 1)
        self.top.hint(Move(column(0), 1, column(1)))
        self.assertEqual(self.top.lit()[0][card("9H")], Light.HINT)
        self.top.do(Move(column(0), 1, column(1)))
        self.assertEqual(self.top.lit(), ({}, {}))


class DragTests(unittest.TestCase):
    def setUp(self) -> None:
        piles = {column(0): pile("2C 9H 8S", 1), column(1): pile("10S"), column(2): pile("10C"),
                 column(3): pile("AH")}  # fmt: skip
        self.top = topped(piles)
        self.on_nine = Vec(3, 19)

    def test_what_is_under_a_point(self) -> None:
        found = self.top.under(self.on_nine)
        self.assertEqual(found, (column(0), 2, Vec(0, 18.5)))
        self.assertEqual(self.top.under(Vec(3, 30)), (column(0), 1, Vec(0, 23)), "the top one")
        self.assertEqual(self.top.under(Vec(50, 20)), (column(4), 0, Vec(44, 17)), "it's empty")
        self.assertIsNone(self.top.under(Vec(10.5, 20)))

    def test_cards_are_carried_and_dropped_on_the_pile_they_cover_most(self) -> None:
        self.top.hint(Move(column(3), 1, home(0)))
        self.assertTrue(self.top.pick_up(self.on_nine))
        self.assertEqual(self.top.lit(), ({}, {}), "the hint's done with")
        self.assertEqual(self.top.in_hand, pile("9H 8S").cards)
        self.top.carry(Vec(20, 19))
        self.assertEqual(self.top.where()[card("9H")], Vec(17, 18.5))
        self.assertEqual(self.top.where()[card("8S")], Vec(17, 23), "and those on it")
        self.assertTrue(self.top.put_down(Vec(20, 19)))
        self.assertEqual(self.top.table[column(2)], pile("10C 9H 8S"))
        self.assertIsNone(self.top.carried)

    def test_dropped_where_they_cannot_go_they_glide_back(self) -> None:
        self.top.pick_up(self.on_nine)
        self.assertFalse(self.top.put_down(Vec(3 + 33, 20)))
        self.assertEqual(self.top.gliding, set(pile("9H 8S").cards))
        self.assertEqual(self.top.where()[card("9H")], Vec(33, 19.5))
        self.assertEqual(self.top.play.made, 0)

    def test_what_does_not_lift_is_not_picked_up(self) -> None:
        for at in (Vec(3, 17.5), Vec(50, 20), Vec(10.5, 20)):
            self.assertFalse(self.top.pick_up(at))
        self.top.carry(Vec(1, 1))
        self.top.let_go()
        self.assertFalse(self.top.put_down(Vec(1, 1)))
        self.assertEqual(self.top.changes, 0)

    def test_on_any_home_a_card_goes_to_its_own(self) -> None:
        self.top.pick_up(Vec(36, 20))
        self.assertTrue(self.top.put_down(Vec(36 + 33, 3)))
        self.assertEqual(self.top.table[home(0)], pile("AH"))

    def test_a_second_tap_so_soon_is_the_same_tap(self) -> None:
        self.top.sent(column(0))
        self.assertTrue(self.top.just_sent(column(0)))
        self.assertFalse(self.top.just_sent(column(1)))
        for _ in range(DOUBLE):
            self.assertTrue(self.top.just_sent(column(0)))
            self.top.step()
        self.assertFalse(self.top.just_sent(column(0)))
        self.assertEqual(self.top.changes, 0, "it's not seen")


class Notes(CardLook):
    """A look that notes what it's asked to draw."""

    def __init__(self) -> None:
        """Note nothing yet."""
        self.drawn: list[str] = []

    def face(self, sketch: Sketch, card: Card, box: Box, *, covered: bool) -> None:
        """Note the card."""
        suit = card.suit.value[0] if card.suit else ""
        self.drawn.append(f"{card.letter}{suit}{'-' if covered else ''}")

    def back(self, sketch: Sketch, box: Box, *, covered: bool) -> None:
        """Note a back."""
        self.drawn.append("back-" if covered else "back")

    def spot(self, sketch: Sketch, spot: Spot, box: Box) -> None:
        """Note the empty place."""
        self.drawn.append(f"{spot.kind}{spot.number}")

    def glow(self, sketch: Sketch, box: Box, why: Light) -> None:
        """Note the light."""
        self.drawn.append(f"{why.value}:")


class Game:
    """A game with a table and a look."""

    def __init__(self, top: Tabletop, look: CardLook) -> None:
        """Have them."""
        self.top, self.look = top, look


class NoColumns(Cards[Game]):
    """One that leaves the empty columns out."""

    def bare(self, game: Game, spot: Spot) -> bool:
        """Return whether it's a column."""
        return spot.kind == "column"


def drawn(top: Tabletop) -> list[str]:
    """Return what's drawn of ``top``, in order, but for empty columns."""
    look = Notes()
    Page([NoColumns()]).draw(cast(Sketch, None), Box(0, 0, 76, 80), Game(top, look))
    return look.drawn


class DrawingTests(unittest.TestCase):
    homes = ["home0", "home1", "home2", "home3"]  # noqa: RUF012 - never changed

    def test_only_what_can_be_seen_is_drawn(self) -> None:
        top = topped({STOCK: pile("2C 3C", 2), WASTE: pile("AS 2S 3S 4S 5S"),
                      column(1): pile("9H 8S 7H", 1)})  # fmt: skip
        self.assertEqual(
            drawn(top), ["back", "3s-", "4s-", "5s", *self.homes, "back-", "8s-", "7h"]
        )

    def test_a_moving_card_goes_over_the_rest_and_shows_what_was_under_it(self) -> None:
        top = topped({column(0): pile("KC 9H", 1), column(6): pile("10S")})
        top.do(Move(column(0), 1, column(6)))
        self.assertEqual(drawn(top), ["stock0", "waste0", *self.homes, "Kc", "10s", "9h"])

    def test_a_card_in_hand_goes_over_the_rest(self) -> None:
        top = topped({column(0): pile("9H"), column(6): pile("10S")})
        top.pick_up(Vec(3, 19))
        self.assertEqual(drawn(top)[-2:], ["10s", "9h"])

    def test_cards_well_apart_do_not_cover_each_other(self) -> None:
        lies = {"waste": Side(0.7, shown=3), "column": Fanned(up=0.6, down=0.6)}
        piles = {WASTE: pile("2S 3S"), column(0): pile("9H 8S")}
        found = drawn(topped(piles, seated(ROWS, Box(0, 0, 76, 80), lies=lies)))
        self.assertEqual((found[1:3], found[-2:]), (["2s", "3s"], ["9h", "8s"]))

    def test_light_goes_under_what_it_is_on(self) -> None:
        top = topped({column(0): pile("AH")})
        top.hint(Move(column(0), 1, home(0)))
        self.assertEqual(drawn(top)[2:4], ["hint:", "home0"])
        self.assertEqual(drawn(top)[-2:], ["hint:", "Ah"])

    def test_empty_places_are_drawn_unless_told(self) -> None:
        look = Notes()
        Cards[Game]().draw(cast(Sketch, None), Box(0, 0, 76, 80), Game(topped({}), look))
        self.assertEqual(look.drawn[-1], "column6")

    def test_the_cards_let_a_press_through(self) -> None:
        game = Game(topped({}), CardLook())
        self.assertIsNone(Page([Cards[Game]()]).find(XY(3, 3), Box(0, 0, 76, 80), game))


class Colours:
    """Every colour is the same."""

    def __getattr__(self, name: str) -> str:
        """Return a colour."""
        return {"red": "#ff0000", "amber": "#ffcc00"}.get(name, "#808080")


class Canvas:
    """A sketch that keeps every point drawn, and the words."""

    def __init__(self) -> None:
        """Start blank."""
        self.colours = cast(Palette, Colours())
        self.points_at: list[tuple[float, float]] = []
        self.words: list[str] = []
        self.fills: list[str | None] = []

    def box(self, x: float, y: float, width: float, height: float, **how: Any) -> None:
        """Keep its corners."""
        self.points_at += [(x, y), (x + width, y + height)]
        self.fills.append(how.get("fill"))

    def circle(self, centre: XY, radius: float, **_how: Any) -> None:
        """Keep its sides."""
        self.points_at += [(centre.x - radius, centre.y), (centre.x + radius, centre.y)]

    def shape(self, points: list[XY], **_how: Any) -> None:
        """Keep its points."""
        self.points_at += [(at.x, at.y) for at in points]

    def text(self, x: float, y: float, words: str, **_how: Any) -> None:
        """Keep the words."""
        self.points_at.append((x, y))
        self.words.append(words)

    def points(self, units: float) -> float:
        """Return ``units`` as they are."""
        return units


class PlainLookTests(unittest.TestCase):
    box = Box(5, 5, 10, 15)

    def test_a_card_stays_in_its_box_and_shows_its_rank(self) -> None:
        for suit in Suit:
            for covered in (False, True):
                canvas = Canvas()
                CardLook().face(cast(Sketch, canvas), Card(12, suit), self.box, covered=covered)
                self.assertEqual(canvas.words, ["Q"])
                self.assertTrue(all(self.box.holds(XY(*at)) for at in canvas.points_at))

    def test_a_joker_shows_a_star_and_says_so_unless_covered(self) -> None:
        for covered, words in ((False, ["JOKER"]), (True, [])):
            canvas = Canvas()
            CardLook().face(cast(Sketch, canvas), joker(), self.box, covered=covered)
            self.assertEqual(canvas.words, words)
            self.assertTrue(all(self.box.holds(XY(*at)) for at in canvas.points_at))
            corner = [at for at in canvas.points_at if at[0] < 10 and at[1] < 10]
            self.assertGreaterEqual(len(corner), 10, "a covered one can still be told")

    def test_a_back_says_nothing_of_the_card(self) -> None:
        canvas = Canvas()
        CardLook().back(cast(Sketch, canvas), self.box, covered=False)
        CardLook().spot(cast(Sketch, canvas), column(0), self.box)
        self.assertEqual(canvas.words, [])

    def test_a_hint_is_gold_and_a_refusal_red_round_the_card(self) -> None:
        canvas = Canvas()
        for why in Light:
            CardLook().glow(cast(Sketch, canvas), self.box, why)
        self.assertEqual(canvas.fills, ["#ff0000", "#ffcc00"])
        self.assertFalse(any(self.box.holds(XY(*at)) for at in canvas.points_at))

    def test_a_whole_deal_of_either_draws(self) -> None:
        for game, rows in (
            (KLONDIKE, ROWS),
            (FREECELL, ("cell " * 4 + "home " * 4, "column " * 8)),
        ):
            layout = seated(rows, Box(0, 0, 76, 80), lies=LIES)
            table = game.deal(1)
            top = Tabletop(Round(game, table), layout)
            canvas = Canvas()
            Cards[Game]().draw(cast(Sketch, canvas), Box(0, 0, 76, 80), Game(top, CardLook()))
            faces = sum(len(pile.up) for pile in table.piles.values())
            self.assertEqual(len(canvas.words), faces)


if __name__ == "__main__":
    unittest.main()
