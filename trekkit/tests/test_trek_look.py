"""How a line on squares is drawn: what's seen, where, and in whose colours."""

import unittest
from dataclasses import fields
from typing import Any, cast

import pytest
from test_land import BREAD, CHEST, CRATE, GATE, KEY, LAND, OX, ROCK, WOLF

from sketchkit.palette import Palette, mix
from sketchkit.sketch import XY, Sketch
from trekkit.filing import Fall
from trekkit.ground import Field
from trekkit.look import SnakeLook, TrekLook, furthest, having, held, usual
from trekkit.pickups import Pickup, have
from trekkit.signs import (
    As,
    berries,
    block,
    chest,
    coin,
    creature,
    feast,
    flask,
    gate,
    key,
    lump,
    parcel,
    pickup_as,
    shield,
    tangle,
    thing_as,
)
from trekkit.snake import Classic, SnakeGame
from trekkit.things import Kind, Thing
from trekkit.trek import TrekGame
from trekkit.walks import Wander
from trekkit.ways import Way
from trekkit.wilds import WildGame, Wilds
from trekkit.worn import Worn

NAMES = [field.name for field in fields(Palette)]
COLOURS = Palette(
    **{name: f"#{250 - 9 * n:02X}{9 * n:02X}{40 + 5 * n:02X}" for n, name in enumerate(NAMES)}
)
SHIELD = Pickup("o", "Shield", seconds=2, blocks=2)
TONIC = Pickup("p", "Tonic", seconds=3, hits=2)
CHARM = Pickup("z", "Charm", seconds=3, calms=True)


class Seen:
    """A sketch that notes what's drawn."""

    colours = COLOURS

    def __init__(self) -> None:
        self.marks: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def points(self, units: float) -> float:
        return units * 10

    pixels = points

    def __getattr__(self, name: str) -> Any:
        return lambda *args, **said: self.marks.append((name, args, said))

    def circles(self, **said: Any) -> list[tuple[float, float]]:
        """Return the middles of the circles drawn as ``said``."""
        found = [(args[0], more) for name, args, more in self.marks if name == "circle"]
        return [
            (at.x, at.y) for at, more in found if all(more.get(k) == v for k, v in said.items())
        ]

    def boxes(self, **said: Any) -> list[tuple[float, ...]]:
        found = [(args, more) for name, args, more in self.marks if name == "box"]
        return [args for args, more in found if all(more.get(k) == v for k, v in said.items())]

    def words(self) -> list[str]:
        return [args[2] for name, args, _ in self.marks if name == "text"]


def drawn(look: Any, game: Any) -> Seen:
    seen = Seen()
    look.draw(cast(Sketch, seen), game)
    return seen


class Small(TrekGame):
    """A party of three on a field 10 by 6."""

    pace = 5
    width, height = 10.0, 6.0

    def __init__(self, *things: Thing) -> None:
        super().__init__(1, Field(things, (10, 6)), (4, 2), 3)


class Wild(WildGame):
    """A trek in the test land, its window 12 by 8 with a row above and below."""

    width, height = 12.0, 10.0
    wilds = Wilds(LAND, 4, window=(12, 8), margins=(3, 2))


