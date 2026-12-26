"""What a game keeps between games, described: a :class:`Progression` (no toolkit).

A game says what's counted as each game finishes (its :class:`Tally`), which of those raises the
player's level, and what that opens. The save, its checking, the records and the level all follow
from it (:class:`alloengine.keeper.Keeper`)::

    WON = PerVariant("won", lambda game: 1)
    PROGRESSION = Progression(
        counts=lambda game: game.won, xp=WON, levels=Levels(step=1, top=12),
        who="Teller", unit="wins",
    )
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from arcadekit.growth import Levels
from arcadekit.unlocks import Unlock, Unlocks
from recordkit.entry import Entry
from recordkit.ranking import Ranking
from recordkit.words import value_text
from savekit.fields import Counts, Field, OneOf, Whole
from savekit.kept import Kept

if TYPE_CHECKING:
    from alloengine.keeper import Keeper

__all__ = [
    "Kinds", "Most", "Noted", "PerVariant", "Pick", "Progression", "Tally", "Total", "Unlock",
    "Unlocks",
]  # fmt: skip


@dataclass(frozen=True)
class Tally:
    """Something counted over every game: ``gains`` says what one game adds."""

    key: str
    gains: Callable[[Any], Any]

    def field(self, variants: Sequence[str]) -> Field[Any]:
        """Return how the save holds it, for a game with ``variants``."""
        raise NotImplementedError

    def note(self, save: Kept, variant: str, game: Any) -> None:
        """Count ``game``, played at ``variant``."""
        raise NotImplementedError

    def total(self, save: Kept) -> int:
        """Return what it comes to in all."""
        found = save[Field[Any](self.key)]
        return sum(found.values()) if isinstance(found, dict) else int(found)

    def at(self, save: Kept, key: str) -> int:
        """Return what it comes to at ``key`` (a variant, or a kind)."""
        found: dict[str, int] = save[Field[Any](self.key)]
        return found.get(key, 0)


@dataclass(frozen=True)
class Total(Tally):
    """A number that adds up: ``gains(game)`` is how many more."""

    def field(self, variants: Sequence[str]) -> Field[Any]:
        """Return a whole number."""
        del variants
        return Whole(self.key)

    def note(self, save: Kept, variant: str, game: Any) -> None:
        """Add what it gains."""
        del variant
        kept = Whole(self.key)
        save[kept] += int(self.gains(game))


@dataclass(frozen=True)
class Most(Total):
    """The most it's ever been: ``gains(game)`` is what it was this time."""

    def note(self, save: Kept, variant: str, game: Any) -> None:
        """Keep it, if it's more."""
        del variant
        kept = Whole(self.key)
        save[kept] = max(save[kept], int(self.gains(game)))


@dataclass(frozen=True)
class PerVariant(Tally):
    """A number for each variant: ``gains(game)`` is how many more at the one played."""

    def field(self, variants: Sequence[str]) -> Field[Any]:
        """Return a table by variant."""
        return Counts(self.key, variants)

    def note(self, save: Kept, variant: str, game: Any) -> None:
        """Add what it gains, if it's anything."""
        _add(save[Field[dict[str, int]](self.key)], variant, int(self.gains(game)))


@dataclass(frozen=True)
class Kinds(Tally):
    """A number for each of the ``kinds``: ``gains(game)`` is a table of how many more of each."""

    kinds: tuple[str, ...]

    def field(self, variants: Sequence[str]) -> Field[Any]:
        """Return a table by kind."""
        del variants
        return Counts(self.key, self.kinds)

    def note(self, save: Kept, variant: str, game: Any) -> None:
        """Add what it gains of each."""
        del variant
        gained: Mapping[str, int] = self.gains(game)
        for kind, more in gained.items():
            _add(save[Field[dict[str, int]](self.key)], kind, more)


def _add(table: dict[str, int], key: str, more: int) -> None:
    if more:
        table[key] = table.get(key, 0) + more


@dataclass(frozen=True)
class Pick:
    """Something the player picks from what their level's opened, kept under ``key``."""

    key: str
    unlocks: Unlocks[Any]

    @property
    def field(self) -> OneOf:
        """Return how the save holds it."""
        keys = tuple(each.key for each in self.unlocks.each)
        return OneOf(self.key, keys, keys[0])


