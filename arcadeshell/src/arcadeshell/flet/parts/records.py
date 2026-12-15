"""A phone game's records: the record to beat, the variant, a finished game and its prizes.

:class:`GameRecords` is the part of the game screen that reads the record to
beat from the app, has the variant last picked (such as a difficulty)
remembered, and hands the app each finished game, and each prize as it's
earned, saying what the app says about them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

from arcadeshell.flet.parts.state import GameState
from arcadeshell.spec import join_variant, split_variant


class GameRecords(GameState):
    """A game screen's records and variants (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def new_game(self, variant: str | None = None) -> None:
            """Start again (the screen itself)."""

    def record_text(self) -> str:
        """Return the record to beat: the best score, or the fastest win (a dash before one)."""
        return self.records.text(timed=self.spec.timed, score=self.play.game.score)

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
        game = self.play.game
        said = self.host.finished(self.spec, game, self.play.variant)
        if said:
            self.host.say(said)
        self.records.note(game.score, game.seconds, won=game.won)
