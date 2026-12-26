"""The panel beside the field: the coin and the wave, the towers, the card, and the buttons.

A piece for each, on one page with the field, so what shows and what can be pressed are always
the same. A button is lit while what it does is on or picked, stands out while it's what to do
next, and its words are muted while it can't be done; pressed then, it still says why.

The card is the tower picked on the field: its paths, its aim and its sale. With none picked it
says what the one to place does, or what to do. No toolkit.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from arcadekit.vector import Vec
from defensekit import frame as at
from defensekit.aiding import helped
from defensekit.stats import AidStats
from defensekit.towers import Kind, Tower
from hudkit.buttons import Button
from hudkit.pieces import Piece, always
from hudkit.place import Box
from sketchkit.hud import wrap
from sketchkit.palette import Palette
from sketchkit.sketch import Point, Sketch

if TYPE_CHECKING:
    from defensekit.playing import DefenceGame

LETTER = 0.55  # a letter's width, as a share of its height
STRONG = 1.1  # how much bigger the words are on the button that stands out


@dataclass(frozen=True)
class Labels:
    """The panel's own words, for a game to change."""

    coin: str = "Coin"
    hint: str = "Pick a tower, then a spot on the field."
    fast: str = "Fast"
    steady: str = "Steady"
    over: str = "Game over"
    beaten: str = "beaten"
    helps: str = "helps"  # what one that strengthens others does instead
    learnt: str = "Done"  # a path with no more tiers
    shut: str = "Shut"  # one that can't go further


