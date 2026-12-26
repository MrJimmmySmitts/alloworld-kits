"""A deal of a solitaire, played: :class:`SolitaireGame`, from a :class:`Setup` (no toolkit).

Everything a solitaire's player does is here: tapping, dragging, the keys, the buttons, undoing,
hints, finishing, the clock (from the first thing they do) and winning. A game says what its
solitaires are, and how its cards look::

    YUKON = Setup(rules, rows=(". . . " + "home " * 4, "column " * 7),
                  deals=partial(Proven.shipped, "mygame.data", "yukon.txt"))
    game = SolitaireGame(seed, YUKON, MyLook(), frame=UPRIGHT)

One with more on its table inherits from it, and adds to :meth:`SolitaireGame.buttons` or
:meth:`SolitaireGame.pieces`.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from arcadekit.core import ArcadeGame, Control
from arcadekit.vector import Vec
from cardkit.advice import Advice
from cardkit.frame import LIES, WIDE, Frame
from cardkit.guided import Guided
from cardkit.helping import BUTTON_ROUND, helpers
from cardkit.layout import Stacked
from cardkit.look import CardLook
from cardkit.pieces import Cards
from cardkit.proven import Proven
from cardkit.solitaire import Round, Solitaire
from cardkit.table import Spot
from hudkit.buttons import Button
from hudkit.pieces import Page, Piece
from hudkit.place import Box, Place
from sketchkit.sketch import Sketch

KEYS: Mapping[str, Control] = {
    "Return": Control.ACTION,  # (once it's over, a new game)
    "Enter": Control.ACTION,
    "Down": Control.DOWN,
    "D": Control.DOWN,
    "Z": Control.ALT,
    "Backspace": Control.ALT,
    "H": Control.USE,
    "F": Control.BOOST,
}
"""Enter or D turns the stock, Z undoes, H hints and F finishes."""


@dataclass(frozen=True)
class Setup:
    """One solitaire, ready to play: its rules, its seats, its deals and how to advise on it."""

    solitaire: Solitaire
    rows: Sequence[str]  # where each pile is (:func:`cardkit.layout.seated`)
    deals: Callable[[], Proven] | None = None  # (None: a seed is its deal's number)
    advice: Advice = field(default_factory=Advice)
    lies: Mapping[str, Stacked] = field(default_factory=lambda: LIES)
    widest: float | None = None  # its cards, at most (None: the frame's), if columns grow long

    def number(self, seed: int) -> int:
        """Return the deal ``seed`` picks."""
        return seed if self.deals is None else self.deals().pick(seed)


class SolitaireGame(ArcadeGame):
    """One deal of one solitaire."""

    def __init__(
        self, seed: int, setup: Setup, look: CardLook | None = None, *, frame: Frame = WIDE
    ) -> None:
        """Deal ``setup``'s solitaire onto a table shaped by ``frame``."""
        super().__init__(seed)
        self.frame = frame
        self.width, self.height = frame.width, frame.height
        self.look = look or CardLook()
        self.deal = setup.number(seed)
        solitaire = setup.solitaire
        self.top = Guided(
            Round(solitaire, solitaire.deal(self.deal)),
            frame.seated(setup.rows, setup.lies, setup.widest),
            setup.advice,
        )
        self.page: Page[Any] = Page(self.pieces())

    # ----- what's on the table, for a game to add to -----

    @property
    def button_looks(self) -> dict[str, Any]:
        """Return how its buttons look, to make another with."""
        return {"size": self.frame.words, "radius": BUTTON_ROUND, "dims": self.look.cloth}

    def buttons(self) -> list[Button[Any]]:
        """Return its buttons, in order."""
        return helpers(**self.button_looks)

    def pieces(self) -> list[Piece[Any]]:
        """Return all that's on the table, from the cloth up."""
        buttons = self.buttons()
        for button, box in zip(buttons, self.frame.buttons(len(buttons)), strict=True):
            button.place = Place.fixed(box)
        cloth, cards = Piece[Any]("cloth", None, _cloth), TableCards("piles")
        return [cloth, cards, *buttons, Caption("caption", None)]

    def draw(self, sketch: Sketch) -> None:
        """Draw it all."""
        self.page.draw(sketch, self.frame.whole, self)

    def redraw(self) -> None:
        """Note that something changed how it looks."""
        self.top.changes += 1

    # ----- how it stands -----

    @property
    def playable(self) -> bool:
        """Return whether there's anything left for the player to do."""
        return not self.over and not self.top.finishing

    @property
    def moves(self) -> int:
        """Return how many moves have been made (undoing one doesn't make it fewer)."""
        return self.top.play.made

    @property
    def home(self) -> int:
        """Return how many cards are home."""
        return self.top.play.solitaire.home(self.top.table)

    @property
    def note(self) -> str:
        """Return what there is to tell the player now (``""``: nothing)."""
        if self.over:
            return ""
        if self.top.stuck:
            return "No moves left: Undo, or Restart"
        return "No useful move in sight: Undo a few" if self.top.no_hint else ""

    @property
    def seen(self) -> Hashable:
        """Return what decides how it looks: while cards glide, every step does."""
        return self.top.changes, self.ticks if self.top.gliding else 0

    # ----- what the player does -----

    def _does(self, act: Callable[[], object]) -> None:
        """Do something to the cards: the clock starts with the first that changes anything."""
        before = self.top.changes
        act()
        if self.top.changes != before:
            self.start()
        self.score = self.home

    def undo(self) -> None:
        """Take the last move back."""
        self._does(self.top.undo)

    def restart(self) -> None:
        """Put the cards back as they were dealt (which can be undone, like a move)."""
        self._does(self.top.restart)

    def turn(self) -> None:
        """Turn the stock."""
        self._does(self.top.turn)

    def ask(self) -> None:
        """Light a move worth making for a moment (or say there's none)."""
        self._does(self.top.ask)

    def finish(self) -> None:
        """Take every card home, one after another, if that's all that's left to do."""
        self._does(self.top.finish)

    # ----- as arcadekit tells it -----

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Press a button, turn the stock, or send the card there where it goes."""
        at = Vec(x, y)
        if self.page.press(at, self.frame.whole, self) is None:
            self._does(lambda: self.top.tap(at, home=alt))

    def grabbed(self, x: float, y: float) -> None:
        """Pick up the cards there, if they lift."""
        self._does(lambda: self.top.pick_up(Vec(x, y)))

    def aimed(self, x: float, y: float) -> None:
        """Carry them along."""
        self.top.carry(Vec(x, y))

    def dropped(self, x: float, y: float) -> None:
        """Put them down on the pile they cover most of that takes them, or back."""
        self._does(lambda: self.top.put_down(Vec(x, y)))

    def lost(self) -> None:
        """Let them go: they glide back where they were."""
        self.top.let_go()

    def pressed(self, control: Control) -> None:
        """Play by the keys (:data:`KEYS`)."""
        does = {
            Control.ACTION: self.turn,
            Control.DOWN: self.turn,
            Control.ALT: self.undo,
            Control.USE: self.ask,
            Control.BOOST: self.finish,
        }.get(control)
        if does is not None:
            does()

    def update(self) -> None:
        """Let what's moving move, and see whether it's won: the last card home, and at rest."""
        self.top.step()
        self.score = self.home
        if not self.top.gliding and self.top.play.solitaire.won(self.top.table):
            self.won = True
            self.end()


class TableCards(Cards[SolitaireGame]):
    """The cards, and the empty places for them (but no empty columns once it's over)."""

    def bare(self, game: SolitaireGame, spot: Spot) -> bool:
        """Return whether ``spot`` isn't drawn: there's room there for the game's ending."""
        return game.over and spot.kind == game.top.play.solitaire.dealt.kind


class Caption(Piece[SolitaireGame]):
    """The deal's number."""

    def takes(self, game: SolitaireGame) -> bool:
        """Return that it lets the pointer through."""
        del game
        return False

    def draw(self, sketch: Sketch, box: Box, game: SolitaireGame) -> None:
        """Write it where the frame says."""
        del box
        frame, at = game.frame, game.frame.caption
        sketch.text(at.x, at.y, f"Deal {game.deal}", colour=sketch.colours.muted,
                    points=sketch.points(frame.words))  # fmt: skip


def _cloth(sketch: Sketch, box: Box, game: SolitaireGame) -> None:
    colours = sketch.colours
    sketch.box(*box.sides, fill=game.look.cloth(colours), line=colours.border, radius=1.5)