class Signs(unittest.TestCase):
    """What stands for what."""

    def test_a_thing_is_shown_by_what_it_does(self) -> None:
        web = Kind("~", "Web", solid=False, slows=2)
        feather = Kind("f", "Feather", solid=False)
        for kind, sign in (
            (ROCK, As(block, "muted")),
            (CRATE, As(block, "amber", "C")),
            (GATE, As(gate, "red")),
            (CHEST, As(chest, "amber")),
            (Kind("X", "Safe", locked=True, worth=5), As(chest, "amber")),
            (KEY, As(key, "amber")),
            (web, As(tangle, "muted")),
            (feather, As(lump, "muted")),
        ):
            assert thing_as(kind) == sign, kind.name
        for kind in (WOLF, OX):
            assert (thing_as(kind).shape, thing_as(kind).letter) == (creature, kind.mark.upper())

    def test_a_pickup_is_shown_by_what_it_does(self) -> None:
        for pickup, sign in (
            (BREAD, As(parcel, "red", worn=True)),
            (Pickup("f", "Feast", grows=3), As(feast, "amber")),
            (SHIELD, As(shield, "muted")),
            (TONIC, As(flask, "red")),
            (Pickup("q", "Boots", seconds=3, braces=True), As(flask, "red")),
            (CHARM, As(coin, "amber")),
        ):
            assert pickup_as(pickup) == sign, pickup.name

    def test_a_colour_is_one_of_the_palettes(self) -> None:
        for wrong in ("teal", "name", "#FFFFFF", ""):
            with pytest.raises(ValueError, match="no colour"):
                As(block, wrong)

    def test_each_shape_is_its_own_and_keeps_to_its_cell(self) -> None:
        shapes = (block, lump, tangle, gate, chest, key, creature, parcel, feast, berries, flask,
                  shield, coin)  # fmt: skip
        looks = set()
        for shape in shapes:
            seen = Seen()
            shape(cast(Sketch, seen), XY(3, 5), "#123456")
            assert any("#123456" in more.values() for _, _, more in seen.marks), shape
            for name, args, _ in seen.marks:
                if name == "box":
                    x, y, wide, tall = args
                    ends = [(x, y), (x + wide, y + tall)]
                elif name == "circle":
                    at, size = args
                    ends = [(at.x - size, at.y - size), (at.x + size, at.y + size)]
                else:
                    ends = [(at.x, at.y) for at in args]
                assert all(3 <= x <= 4 and 5 <= y <= 6 for x, y in ends), shape
            looks.add(repr([(name, args) for name, args, _ in seen.marks]))
        assert len(looks) == len(shapes)