class PanelButton(Button["DefenceGame[Any]"]):
    """One of the panel's buttons."""

    def lit(self, game: DefenceGame[Any]) -> bool:
        """Return whether what it does is on, or picked."""
        del game
        return False

    def tint(self, game: DefenceGame[Any], colours: Palette) -> str:
        """Return the colour of the words under its own."""
        del game
        return colours.muted

    def draw(self, sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
        """Draw it as it is now."""
        colours, strong, lit = sketch.colours, self.strong(game), self.lit(game)
        size = game.frame.words * (STRONG if strong else 1.0)
        if strong:
            fill, line, ink = colours.primary, colours.primary, colours.on_primary
        else:
            fill = colours.primary_soft if lit else colours.field
            line = colours.primary if lit else colours.border
            ink = colours.text if self.live(game) else colours.muted
        sketch.box(*box.sides, fill=fill, line=line, radius=0.25)
        x, y = box.centre
        says, under = self.says(game), self.under(game)
        if under:
            sketch.text(x, y - size * 0.6, says, colour=ink, points=sketch.points(size), bold=True)
            sketch.text(x, y + size * 0.7, under, colour=self.tint(game, colours),
                        points=sketch.points(size * 0.9))  # fmt: skip
        else:
            sketch.text(x, y, says, colour=ink, points=sketch.points(size), bold=strong or lit)

    def press(self, at: Point, box: Box, game: DefenceGame[Any]) -> bool:
        """Do what it's for (what can't be done says why)."""
        del at, box
        self.tapped(game)
        return True


class KindButton(PanelButton):
    """A kind of tower to place: its name, and its price or the level it comes at."""

    def __init__(self, key: str, kind: Kind[Any], shown: Callable[..., bool]) -> None:
        """Make the button for ``kind``."""
        super().__init__(key, None, kind.name, shown=shown)
        self.kind = kind

    def live(self, game: DefenceGame[Any]) -> bool:
        """Return whether it can be placed yet."""
        return game.setup.open(self.kind)

    def lit(self, game: DefenceGame[Any]) -> bool:
        """Return whether it's the one being placed."""
        return game.placing is self.kind

    def under(self, game: DefenceGame[Any]) -> str:
        """Return its price, or the level it comes at."""
        return f"{self.kind.cost}" if self.live(game) else f"Level {self.kind.level}"

    def tint(self, game: DefenceGame[Any], colours: Palette) -> str:
        """Return the coin's colour, or red if it's too dear."""
        if not self.live(game):
            return colours.muted
        return colours.red if game.coin < self.kind.cost else colours.amber

    def tapped(self, game: DefenceGame[Any]) -> None:
        """Pick it, to place."""
        game.pick_kind(self.kind)


def _picked(game: DefenceGame[Any]) -> bool:
    return game.picked is not None


def _none_picked(game: DefenceGame[Any]) -> bool:
    return game.picked is None


def _of(game: DefenceGame[Any]) -> Tower[Any]:
    """Return the tower picked (what's on its card shows only while there is one)."""
    assert game.picked is not None
    return game.picked


class PathButton(PanelButton):
    """The picked tower's next tier on one of its paths."""

    def __init__(self, path: int) -> None:
        """Make the button for ``path``."""
        super().__init__(at.path_key(path), None)
        self.path = path

    def shown(self, game: DefenceGame[Any]) -> bool:
        """Return whether a tower with that path is picked."""
        return game.picked is not None and self.path < len(game.picked.levels)

    def live(self, game: DefenceGame[Any]) -> bool:
        """Return whether there's a tier to buy."""
        return _of(game).next(self.path) is not None

    def says(self, game: DefenceGame[Any]) -> str:
        """Return the tier's name, or how many are bought."""
        tier = _of(game).next(self.path)
        return self._pips(_of(game)) if tier is None else tier.name

    def under(self, game: DefenceGame[Any]) -> str:
        """Return its price and how many are bought, or why there's no more."""
        tower = _of(game)
        tier = tower.next(self.path)
        if tier is not None:
            return f"{tier.cost}  {self._pips(tower)}"
        top = tower.levels[self.path] == len(tower.kind.paths.paths[self.path])
        return game.labels.learnt if top else game.labels.shut

    def _pips(self, tower: Tower[Any]) -> str:
        level = tower.levels[self.path]
        return "●" * level + "○" * (len(tower.kind.paths.paths[self.path]) - level)

    def tint(self, game: DefenceGame[Any], colours: Palette) -> str:
        """Return red if it's too dear."""
        tier = _of(game).next(self.path)
        return colours.red if tier is not None and game.coin < tier.cost else colours.muted

    def tapped(self, game: DefenceGame[Any]) -> None:
        """Buy it."""
        game.buy(self.path)


class AimButton(PanelButton):
    """What the picked tower aims at."""

    def live(self, game: DefenceGame[Any]) -> bool:
        """Return whether it aims at one foe."""
        return _of(game).kind.aims

    def says(self, game: DefenceGame[Any]) -> str:
        """Return its aim."""
        return f"Aim: {_of(game).aim.label}" if self.live(game) else "No aim"

    def tapped(self, game: DefenceGame[Any]) -> None:
        """Turn it to the next."""
        game.turn_aim()


class SellButton(PanelButton):
    """Sell the picked tower: it asks first."""

    def lit(self, game: DefenceGame[Any]) -> bool:
        """Return whether it has asked."""
        return game.selling > 0

    def says(self, game: DefenceGame[Any]) -> str:
        """Return what it brings back."""
        return f"{'Sure?' if self.lit(game) else 'Sell'} {_of(game).worth}"

    def tapped(self, game: DefenceGame[Any]) -> None:
        """Ask, or sell it."""
        game.sell_picked()


class SendButton(PanelButton):
    """The next wave; or, while one is on, whether the next comes by itself."""

    def live(self, game: DefenceGame[Any]) -> bool:
        """Return whether the game's still on."""
        return not game.over

    def strong(self, game: DefenceGame[Any]) -> bool:
        """Return whether there's a wave to send."""
        return not game.over and not game.fighting

    def lit(self, game: DefenceGame[Any]) -> bool:
        """Return whether they come by themselves."""
        return not game.over and game.fighting and game.auto

    def says(self, game: DefenceGame[Any]) -> str:
        """Return what it does now."""
        if game.over:
            return game.labels.over
        if game.fighting:
            return f"Auto: {'on' if game.auto else 'off'}"
        return f"Send wave {game.wave + 1}"

    def tapped(self, game: DefenceGame[Any]) -> None:
        """Do it."""
        game.send_or_auto()


class SpeedButton(PanelButton):
    """How fast it's played."""

    def lit(self, game: DefenceGame[Any]) -> bool:
        """Return whether it's fast."""
        return game.fast

    def says(self, game: DefenceGame[Any]) -> str:
        """Return which it is."""
        return game.labels.fast if game.fast else game.labels.steady

    def tapped(self, game: DefenceGame[Any]) -> None:
        """Change it."""
        game.fast = not game.fast


class PowerButton(PanelButton):
    """The player's own power, and how far it has recharged."""

    def live(self, game: DefenceGame[Any]) -> bool:
        """Return whether it's recharged."""
        return game.power is not None and game.power.ready

    lit = live

    def says(self, game: DefenceGame[Any]) -> str:
        """Return its name, and how far along it is."""
        power = game.power
        if power is None:
            return ""
        if power.ready:
            return power.action.name
        return f"{power.action.name} {round(100 * power.held / power.full)}%"

    def tapped(self, game: DefenceGame[Any]) -> None:
        """Do it."""
        game.use_power()


# ----- what only shows -----


def _coin(sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
    points = sketch.points(game.frame.words * 1.25)
    said = f"{game.labels.coin} {game.coin:,}"
    sketch.text(*box.centre, said, points=points, bold=True, colour=sketch.colours.amber)


def _wave(sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
    last = game.setup.last
    said = f"Wave {game.wave}/{last}" if game.wave else f"{last} waves"
    sketch.text(*box.centre, said, points=sketch.points(game.frame.words * 1.25), bold=True)


def _behind(sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
    del game
    colours = sketch.colours
    sketch.box(*box.sides, fill=colours.surface, line=colours.border, radius=0.3)


def _about(sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
    """Write what the tower to place does, or what to do."""
    words = game.labels.hint if game.placing is None else game.placing.words
    _lines(sketch, box, box.y + game.frame.words * 1.4, words, game.frame.words)


def _card(sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
    """Draw the card of the tower picked, or say what the one to place does, or what to do."""
    _behind(sketch, box, game)
    size = game.frame.words
    x, title = box.centre.x, box.y + game.frame.title
    start = box.y + size * 1.4
    if game.picked is not None:
        said = f"{game.picked.kind.name}  ·  {_done(game, game.picked)}"
        sketch.text(x, title, said, points=sketch.points(size * 1.15), bold=True)
    elif game.placing is not None:
        name = game.placing.name
        sketch.text(x, title, name, points=sketch.points(size * 1.3), bold=True)
        _lines(sketch, box, title + size * 1.9, game.placing.words, size)  # (clear of its name)
    else:
        _lines(sketch, box, start, game.labels.hint, size)


def _done(game: DefenceGame[Any], tower: Tower[Any]) -> str:
    """Return how many ``tower`` has beaten, or how many it's helping."""
    if isinstance(tower.stats, AidStats):
        return (
            f"{game.labels.helps} {len(helped(tower.stats, tower.position, game.battle.towers))}"
        )
    return f"{game.labels.beaten} {tower.beaten:,}"


def _lines(sketch: Sketch, box: Box, top: float, words: str, size: float) -> None:
    chars = max(int((box.width - 0.6) / (size * LETTER)), 8)
    for n, line in enumerate(wrap(words, chars)):
        y = top + n * size * 1.35
        if y > box.bottom - size * 0.5:
            return
        sketch.text(box.centre.x, y, line, colour=sketch.colours.muted, points=sketch.points(size))


def _field(sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
    del box
    game.look.draw(sketch, game)


class FieldPiece(Piece["DefenceGame[Any]"]):
    """The field, and everyone on it."""

    def press(self, at: Point, box: Box, game: DefenceGame[Any]) -> bool:
        """Place a tower there, or pick the one that's there."""
        del box
        game.on_field(Vec(at.x, at.y))
        return True


def pieces(game: DefenceGame[Any]) -> list[Piece[Any]]:
    """Return ``game``'s screen: the field, and the panel's pieces in its frame."""
    up = game.frame.upright  # (the towers and the card take turns)
    kinds: list[Piece[Any]] = [
        KindButton(at.kind_key(n), kind, _none_picked if up else always)
        for n, kind in enumerate(game.setup.kinds)
    ]
    middle: list[Piece[Any]]
    if up:
        middle = [
            Piece("behind", game.frame.places[at.CARD], _behind, shown=_none_picked),
            *kinds,
            Piece(at.ABOUT, None, _about, shown=_none_picked),
            Piece(at.CARD, None, _card, shown=_picked),
        ]
    else:
        middle = [*kinds, Piece(at.CARD, None, _card)]
    paths = max((len(kind.paths.paths) for kind in game.setup.kinds), default=0)
    screen: list[Piece[Any]] = [
        FieldPiece(at.FIELD, None, _field),
        Piece(at.COIN, None, _coin),
        Piece(at.WAVE, None, _wave),
        *middle,
        *(PathButton(n) for n in range(paths)),
        AimButton(at.AIM, None, shown=_picked),
        SellButton(at.SELL, None, shown=_picked),
        SendButton(at.SEND, None),
        SpeedButton(at.SPEED, None),
    ]
    if game.power is not None:
        screen.append(PowerButton(at.POWER, None))
    for piece in screen:
        piece.place = piece.place or game.frame.places[piece.key]
    return screen
