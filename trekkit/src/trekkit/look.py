"""How a line on squares looks until it has its own art (no toolkit).

* :class:`FileLook` draws what any has: the ground, a faint chequer to count cells by, everyone in
  the line with the leader ringed, the trail worn, and where it ended.
* :class:`SnakeLook` adds the classic's food.
* :class:`TrekLook` adds what's on the ground and who's about, each told by a shape or a letter as
  well as its colour, and what the party's stalled at. In the wilds it draws only what's in the
  window. The chequer stays with the screen, so a window that moves changes only what's on it.

Words are hudkit's pieces, above and below the field (:func:`usual` has some). A game says what
stands for what, and nothing for what looks right already::

    LOOK = TrekLook(
        {CRATE: As(block, "purple"), GOBLIN: As(creature, "green", "G")},
        usual((BREAD, TONIC, SHIELD)),
        top=1, bottom=1,
    )
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from itertools import pairwise
from typing import Any, Generic, TypeVar

from arcadekit.paths import Cell
from hudkit.pieces import Page, Piece
from hudkit.place import Anchor, Box, Place
from hudkit.showing import Words
from sketchkit.sketch import XY, Sketch
from trekkit.filing import ITSELF, FileGame
from trekkit.pickups import Pickup
from trekkit.signs import FIGURE, As, parcel, pickup_as, pips, thing_as
from trekkit.snake import SnakeGame
from trekkit.things import Kind, Thing
from trekkit.trek import TrekGame
from trekkit.wilds import WildGame

F = TypeVar("F", bound=FileGame)

TRAIL = 0.18
"""How wide a trail is, in cells."""
LETTER = 0.6
"""How tall a letter is, in cells."""
LINE = 0.55
"""How tall the words above the field are, in cells; those below are a little smaller."""


class FileLook(Generic[F]):
    """How the ground and the line are drawn."""

    def __init__(
        self, pieces: Iterable[Piece[Any]] = (), *, top: float = 0, bottom: float = 0
    ) -> None:
        """Put ``pieces`` round the field, which leaves ``top`` and ``bottom`` cells for them."""
        self.page: Page[Any] = Page(pieces)
        self.top, self.bottom = top, bottom

    # ----- where it is -----

    def field(self, game: F) -> Box:
        """Return where the field is drawn."""
        return Box(0, self.top, game.width, game.height - self.top - self.bottom)

    def corner(self, game: F) -> Cell:
        """Return the cell at the field's top left."""
        del game
        return 0, 0

    def shows(self, game: F, cell: Cell) -> bool:
        """Return whether ``cell`` is on the field as it's drawn now."""
        corner, field = self.corner(game), self.field(game)
        across, down = cell[0] - corner[0], cell[1] - corner[1]
        return 0 <= across < field.width and 0 <= down < field.height

    def place(self, game: F, cell: Cell) -> XY:
        """Return where ``cell``'s top left is drawn."""
        corner = self.corner(game)
        return XY(cell[0] - corner[0], self.top + cell[1] - corner[1])

    def middle(self, game: F, cell: Cell) -> XY:
        """Return where the middle of ``cell`` is drawn."""
        at = self.place(game, cell)
        return XY(at.x + 0.5, at.y + 0.5)

    # ----- all of it -----

    def draw(self, sketch: Sketch, game: F) -> None:
        """Draw the words, the ground, what's on it, and the line over them."""
        self.page.draw(sketch, Box(0, 0, game.width, game.height), game)
        self.ground(sketch, game)
        self.things(sketch, game)
        self.line(sketch, game)
        self.over(sketch, game)

    def ground(self, sketch: Sketch, game: F) -> None:
        """Draw the field's frame and chequer, in the ground worn."""
        field = self.field(game)
        sketch.frame(*field.sides)
        fill = game.worn.chequer(sketch.colours)
        for row in range(int(field.height)):
            for column in range(row % 2, int(field.width), 2):
                sketch.box(column, self.top + row, 1, 1, fill=fill)

    def things(self, sketch: Sketch, game: F) -> None:
        """Draw what's on the ground."""

    # ----- the line -----

    def line(self, sketch: Sketch, game: F) -> None:
        """Draw everyone in it, the leader last, then its trail."""
        head = game.line.head
        runs = self._runs(game)
        for run in runs:
            for cell in run:
                if cell != head:
                    self.one(sketch, game, self.middle(game, cell), leader=False)
        self.one(sketch, game, self.middle(game, head), leader=True)
        if game.worn.trail:
            width = sketch.pixels(TRAIL)
            for run in runs:
                for a, b in pairwise(self.middle(game, cell) for cell in run):
                    sketch.line(a, b, colour=game.worn.trail, width=width)

    def one(self, sketch: Sketch, game: F, middle: XY, *, leader: bool) -> None:
        """Draw one of the line, the leader ringed."""
        colours, worn = sketch.colours, game.worn
        if leader:
            sketch.circle(middle, FIGURE, fill=worn.leader or colours.primary, line=colours.text)
        else:
            sketch.circle(middle, FIGURE, fill=worn.followers(colours))

    def over(self, sketch: Sketch, game: F) -> None:
        """Mark where it ended: the leader, and where it met itself."""
        if game.fell is None:
            return
        line = game.worn.fall or sketch.colours.red
        if game.fell.into == ITSELF:
            sketch.circle(self.middle(game, game.fell.cell), 0.3, line=line)
        sketch.circle(self.middle(game, game.line.head), FIGURE, line=line)

    def _runs(self, game: F) -> list[list[Cell]]:
        """Return the line's cells in sight, the back first, in unbroken runs."""
        runs: list[list[Cell]] = [[]]
        for cell in reversed(game.line.cells):
            if self.shows(game, cell):
                runs[-1].append(cell)
            elif runs[-1]:
                runs.append([])
        return [run for run in runs if run]