@dataclass(frozen=True)
class Noted:
    """A game just noted, for what's said about it."""

    game: Any
    variant: str
    entry: Entry
    ranking: Ranking
    best: Entry | None  # before this one
    place: int | None  # where it came, from 1 (None: it didn't place)
    xp: int  # what it earned
    before: int  # the level before it
    level: int
    opened: tuple[tuple[str, Unlock], ...]  # what's opened: the name of its kind, and itself

    @property
    def best_yet(self) -> bool:
        """Return whether it's the best ever at its variant."""
        return self.place == 1

    @property
    def levelled(self) -> bool:
        """Return whether the player went up a level."""
        return self.level > self.before


def plainly(noted: Noted) -> str:
    """Return what's said of a game when it has no words of its own."""
    said = value_text(noted.entry, noted.ranking)
    if noted.best_yet:
        said += ", your best yet."
    elif noted.best is not None:
        said += f". Your best is {value_text(noted.best, noted.ranking)}."
    more = [f"You reached level {noted.level}!"] if noted.levelled else []
    more += [f"New {kind}: {each.name}." for kind, each in noted.opened]
    return " ".join([said if said.endswith(".") or not more else f"{said}.", *more])


def renamed(
    data: dict[str, Any], names: Mapping[str, str], keys: Collection[str]
) -> dict[str, Any]:
    """Return a save's ``data``, not checked yet, with its variants called by their new ``names``.

    Each of ``keys`` holds a variant's name, a table by variant, or a game with its ``variant``.
    """

    def now(name: Any) -> Any:
        return names.get(name, name) if isinstance(name, str) else name

    found = dict(data)
    for key in keys:
        value = data.get(key)
        if isinstance(value, dict):
            table = {now(name): each for name, each in value.items() if name in names}
            found[key] = {**table, **{n: each for n, each in value.items() if n not in names}}
            if "variant" in value:
                found[key]["variant"] = now(value["variant"])
        elif key in data:
            found[key] = now(value)
    return found


def _every(game: Any) -> bool:
    """Count every game."""
    del game
    return True


def _nobody(keeper: Keeper) -> Any:
    """Bring nobody in particular."""
    del keeper


@dataclass(frozen=True)
class Progression:
    """What a game keeps between games. All of it may be left out: that keeps the records."""

    tallies: tuple[Tally, ...] = ()
    counts: Callable[[Any], bool] = _every
    """Whether a finished game is noted at all (only wins, say)."""
    # ----- the player's level -----
    xp: Tally | None = None  # what raises it: its total (it needn't be in ``tallies`` too)
    levels: Levels | None = None
    picks: tuple[Pick, ...] = ()
    player: Callable[[Keeper], Any] = _nobody  # who plays, as the game wants them
    # ----- the words -----
    who: str = "Level"  # before the level's number: "Teller"
    unit: str = "XP"
    top: str = "the top level"  # said in place of how far the next is
    says: Callable[[Noted], str] = plainly
    lines: Callable[[Keeper], Sequence[str]] | None = None  # the records, as the button shows them
    afresh: str = "the records start afresh"  # what happens if the save's damaged
    # ----- the save -----
    variant_key: str = "variant"  # where it keeps the variant last picked
    older_bests: str = ""  # where a save from before the records kept the best scores
    # What a variant was called in older saves, and is now: {"": "hard"}, if there were none.
    renamed: Mapping[str, str] = field(default_factory=dict)
    carries_on: bool = False  # whether a game left partway is kept, to carry on
    also: tuple[Field[Any], ...] = field(default=())  # what else it holds, for the game to use

    def __post_init__(self) -> None:
        """Refuse levels with nothing to raise them, and the other way round.

        Raises:
            ValueError: if there's one without the other, or something to open and no level.
        """
        if (self.xp is None) != (self.levels is None):
            raise ValueError("a level needs both xp and levels")
        if self.picks and self.levels is None:
            raise ValueError("what's picked opens by level, so there must be levels")

    @property
    def counted(self) -> tuple[Tally, ...]:
        """Return everything counted, what raises the level among it."""
        if self.xp is None or self.xp in self.tallies:
            return self.tallies
        return (self.xp, *self.tallies)