class Treks(unittest.TestCase):
    """A trek drawn."""

    def test_the_party_is_drawn_back_to_front_the_leader_ringed(self) -> None:
        seen = drawn(TrekLook(), Small())
        followers = mix(COLOURS.primary, COLOURS.surface, 0.25)
        assert seen.circles(fill=followers) == [(2.5, 2.5), (3.5, 2.5)]
        assert seen.circles(fill=COLOURS.primary, line=COLOURS.text) == [(4.5, 2.5)]
        assert ("frame", (0, 0, 10.0, 6.0), {}) in seen.marks
        chequer = seen.boxes(fill=mix(COLOURS.surface, COLOURS.track, 0.5))
        assert len(chequer) == 30
        assert {(x + y) % 2 for x, y, _, _ in chequer} == {0}

    def test_whats_there_is_drawn_those_that_move_last(self) -> None:
        look = TrekLook({CRATE: As(block, "purple"), WOLF: As(creature, "green", "W")})
        game = Small(Thing(WOLF, (0, 0)), Thing(ROCK, (8, 1)), Thing(CRATE, (6, 5)))
        game.ground.leave((1, 4), BREAD)
        seen = drawn(look, game)
        fills = [more.get("fill") for _, _, more in seen.marks]
        order = [COLOURS.purple, COLOURS.muted, COLOURS.red, COLOURS.green, COLOURS.primary]
        places = [fills.index(fill) for fill in order]
        assert places == sorted(places)
        assert seen.words() == ["W"]
        assert seen.boxes(fill=COLOURS.muted)[0][:2] == (8.08, 1.08)

    def test_health_shows_as_dots_and_a_creature_at_rest_is_ringed(self) -> None:
        for health, dots in ((1, 0), (2, 2), (4, 4), (9, 5)):
            game = Small(Thing(CRATE, (8, 4), health))
            seen = drawn(TrekLook(), game)
            found = seen.circles(fill=COLOURS.text)
            assert len(found) == dots
            if dots:
                assert abs(sum(x for x, _ in found) / dots - 8.5) < 1e-9
        ox = Thing(OX, (8, 4))
        assert not drawn(TrekLook(), Small(ox)).circles(line=COLOURS.red)
        assert ox.walk is not None
        ox.walk.rest = 5
        assert drawn(TrekLook(), Small(ox)).circles(line=COLOURS.red) == [(8.5, 4.5)]

    def test_what_its_stalled_at_is_marked(self) -> None:
        game = Small(Thing(ROCK, (5, 2)))
        game.start()
        game.move()
        seen = drawn(TrekLook(), game)
        assert seen.boxes(line=COLOURS.red) == [(5, 2, 1, 1)]
        assert seen.circles(line=COLOURS.amber) == [(4.5, 2.5)]
        game.stall = 0
        assert not drawn(TrekLook(), game).boxes(line=COLOURS.red)

    def test_an_edge_past_the_field_isnt_marked(self) -> None:
        game = Small()
        game.line.face(Way.UP)
        game.start()
        for _ in range(3):
            game.move()
        assert game.bumped == (4, -1)
        seen = drawn(TrekLook(), game)
        assert not seen.boxes(line=COLOURS.red)
        assert seen.circles(line=COLOURS.amber) == [(4.5, 0.5)]
        for past in ((10, 2), (4, 6), (-1, 2)):
            game.bumped = past
            assert not drawn(TrekLook(), game).boxes(line=COLOURS.red), past

    def test_where_it_ended_is_marked(self) -> None:
        game = Small()
        game.fell = Fall((3, 2), "self")
        assert drawn(TrekLook(), game).circles(line=COLOURS.red) == [(3.5, 2.5), (4.5, 2.5)]
        game.fell = Fall((4, 2), "spent")
        assert drawn(TrekLook(), game).circles(line=COLOURS.red) == [(4.5, 2.5)]

    def test_its_dressed_in_what_it_wears(self) -> None:
        game = Small()
        game.ground.leave((8, 0), BREAD)
        game.ground.leave((8, 2), TONIC)
        names = ("party", "leader", "food", "ground", "trail", "fall")
        worn = {name: f"#A{n}B{n}C{n}" for n, name in enumerate(names)}
        game.worn = Worn(**worn)
        game.fell = Fall((4, 2), "spent")
        seen = drawn(TrekLook(), game)
        assert len(seen.circles(fill=worn["party"])) == 2
        assert seen.circles(fill=worn["leader"]) == [(4.5, 2.5)]
        assert [box[:2] for box in seen.boxes(fill=worn["food"])] == [(8.18, 0.18)]
        assert seen.boxes(fill=COLOURS.red), "a flask isn't food"
        assert len(seen.boxes(fill=mix(worn["ground"], COLOURS.surface, 0.65))) == 30
        assert seen.circles(line=worn["fall"]) == [(4.5, 2.5)]
        lines = [(a.x, b.x) for name, (a, b), _ in
                 (mark for mark in seen.marks if mark[0] == "line")][-2:]  # fmt: skip
        assert lines == [(2.5, 3.5), (3.5, 4.5)]


