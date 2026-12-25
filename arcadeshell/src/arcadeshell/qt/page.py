"""A game's page on the desktop: the way back, the score bar, the game, and how to play.

Each finished game goes to the app (:meth:`~arcadeshell.host.GameHost.finished`),
and so does each prize the game earns as it's played; the records (a top 10 at
each variant, its best the record to beat) come from it, and the variant last
picked (such as a difficulty) is remembered by it. A game that wins, or places
in the top 10, shows the records (:class:`~arcadeshell.qt.standings.StandingsDialog`).
Esc and the back button go back (Esc only if it doesn't pause: the spec's ``pause_key``).
An app adds its own buttons (such as Prizes) to :attr:`GamePage.extras`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from arcadeshell.host import GameHost
from arcadeshell.offer import Offer
from arcadeshell.qt.score_bar import ScoreBar
from arcadeshell.qt.standings import StandingsDialog
from arcadeshell.qt.style import set_kind
from arcadeshell.qt.tool_row import ToolRow
from arcadeshell.qt.view import GameView
from arcadeshell.records import after_game, record_text, shows_after
from arcadeshell.spec import GameSpec, shut_variants
from recordkit.board import Board
from recordkit.entry import Entry, utc_now
from recordkit.ranking import Ranking


class GamePage(QWidget):
    """One game, full size: :meth:`play` puts a game on it."""

    def __init__(
        self,
        host: GameHost,
        back: Callable[[], None],
        back_text: str = "‹ Back",
        parent: QWidget | None = None,
    ) -> None:
        """Build the page for ``host``; ``back`` leaves it (the back button, or Esc)."""
        super().__init__(parent)
        self.host = host
        self._leave = back
        self.records = Board(Ranking.HIGHEST)  # the game's top 10 at the variant played
        self.standings: StandingsDialog | None = None  # the records shown after the last game
        self._prizes = 0  # the prizes the game on the page has earned and were kept
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        self.top = QWidget()
        top = QHBoxLayout(self.top)
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(14)
        self.back = QPushButton(back_text)
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Go back (Esc)")
        self.back.clicked.connect(lambda _checked=False: self._leave())
        top.addWidget(self.back)
        self.title = QLabel("")
        self.title.setObjectName("pageTitle")
        top.addWidget(self.title)
        top.addStretch(1)
        self.extras = QHBoxLayout()
        """Where an app puts its own buttons, at the top right."""
        self.extras.setSpacing(8)
        top.addLayout(self.extras)
        outer.addWidget(self.top)

        self.bar = ScoreBar()
        outer.addWidget(self.bar)
        self.view = GameView(host)
        outer.addWidget(self.view, 1)
        self.tools = ToolRow(self.use_tool)
        outer.addWidget(self.tools)
        self.alone = False  # the game fills the page (fill)
        self.controls = QLabel("")
        self.controls.setObjectName("faint")
        self.controls.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.controls.setWordWrap(True)  # (a long help line wraps, not widens the window)
        outer.addWidget(self.controls)

        self.bar.pause.clicked.connect(lambda _checked=False: self._toggle_pause())
        self.bar.map.clicked.connect(lambda _checked=False: self._toggle_map())
        self.bar.again.clicked.connect(lambda _checked=False: self.new_game())
        self.view.changed.connect(self.show_play)
        self.view.changed.connect(self._keep_prizes)
        self.view.finished.connect(self._finished)
        self.view.left.connect(back)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Go back on Esc; a number picks what's on offer, or uses a tool.

        (The game passes on keys it doesn't use.)
        """
        number = event.key() - Qt.Key.Key_1  # (0: the first)
        if event.key() == Qt.Key.Key_Escape:
            self._leave()
            event.accept()
        elif (offer := self._offer()) is not None and number >= 0:
            if number < len(offer.choices):
                self.view.choose(offer.choices[number].key)
            event.accept()
        elif 0 <= number < len(self.tools.buttons):
            self.use_tool(list(self.tools.buttons)[number])
            event.accept()
        else:
            super().keyPressEvent(event)

    def fill(self) -> None:
        """Give the game the whole page: nothing round it (its own HUD and menus say it all)."""
        self.alone = True
        for widget in (self.top, self.bar, self.tools, self.controls):
            widget.hide()
        self.view.margin = 0.0

    def play(self, spec: GameSpec[Any], seed: int | None = None) -> None:
        """Put a new game of ``spec`` on the page (from ``seed``, or a random one)."""
        self.title.setText(f"{spec.icon} {spec.name}".strip())
        pause = spec.pause_label
        leave = "" if spec.pause_key == "Escape" or self.view.menu_on_esc else "  ·  Esc goes back"
        self.controls.setText(f"{spec.controls}  ·  {pause} pauses{leave}".lstrip(" ·"))
        self.bar.pause.setToolTip(f"Pause or carry on ({pause})")
        status = spec.status_caption if spec.status is not None else None
        self.bar.set_captions(spec.counter, timed=spec.timed, status=status)
        self.bar.again.setText(spec.new_label)
        variant = spec.variant_or_first(self.host.variant(spec))
        self.bar.pickers.set_variants(
            spec.variants, variant, self.pick, spec.modes,
            groups=spec.groups, lists_groups=spec.lists_groups, mode_label=spec.mode_label,
        )  # fmt: skip
        self.view.load(spec, seed, variant, self.host.player(spec))
        self._show_shut()
        self.bar.map.setVisible(self.view.play is not None and self.view.play.has_map)
        self.read_records()

    def pick(self, variant: str) -> None:
        """Start a new game at ``variant`` (and its mode, if any), and have it remembered."""
        spec = self.view.spec
        if spec is None:
            return
        self.host.remember_variant(spec, variant)
        self.bar.pickers.show_chosen(variant, modes=bool(spec.modes))
        self.view.load(spec, variant=variant, player=self.host.player(spec))
        self._show_shut()
        self.read_records()
        self.view.setFocus()

    def show_sample(self, variant: str, player: Any, ready: Callable[[Any], None]) -> None:
        """Show a game at ``variant`` for ``player``, made ``ready`` to look at, standing still.

        A tour's (:mod:`arcadeshell.qt.tour.game`): it isn't remembered as picked, and
        :meth:`play` puts a real game back.
        """
        spec = self.view.spec
        if spec is None:
            return
        self.bar.pickers.show_chosen(variant, modes=bool(spec.modes))
        self.view.load(spec, variant=variant, player=player)
        play = self.view.play
        assert play is not None  # (just loaded)
        play.still = True
        ready(play.game)
        self._show_shut()
        self.read_records()

    def new_game(self) -> None:
        """Start again (the player as they are now: they may have levelled up)."""
        spec = self.view.spec
        self.view.again(self.host.player(spec) if spec is not None else None)
        self._show_shut()
        self.read_records()
        self.view.setFocus()

    def use_tool(self, key: str) -> None:
        """Use what the player carries by its ``key`` (its button, or its number key)."""
        if self.view.play is None:
            return
        said = self.view.play.use_tool(key)
        if said:
            self.host.say(said)
        self.view.update()
        self.show_play()

    def _offer(self) -> Offer | None:
        """Return what the game on the page offers now, if anything."""
        return self.view.play.offer() if self.view.play is not None else None

    def _show_shut(self) -> None:
        """Put a lock by each variant whose game won't open for the player as they are now."""
        spec = self.view.spec
        if spec is not None:
            shut = shut_variants(spec, self.host.player(spec), self.view.variant)
            self.bar.pickers.show_shut(shut)

    def opened(self) -> None:
        """Hand the keyboard to the game, now the page is in view."""
        self.view.setFocus()

    def closing(self) -> None:
        """Stop the game's clock: the page is going."""
        self.view.set_paused(True)
        self.view.stop()

    def _toggle_pause(self) -> None:
        self.view.set_paused(not self.view.paused)
        self.view.setFocus()

    def _toggle_map(self) -> None:
        play = self.view.play
        if play is not None:
            self.view.show_map(not play.mapping)
        self.view.setFocus()

    def read_records(self) -> None:
        """Read the record to beat, from the app."""
        spec = self.view.spec
        if spec is not None:
            self.records = self.host.records(spec, self.view.variant)
            self.show_play()

    def record_text(self) -> str:
        """Return the record to beat: the best score, or the fastest win (a dash before one)."""
        game = self.view.game
        return record_text(self.records, game.score if game is not None else 0)

    def show_play(self) -> None:
        """Show the latest counter, record and time."""
        spec, game, play = self.view.spec, self.view.game, self.view.play
        if spec is not None and game is not None and play is not None:
            self.bar.show_play(
                spec.shown(game),
                self.record_text(),
                spec.time_of(game),
                paused=self.view.paused,
                status=spec.status(game) if spec.status is not None else "",
                mapping=play.mapping,
            )
            if not self.alone:  # (showing them would show their row)
                self.tools.show_tools(play.tools())

    def _keep_prizes(self) -> None:
        """Hand the app each prize the game has earned since the last look (a new game: none)."""
        spec, game = self.view.spec, self.view.game
        if spec is None or game is None:
            return
        earned = spec.prizes(game)
        if earned < self._prizes:  # a new game
            self._prizes = 0
        while self._prizes < earned:
            said = self.host.prize_earned(spec)
            if said is None:
                return
            self._prizes += 1
            if said:
                self.host.say(said)

    def _finished(self) -> None:
        spec, game = self.view.spec, self.view.game
        if spec is None or game is None:
            return
        variant = self.view.variant
        entry = Entry(game.score, game.seconds, won=game.won, at=utc_now())
        board, place = self.records.with_entry(entry)
        said = self.host.finished(spec, game, variant)
        if said:
            self.host.say(said)
        self._show_shut()  # (a win may open another)
        self.records = board
        self.show_play()
        if spec.pops_records and shows_after(entry, place):
            self.standings = StandingsDialog(
                spec,
                variant,
                after_game(board, entry, place),
                boards=lambda chosen: self.host.records(spec, chosen),
                again=self.new_game,
                parent=self,
            )
            self.standings.open()
