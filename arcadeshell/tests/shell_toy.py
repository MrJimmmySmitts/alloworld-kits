"""A toy game for the shell's tests, and an app that keeps what it's told."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from arcadekit.core import ArcadeGame, Control
from arcadekit.upgrades import Upgrade
from arcadeshell.groups import VariantGroup
from arcadeshell.offer import Offer
from arcadeshell.spec import GameSpec, TouchButton
from arcadeshell.tools import Tool
from recordkit.board import Board
from recordkit.entry import Entry
from sketchkit.palette import Palette
from sketchkit.sketch import Sketch

THEME = Palette("test", *(["#FFFFFF"] * 12 + ["#FF0000"] * 7))


class Toy(ArcadeGame):
    """Ten by ten: a press of Right scores a point, a click scores two; three points wins."""

    width = 10.0
    height = 10.0

    def __init__(self, seed: int, variant: str = "", player: Any = None) -> None:
        super().__init__(seed)
        self.variant = variant
        self.player = player
        self.clicks: list[tuple[float, float, bool]] = []
        self.aims: list[tuple[float, float]] = []

    def pressed(self, control: Control) -> None:
        self.start()
        if control is Control.RIGHT:
            self._score(1)

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        self.start()
        self.clicks.append((x, y, alt))
        self._score(2)

    def aimed(self, x: float, y: float) -> None:
        self.aims.append((x, y))

    def _score(self, points: int) -> None:
        self.score += points
        if self.score >= 3:
            self.won = True
            self.end()


class Draggable(Toy):
    """The toy with things to drag: it notes each drag."""

    def __init__(self, seed: int, variant: str = "", player: Any = None) -> None:
        super().__init__(seed, variant, player)
        self.drags: list[str] = []

    def grabbed(self, x: float, y: float) -> None:
        self.start()
        self.drags.append(f"grabbed {x:.0f} {y:.0f}")

    def dropped(self, x: float, y: float) -> None:
        self.drags.append(f"dropped {x:.0f} {y:.0f}")

    def lost(self) -> None:
        self.drags.append("lost")


class BigToy(Toy):
    """The toy at a hundred by a hundred: too big to click whole, so a zooming one zooms."""

    width = 100.0
    height = 100.0


def draw(sketch: Sketch, game: Toy) -> None:
    """Draw the toy's frame and a box."""
    sketch.frame(0, 0, game.width, game.height)
    sketch.box(1, 1, 2, 2, fill="#00FF00")


def spec(**changes: Any) -> GameSpec[Toy]:
    """Return the toy's spec, with ``changes``."""
    plain: dict[str, Any] = {
        "key": "toy",
        "name": "Toy",
        "make": Toy,
        "draw": draw,
        "icon": "*",
        "controls": "Right scores",
        "touch_help": ("Tap to score",),
        "taps": True,
        "variants": (("easy", "Easy"), ("hard", "Hard")),
        "prizes": lambda game: game.score // 2,
        "buttons": (TouchButton("Score", Control.RIGHT),),
    }
    return GameSpec(**(plain | changes))


GROUPED: dict[str, Any] = {
    "variants": (("s", "Small"), ("m", "Medium"), ("long", "The Long One"), ("dash", "The Dash")),
    "modes": (("standard", "Standard"), ("zen", "Zen")),
    "groups": (
        VariantGroup("classic", "Classic", ("s", "m"), first="m"),
        VariantGroup("long", "The Long Game", ("long",)),
        VariantGroup("dash", "The Dash", ("dash",), modes=False),
    ),
    "mode_label": "Difficulty",
}
"""Changes to the toy's spec: its variants in groups, its modes in a list (one group has none)."""


class Carrier(Toy):
    """The toy with bombs and a potion to use: a bomb scores one, the potion is held up."""

    def __init__(self, seed: int, variant: str = "", player: Any = None) -> None:
        super().__init__(seed, variant, player)
        self.bombs = 2
        self.up = False


def carried(game: Carrier) -> tuple[Tool, ...]:
    """Return what the toy's player carries."""
    return (
        Tool("bomb", "Bomb", game.bombs, ready=game.bombs > 0, tip="Scores one"),
        Tool("potion", "Potion", 1, held=game.up),
    )


def use(game: Carrier, key: str) -> str:
    """Use a bomb, or hold the potion up."""
    if key == "potion":
        game.up = not game.up
        return "Held"
    game.bombs -= 1
    game.start()
    game._score(1)
    return ""


CARRYING: dict[str, Any] = {"make": Carrier, "tools": carried, "use_tool": use}
"""Changes to the toy's spec: its player carries things."""


class Offering(Toy):
    """The toy that stops after a click to let the player pick a point, or nothing."""

    def __init__(self, seed: int, variant: str = "", player: Any = None) -> None:
        super().__init__(seed, variant, player)
        self.picked: list[str] = []

    @property
    def due(self) -> bool:
        return len(self.picked) < len(self.clicks)


def on_offer(game: Offering) -> Offer | None:
    """Return the toy's two choices, once one is due."""
    if not game.due:
        return None
    return Offer(
        "Pick one", (Upgrade("point", "A point", "Scores one"), Upgrade("none", "Nothing"))
    )


def take(game: Offering, key: str) -> None:
    """Take a point, or nothing."""
    game.picked.append(key)
    if key == "point":
        game._score(1)


OFFERING: dict[str, Any] = {
    "make": Offering, "offer": on_offer, "choose": take,
    "tools": lambda _game: (Tool("t", "T", 1),),
}  # fmt: skip
"""Changes to the toy's spec: it offers a choice after each click."""


@dataclass
class App:
    """A host that keeps what it's told: variants, finished games and prizes."""

    colours: Palette = THEME
    level: int = 1
    remembered: dict[str, str] = field(default_factory=dict)
    kept: list[tuple[str, int, str]] = field(default_factory=list)
    prizes: int = 0
    said: list[str] = field(default_factory=list)
    best: int = 0
    refuse_prizes: bool = False
    asked: list[str] = field(default_factory=list)  # the variants whose records were read

    def player(self, spec: GameSpec[Any]) -> Any:
        return self.level

    def variant(self, spec: GameSpec[Any]) -> str:
        return self.remembered.get(spec.key, "")

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        self.remembered[spec.key] = variant

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
        self.asked.append(variant)
        return Board.of([Entry(self.best, 0.0)], spec.ranking)

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        self.kept.append((spec.key, game.score, variant))
        return f"Scored {game.score}"

    def prize_earned(self, spec: GameSpec[Any]) -> str | None:
        if self.refuse_prizes:
            return None
        self.prizes += 1
        return f"A prize ({self.prizes})"

    def say(self, message: str) -> None:
        self.said.append(message)