class SnakeLook(FileLook[SnakeGame]):
    """How the classic is drawn."""

    def __init__(
        self,
        food: As = As(parcel, "red", worn=True),  # noqa: B008 - it's frozen
        filled: str = "Every cell filled!",
        pieces: Iterable[Piece[Any]] = (),
        *,
        top: float = 0,
        bottom: float = 0,
    ) -> None:
        """Draw its food as ``food``, and say ``filled`` once it's won."""
        super().__init__(pieces, top=top, bottom=bottom)
        self.food = food
        self.filled = filled

    def things(self, sketch: Sketch, game: SnakeGame) -> None:
        """Draw the food."""
        if game.food is not None:
            fill = _fill(self.food, sketch, game)
            self.food.shape(sketch, self.place(game, game.food), fill)

    def over(self, sketch: Sketch, game: SnakeGame) -> None:
        """Mark where it ended, or say it's filled."""
        super().over(sketch, game)
        if game.won:
            middle, points = self.field(game).centre, sketch.points(1)
            sketch.text(middle.x, middle.y - 2, self.filled, points=points, bold=True)


class TrekLook(FileLook[TrekGame]):
    """How a trek is drawn."""

    def __init__(
        self,
        signs: Mapping[Kind | Pickup, As] | None = None,
        pieces: Iterable[Piece[Any]] = (),
        *,
        top: float = 0,
        bottom: float = 0,
    ) -> None:
        """Draw what's in ``signs`` as it says, and the rest from what each does."""
        super().__init__(pieces, top=top, bottom=bottom)
        self.signs = dict(signs or {})

    def sign(self, what: Kind | Pickup) -> As:
        """Return what stands for ``what``."""
        found = self.signs.get(what)
        if found is None:
            found = thing_as(what) if isinstance(what, Kind) else pickup_as(what)
            self.signs[what] = found
        return found

    def corner(self, game: TrekGame) -> Cell:
        """Return the window's corner, in the wilds."""
        return game.window.corner if isinstance(game, WildGame) else (0, 0)

    def things(self, sketch: Sketch, game: TrekGame) -> None:
        """Draw what's in sight: what stays put, the pickups, then those that get about.

        So one moving doesn't change the order the rest are drawn in.
        """
        field = self.field(game)
        things, pickups = game.ground.over(self.corner(game), int(field.width), int(field.height))
        for thing in things:
            if not thing.kind.walks:
                self.thing(sketch, game, thing)
        for cell, pickup in pickups:
            sign = self.sign(pickup)
            sign.shape(sketch, self.place(game, cell), _fill(sign, sketch, game))
        for thing in things:
            if thing.kind.walks:
                self.thing(sketch, game, thing)

    def thing(self, sketch: Sketch, game: TrekGame, thing: Thing) -> None:
        """Draw ``thing``: its shape, its letter, the health it has left, and a ring at rest."""
        sign, at = self.sign(thing.kind), self.place(game, thing.cell)
        colours = sketch.colours
        sign.shape(sketch, at, sign.fill(colours))
        if thing.resting:
            sketch.circle(XY(at.x + 0.5, at.y + 0.5), 0.42, line=colours.red)
        if sign.letter:
            points = sketch.points(LETTER)
            sketch.text(at.x + 0.5, at.y + 0.5, sign.letter, colour=colours.bg, points=points)
        pips(sketch, at, thing.health)

    def over(self, sketch: Sketch, game: TrekGame) -> None:
        """Mark what the party's stalled at, and where it ended."""
        colours = sketch.colours
        if game.stalled and game.bumped is not None:
            if self.shows(game, game.bumped):
                at = self.place(game, game.bumped)
                sketch.box(at.x, at.y, 1, 1, line=colours.red)
            sketch.circle(self.middle(game, game.line.head), FIGURE, line=colours.amber)
        super().over(sketch, game)


