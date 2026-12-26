"""The keeper of a game's save: what every game that stands alone needs of its host (no toolkit).

A :class:`Keeper` is the :class:`~arcadeshell.app.AppHost` the window and the phone are given. It
keeps what the game's :class:`~alloengine.progress.Progression` describes, and writes it at once.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from alloengine.progress import Noted, PerVariant, Pick, Progression, renamed
from arcadekit.core import ArcadeGame
from arcadekit.growth import Levels, Progress
from arcadeshell.spec import GameSpec, join_variant
from recordkit.board import Board
from recordkit.entry import Entry, utc_now
from recordkit.kept import Records
from recordkit.words import value_text
from savekit.fields import OneOf
from savekit.kept import Kept
from savekit.unfinished import LeftOff, Unfinished
from sketchkit.palette import Palette

NO_LEVELS = Levels(step=1, top=1)


class Keeper:
    """The save at ``path``, kept for the screens; ``changed`` hears of each game noted."""

    def __init__(  # noqa: PLR0917 - the four an app gives its host, after the game's own two
        self,
        spec: GameSpec[Any],
        progression: Progression,
        path: Path,
        colours: Palette,
        tell: Callable[[str], None],
        changed: Callable[[], None] = lambda: None,
    ) -> None:
        """Read the save (a damaged one is put aside, and ``tell`` hears why)."""
        self.spec = spec
        self.progression = progression
        self.colours = colours
        self.say = tell
        self.changed = changed
        self.variants = every_variant(spec)
        self._picked = OneOf(progression.variant_key, self.variants, spec.first_variant())
        self._records = Records("records", self.variants, progression.older_bests)
        self._left = LeftOff("left", self.variants)
        self._carrying_on = False
        self.save = Kept(
            path,
            (
                self._picked,
                self._records,
                *(tally.field(self.variants) for tally in progression.counted),
                *(pick.field for pick in progression.picks),
                *((self._left,) if progression.carries_on else ()),
                *progression.also,
            ),
            mend=self._mended,
        )
        if self.save.damaged:
            tell(f"The save was damaged ({self.save.damaged}), so {progression.afresh}.")

    def _mended(self, data: dict[str, Any]) -> dict[str, Any]:
        """Return an older save's ``data`` with the variants' names as they are now."""
        tables = [each.key for each in self.progression.counted if isinstance(each, PerVariant)]
        keys = (self._picked.key, self._records.key, self._left.key, *tables)
        return renamed(data, self.progression.renamed, keys)

    # ----- the player -----

    @property
    def progress(self) -> Progress:
        """Return the player's experience and level (always 1, in a game with no levels)."""
        xp, levels = self.progression.xp, self.progression.levels
        return Progress(levels or NO_LEVELS, 0 if xp is None else xp.total(self.save))

    def player(self, spec: GameSpec[Any]) -> Any:
        """Return who's playing, as the progression brings them."""
        del spec
        return self.progression.player(self)

    def picked(self, pick: Pick) -> str:
        """Return the key of what's picked (open or not: :meth:`Unlocks.picked` says)."""
        return self.save[pick.field]

    def pick(self, pick: Pick, key: str) -> None:
        """Pick ``key``, if the level's opened it, and keep it."""
        if key in (each.key for each in pick.unlocks.open(self.progress.level)):
            self.save[pick.field] = key
            self.save.store()

    # ----- the variant, and the records -----

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked (at first, the game's first)."""
        del spec
        return self.save[self._picked]

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Remember that ``variant`` was picked, if it's one of the game's."""
        del spec
        if variant in self.variants:
            self.save[self._picked] = variant
            self.save.store()

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
        """Return the ten best at ``variant``."""
        return self.save[self._records].board(variant, spec.ranking)

    # ----- a game left partway -----

    @property
    def left(self) -> Unfinished | None:
        """Return the game left partway, to carry on (``None``: there isn't one)."""
        return self.save[self._left] if self.progression.carries_on else None

    def leave_off(self, game: Unfinished) -> None:
        """Keep ``game`` as the one to carry on, in place of any other."""
        if self.progression.carries_on:
            self.save[self._left] = game
            self.save.store()

    def carry_on(self) -> None:
        """Have the next game made be the one left partway."""
        left = self.left
        if left is not None:
            self._carrying_on = True
            self.save[self._picked] = left.variant

    def carried_on(self) -> Unfinished | None:
        """Return the game to carry on, if the one being made now is to be it (only once)."""
        found = self.left if self._carrying_on else None
        self._carrying_on = False
        return found

    def _forget_left(self) -> None:
        if self.progression.carries_on:
            self.save[self._left] = None

    # ----- a game finished -----

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Note a finished game and write the save; return what to say about it."""
        progression = self.progression
        self._forget_left()
        if variant not in self.variants or not progression.counts(game):
            if progression.carries_on:
                self.save.store()
            return ""
        before = self.progress
        best = self.records(spec, variant).best
        entry = Entry(game.score, game.seconds, won=game.won, at=utc_now())
        place = self.save[self._records].note(variant, entry, spec.ranking)
        for tally in progression.counted:
            tally.note(self.save, variant, game)
        self.save.store()
        self.changed()
        now = self.progress
        opened = tuple(
            (pick.unlocks.name, each)
            for pick in progression.picks
            for each in pick.unlocks.opened(before.level, now.level)
        )
        return progression.says(
            Noted(game, variant, entry, spec.ranking, best, place,
                  now.xp - before.xp, before.level, now.level, opened)
        )  # fmt: skip

    def prize_earned(self, spec: GameSpec[Any]) -> str | None:
        """Keep no prizes: on its own, a game has none."""

    # ----- what the frame shows -----

    def level_text(self) -> str:
        """Return the level and how far into the next, such as ``Teller 2 · 1/2 wins``."""
        progression, progress = self.progression, self.progress
        if progression.levels is None:
            return ""
        into, needed = progress.into
        far = progression.top if progress.top else f"{into}/{needed} {progression.unit}"
        return f"{progression.who} {progress.level} · {far}"

    def lines(self) -> tuple[str, ...]:
        """Return the records, a line each: the progression's, or the best at each variant."""
        if self.progression.lines is not None:
            return tuple(self.progression.lines(self))
        found = []
        for key in self.variants:
            best = self.records(self.spec, key).best
            said = "none yet" if best is None else value_text(best, self.spec.ranking)
            found.append(f"{variant_name(self.spec, key)}: {said}")
        return tuple(found)


def every_variant(spec: GameSpec[Any]) -> tuple[str, ...]:
    """Return every variant of the game, in each of its modes (``""`` alone, if it has none)."""
    variants = [key for key, _name in spec.variants] or [""]
    if not spec.modes:
        return tuple(variants)
    return tuple(join_variant(key, mode) for key in variants for mode, _name in spec.modes)


def variant_name(spec: GameSpec[Any], variant: str) -> str:
    """Return the name of ``variant``, and of its mode (the game's, if it has neither)."""
    names = {}
    for key, name in spec.variants or (("", ""),):
        names[key] = name
        for mode, label in spec.modes:
            names[join_variant(key, mode)] = f"{name}, {label}" if name else label
    return names.get(variant) or spec.name
