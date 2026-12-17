"""A phone game's records: the record to beat, the variant, a finished game and its prizes.

:class:`GameRecords` is the part of the game screen that reads the records (a
top 10 at each variant, its best the record to beat) from the app, has the
variant last picked (such as a difficulty) remembered, and hands the app each
finished game, and each prize as it's earned, saying what the app says about
them. A game that wins, or places in the top 10, pops up the records
(:class:`~arcadeshell.flet.standings.StandingsPopup`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

from arcadeshell.flet.parts.state import GameState
from arcadeshell.flet.standings import StandingsPopup
from arcadeshell.records import after_game, record_text, shows_after
from arcadeshell.spec import join_variant, split_variant
from recordkit.entry import Entry, utc_now


class GameRecords(GameState):
    """A game screen's records and variants (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def new_game(self, variant: str | None = None) -> None:
            """Start again (the screen itself)."""

        def show_shut(self) -> None:
            """Put a lock by each size that won't open (the screen itself)."""

    def record_text(self) -> str:
        """Return the record to beat: the best score, or the fastest win (a dash before one)."""
        return record_text(self.records, self.play.game.score)

    def pick(self, variant: str) -> None:
        """Start a new game at ``variant`` (with its mode, if any), and have it remembered."""
        self.host.remember_variant(self.spec, variant)
        plain, mode = split_variant(variant) if self.spec.modes else (variant, "")
        if isinstance(self.variants, ft.Dropdown):
            self.variants.value = plain
        elif self.variants is not None:
            self.variants.selected = [plain]
        if self.modes is not None:
            self.modes.selected = [mode]
        self.new_game(variant)

    def pick_variant(self, variant: str) -> None:
        """Start a new game at ``variant`` (such as a size), in the mode being played."""
        _plain, mode = split_variant(self.play.variant) if self.spec.modes else ("", "")
        self.pick(join_variant(variant, mode))

    def pick_mode(self, mode: str) -> None:
        """Start a new game in ``mode``, at the variant being played."""
        plain, _mode = split_variant(self.play.variant)
        self.pick(join_variant(plain, mode))

    def _read_records(self) -> None:
        self.records = self.host.records(self.spec, self.play.variant)

    def _keep_prizes(self) -> None:
        """Hand the app each prize the game has earned since the last look (a new game: none)."""
        earned = self.spec.prizes(self.play.game)
        if earned < self._prizes:  # a new game
            self._prizes = 0
        while self._prizes < earned:
            said = self.host.prize_earned(self.spec)
            if said is None:
                return
            self._prizes += 1
            if said:
                self.host.say(said)

    def _finished(self) -> None:
        game, spec, variant = self.play.game, self.spec, self.play.variant
        entry = Entry(game.score, game.seconds, won=game.won, at=utc_now())
        board, place = self.records.with_entry(entry)
        said = self.host.finished(spec, game, variant)
        if said:
            self.host.say(said)
        self.show_shut()  # (a win may open another)
        self.records = board
        if shows_after(entry, place):
            self.standings = StandingsPopup(
                self.host.page,
                spec,
                variant,
                after_game(board, entry, place),
                boards=lambda chosen: self.host.records(spec, chosen),
                again=self.new_game,
                colours=self.host.colours,
            )
            self.standings.show()