def _fill(sign: As, sketch: Sketch, game: FileGame) -> str:
    worn = game.worn.food if sign.worn else None
    return worn or sign.fill(sketch.colours)


# ----- the words round it -----


def held(game: TrekGame) -> str:
    """Return the keys held, in words (``""``: none)."""
    return f"{game.keys} key{'s' if game.keys > 1 else ''}" if game.keys else ""


def furthest(game: WildGame) -> str:
    """Return the furthest ring reached, and the keys held."""
    return " · ".join(filter(None, (f"Furthest ring {game.furthest}", held(game))))


def having(game: TrekGame, pickups: Iterable[Pickup]) -> str:
    """Return which of ``pickups`` are doing something, for how many seconds, and blocks left."""
    said = []
    for pickup, seconds in game.had.shown(pickups):
        blocks = game.had.charges_left(pickup)
        left = f", {blocks} block{'s' if blocks > 1 else ''}" if blocks else ""
        said.append(f"{pickup.name} {seconds}s{left}")
    return " · ".join(said)


def usual(
    pickups: Sequence[Pickup],
    idle: Callable[[Any], str] = lambda _game: "",
    width: float = 24,
) -> tuple[Piece[Any], ...]:
    """Return the words round a wild trek ``width`` across: a cell above it, and one below.

    Above: the ring the leader's in, the furthest and the keys, and how many are in the party.
    Below: what ``pickups`` are doing something, or else what ``idle`` says.
    """

    def above(key: str, across: float, says: Callable[[Any], str], *, bold: bool) -> Words[Any]:
        return Words(key, Place(Anchor.TOP, 8, LINE, across, (1 - LINE) / 2), says, bold=bold)

    side = 0.38 * width
    below = Place(Anchor.BOTTOM, width, 0.5, 0, 0.25)
    return (
        above("ring", -side, lambda game: f"Ring {game.ring}", bold=True),
        above("furthest", 0, furthest, bold=False),
        above("party", side, lambda game: f"Party {game.line.length}", bold=True),
        Words("having", below, lambda game: having(game, pickups),
              lambda _game, colours: colours.amber, bold=True),
        Words("idle", below, idle, lambda _game, colours: colours.muted,
              shown=lambda game: not game.had.left),
    )  # fmt: skip
