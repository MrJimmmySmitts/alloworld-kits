"""A game as an app of its own, with nothing written for it but the game (no toolkit).

:func:`alone` makes arcadeshell's :class:`~arcadeshell.app.App` from the game's spec, its two
themes and its name. Its host is a :class:`Keeper`: it keeps the records (a top 10 for each
variant) and the variant last picked, in a small checked file on this device. A game with more to
keep (a level, coin) makes a host of its own instead.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from arcadekit.core import ArcadeGame
from arcadeshell.app import App
from arcadeshell.spec import GameSpec
from recordkit.board import Board
from recordkit.book import RecordBook
from recordkit.entry import Entry, utc_now
from recordkit.words import value_text
from savekit import check, jsonfile, place
from savekit.check import DamagedError
from sketchkit.palette import Palette

__all__ = ["App", "GameSpec", "Keeper", "Save", "alone"]

VERSION = 1
NAME = "save.json"
MOST_BYTES = 256 * 1024  # a top 10 for every variant is a few thousand
LONGEST = 60  # letters in a variant's key


@dataclass
class Save:
    """What's kept between games: the records, and the variant last picked."""

    variant: str = ""
    records: RecordBook = field(default_factory=RecordBook)

    def to_dict(self) -> dict[str, Any]:
        """Return the save as JSON can hold it."""
        return {
            "version": VERSION,
            "variant": self.variant,
            "records": self.records.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: object) -> Save:
        """Return the save ``data`` holds, checked.

        Raises:
            DamagedError: if it isn't a save of this version.
        """
        if not isinstance(data, dict):
            raise DamagedError("not a save")
        if data.get("version") != VERSION:
            raise DamagedError(f"version {data.get('version')!r}, not {VERSION}")
        return cls(
            variant=check.text(data.get("variant", ""), "variant", LONGEST),
            records=RecordBook.from_dict(data.get("records", {})),
        )


class Keeper:
    """The save at ``path``, kept for the screens."""

    def __init__(
        self,
        path: Path,
        colours: Palette,
        tell: Callable[[str], None],
        changed: Callable[[], None] = lambda: None,
    ) -> None:
        """Read the save (a damaged one is put aside, and ``tell`` hears why)."""
        self.path = path
        self.colours = colours
        self.say = tell
        self.changed = changed
        self.save, why = jsonfile.load(path, Save.from_dict, Save, MOST_BYTES)
        if why:
            tell(f"The save was damaged ({why}), so the records start afresh.")

    def player(self, spec: GameSpec[Any]) -> None:
        """Return who's playing: nobody in particular."""

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked."""
        del spec
        return self.save.variant

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Remember that ``variant`` was picked."""
        del spec
        self.save.variant = variant
        self._store()

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
        """Return the ten best at ``variant``."""
        return self.save.records.board(variant, spec.ranking)

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Note a finished game and write the save; return what to say about it."""
        entry = Entry(game.score, game.seconds, won=game.won, at=utc_now())
        best = self.records(spec, variant).best
        place_taken = self.save.records.note(variant, entry, spec.ranking)
        self._store()
        self.changed()
        said = value_text(entry, spec.ranking)
        if place_taken == 1:
            return f"{said}, your best yet."
        return said if best is None else f"{said}. Your best is {value_text(best, spec.ranking)}."

    def prize_earned(self, spec: GameSpec[Any]) -> str | None:
        """Keep no prizes: on its own, a game has none."""

    def lines(self, spec: GameSpec[Any]) -> tuple[str, ...]:
        """Return the best at each variant (or at the game, if it has none), a line each."""
        lines = []
        for key, name in spec.variants or (("", spec.name),):
            best = self.records(spec, key).best
            said = "none yet" if best is None else value_text(best, spec.ranking)
            lines.append(f"{name}: {said}")
        return tuple(lines)

    def _store(self) -> None:
        jsonfile.write(self.path, self.save.to_dict())


def alone(
    spec: GameSpec[Any], light: Palette, dark: Palette, size: tuple[int, int] = (1000, 800)
) -> App[Keeper]:
    """Return ``spec``'s game as an app of its own, in a window of ``size``.

    Its save is in the app's folder on this device, named for the spec's ``key``; the
    environment's ``<KEY>_HOME`` puts it elsewhere (a throwaway save, to try the game).
    """
    folder = "".join(letter for letter in spec.name if letter.isalnum())
    return App(
        title=spec.name,
        name=spec.key,
        spec=spec,
        light=light,
        dark=dark,
        make_host=Keeper,
        save_path=lambda: place.save_dir(f"{spec.key.upper()}_HOME", folder, spec.key) / NAME,
        level_text=lambda _host: "",
        record_lines=lambda host: host.lines(spec),
        size=size,
    )