class InTheWilds(unittest.TestCase):
    """A trek through a window."""

    def setUp(self) -> None:
        self.game = Wild(1)
        self.look = TrekLook(pieces=usual((SHIELD, TONIC), lambda _: "Idle", 12), top=1, bottom=1)

    def test_only_whats_in_the_window_is_drawn_where_it_shows(self) -> None:
        game = self.game
        x, y = game.window.corner
        spots = ((x, y), (x + 11, y + 7), (x + 12, y), (x, y + 8), (x - 1, y), (x, y - 1))
        rock = Kind("%", "Marker", 1)
        look = TrekLook({rock: As(block, "purple")}, top=1, bottom=1)
        for spot in spots:
            game.world.put(Thing(rock, spot))
        seen = drawn(look, game)
        assert [box[:2] for box in seen.boxes(fill=COLOURS.purple)] == [
            (0.08, 1.08),
            (11.08, 8.08),
        ]
        assert ("frame", (0, 1, 12.0, 8.0), {}) in seen.marks
        chequer = seen.boxes(fill=mix(COLOURS.surface, COLOURS.track, 0.5))
        assert {y for _, y, _, _ in chequer} == set(range(1, 9))

    def test_a_trail_breaks_where_the_party_goes_out_of_sight(self) -> None:
        game = self.game
        game.worn = Worn(trail="#ABCDEF")
        x, y = game.window.corner
        inside = [(x + 1, y + 3), (x, y + 3)]
        outside = [(x - 1, y + 3), (x - 1, y + 4)]
        back = [(x, y + 4), (x + 1, y + 4), (x + 2, y + 4)]
        game.line.cells = type(game.line.cells)(inside + outside + back)
        seen = drawn(self.look, game)
        lines = [args for name, args, more in seen.marks if more.get("colour") == "#ABCDEF"]
        assert [(a.x, a.y, b.x, b.y) for a, b in lines] == [
            (2.5, 5.5, 1.5, 5.5), (1.5, 5.5, 0.5, 5.5), (0.5, 4.5, 1.5, 4.5)]  # fmt: skip

    def test_the_words_round_it(self) -> None:
        game = self.game
        assert drawn(self.look, game).words()[:4] == [
            "Ring 0",
            "Furthest ring 0",
            "Party 4",
            "Idle",
        ]
        have(game.had, TONIC)
        have(game.had, SHIELD)
        game.furthest, game.keys = 3, 1
        said = drawn(self.look, game).words()
        assert "Idle" not in said
        words = said[:4]
        assert words == [
            "Ring 0", "Furthest ring 3 · 1 key", "Party 4", "Shield 2s, 2 blocks · Tonic 3s"
        ]  # fmt: skip
        assert game.had.use(SHIELD)
        assert having(game, (SHIELD,)) == "Shield 2s, 1 block"
        game.keys = 2
        assert (held(game), furthest(game)) == ("2 keys", "Furthest ring 3 · 2 keys")

    def test_the_words_keep_clear_of_the_field_and_the_sides(self) -> None:
        seen = drawn(self.look, self.game)
        spots = [(args[0], args[1]) for name, args, _ in seen.marks if name == "text"][:4]
        assert [round(x, 2) for x, _ in spots] == [1.44, 6, 10.56, 6]
        assert [round(y, 2) for _, y in spots] == [0.5, 0.5, 0.5, 9.5]


class Snakes(unittest.TestCase):
    """The classic drawn."""

    def test_its_food_in_what_it_wears(self) -> None:
        game = SnakeGame(1, Classic(10, 8))
        game.food = (7, 1)
        assert [box[:2] for box in drawn(SnakeLook(), game).boxes(fill=COLOURS.red)] == [
            (7.18, 1.18)]  # fmt: skip
        game.worn = Worn(food="#ABCDEF")
        assert drawn(SnakeLook(), game).boxes(fill="#ABCDEF")
        plain = SnakeLook(As(berries, "purple"))
        assert len(drawn(plain, game).circles(fill=COLOURS.purple)) == 3

    def test_filling_it_is_said(self) -> None:
        game = SnakeGame(1, Classic(4, 1, length=3))
        assert not drawn(SnakeLook(), game).words()
        game.start()
        game.move()
        assert game.won
        seen = drawn(SnakeLook(filled="All of it!"), game)
        assert seen.words() == ["All of it!"]
        assert next(args[:2] for name, args, _ in seen.marks if name == "text") == (2, -1.5)

    def test_a_field_gives_whats_in_a_box_and_no_more(self) -> None:
        cells = ((2, 1), (5, 4), (6, 1), (2, 5), (1, 1), (2, 0))
        field = Field(Thing(ROCK, cell) for cell in cells)
        for cell in cells:
            field.leave(cell, BREAD)
        things, pickups = field.over((2, 1), 4, 4)
        assert [thing.cell for thing in things] == [(2, 1), (5, 4)]
        assert pickups == [((2, 1), BREAD), ((5, 4), BREAD)]


def test_looks_never_change_the_game() -> None:
    """Drawing finds nothing new and moves nothing on."""
    game = Wild(4)
    areas, state = set(game.world.areas), game.random.getstate()
    drawn(TrekLook(top=1, bottom=1), game)
    assert (set(game.world.areas), game.random.getstate()) == (areas, state)
    wanderer = Kind("v", "Vole", 1, walk=Wander, every=9)
    assert thing_as(wanderer) == thing_as(wanderer)
