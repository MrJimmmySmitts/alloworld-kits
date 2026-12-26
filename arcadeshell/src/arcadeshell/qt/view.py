"""The desktop's game view: runs a :class:`~arcadeshell.play.Play` in real time, and draws it.

A timer wakes about 60 times a second and moves the play on by the real time
since the last frame. Keys map onto the game's controls (the spec's ``keys``);
clicks go to the game in its own units. Where a phone's tap flags (the spec's
``tap_flags``), the mouse works as a finger does: a click flags (either button),
and a click held down for :data:`HOLD_MS` is the first button, as a press and
hold. The pause key (the spec's, Space unless it says) pauses and carries on, as
does losing focus (switching windows)
or the view being hidden, so a game never runs on unseen. Enter, or a double
click, starts a new game once one is over. Tab is the game's, never moving the
keyboard on to the page's buttons. Given a pause menu (:meth:`GameView.set_pause_menu`),
Esc pauses and opens it over the game, any time: menukit's screens, drawn over the
play.

A game whose spec says how it looks (``look``) is painted again only when that
changes (or it's moved or zoomed): a big puzzle isn't painted 60 times a second
just because its clock runs. A game that zooms is dragged round with the mouse
(a press that moves more than :data:`DRAG` pixels is a drag, not a click, so its
clicks count as the button's let go) and zoomed with the wheel. One with a map
shows it in place of the game (``M``, or the page's Map button); a click there
moves the view to that place, and Esc closes it.

A game whose things are dragged (the spec's ``drags``) has the main button's press wait
in the same way: moved past :data:`GRAB` pixels it picks up what was under the press;
let go sooner, it was a click.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from typing import TYPE_CHECKING, Any, Protocol

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFocusEvent,
    QFont,
    QHideEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from arcadekit.core import ArcadeGame, Control, Phase
from arcadeshell.play import Play
from arcadeshell.qt.keys import MOUSE_NAMES, qt_key, qt_key_set, qt_keys
from arcadeshell.qt.offer_panel import OfferPanel
from arcadeshell.spec import AGAIN_KEYS, MAP_KEY, GameSpec
from sketchkit.fit import Fit
from sketchkit.qt.sketch import MARGIN, QtSketch

if TYPE_CHECKING:
    from menukit.flow import Flow
    from menukit.qt.view import FlowView
    from sketchkit.palette import Palette

FRAME_MS = 16
HOLD_MS = 500  # a click held this long is a press and hold (as Flutter's long press)
DRAG = 12.0  # pixels a pressed mouse moves before it's a drag, not a click (6 caught clicks)
GRAB = 5.0  # pixels a press moves before it picks a thing up (it's meant, so sooner)
WHEEL_ZOOM = 1.0015  # the zoom for each eighth of a degree the wheel turns (a notch: 1.2)
BANNER_ALPHA = 0.94
BANNER_DROP = 16  # pixels below the top of the play area


class Coloured(Protocol):
    """Whatever gives the colours to draw in (a :class:`~arcadeshell.host.GameHost` does)."""

    @property
    def colours(self) -> Palette:
        """The colours to draw in."""
        ...


class GameView(QWidget):
    """One game being played."""

    changed = Signal()
    """Emitted after a frame that moved the game on, or a pause or a new game."""
    finished = Signal()
    """Emitted once when the game ends."""
    left = Signal()
    """Emitted when a game that's over is left (the spec's ``goes_back``)."""

    def __init__(self, host: Coloured, parent: QWidget | None = None) -> None:
        """Make an empty view; :meth:`load` puts a game in it."""
        super().__init__(parent)
        self.host = host
        self.play: Play | None = None
        self.margin: float = MARGIN  # pixels kept clear round the game
        self._pause_menu: Callable[[], Flow] | None = None
        self._menu_done: Callable[[int], None] = lambda _status: None
        self.menu: FlowView | None = None  # the pause menu, while it's open
        self.offer = OfferPanel(self.choose, self)
        self._keys: dict[Qt.Key, Any] = {}
        self._mouse_held: dict[Qt.MouseButton, Control] = {}  # by the button holding each
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.tick)
        self._hold = QTimer(self)  # a click held down, where taps flag (see _held)
        self._hold.setSingleShot(True)
        self._hold.setInterval(HOLD_MS)
        self._hold.timeout.connect(self._held)
        self._pressed_at: tuple[float, float] | None = None
        self._drag_from: tuple[float, float] | None = None  # where a drag may start, or is
        self._dragging = False
        self._carry_from: tuple[float, float] | None = None  # a press that may pick a thing up
        self._painted: Hashable | None = None  # how it looked when last painted
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(240, 180)

    # ----- what's playing -----

    @property
    def spec(self) -> GameSpec[Any] | None:
        """Return the game's spec (``None`` before one is loaded)."""
        return self.play.spec if self.play is not None else None

    @property
    def game(self) -> ArcadeGame | None:
        """Return the game being played (``None`` before one is loaded)."""
        return self.play.game if self.play is not None else None

    @property
    def variant(self) -> str:
        """Return the variant being played (``""`` if none)."""
        return self.play.variant if self.play is not None else ""

    @property
    def player(self) -> Any:
        """Return who's playing, as the app gave it."""
        return self.play.player if self.play is not None else None

    def load(
        self, spec: GameSpec[Any], seed: int | None = None, variant: str = "", player: Any = None
    ) -> None:
        """Start a game of ``spec`` at ``variant`` for ``player`` (from ``seed``, or random)."""
        self.play = Play(spec, seed, variant, player, margin=self.margin)
        self._sized()
        self._keys = qt_keys(spec.keys)
        self._mouse_held.clear()
        self.setMouseTracking(spec.follows_mouse)
        if spec.hides_cursor:
            self.setCursor(Qt.CursorShape.BlankCursor)
        else:
            self.unsetCursor()
        self._clock.restart()
        self._timer.start(FRAME_MS)
        self._show_offer()
        self.update()
        self.changed.emit()

    def again(self, player: Any = None) -> None:
        """Start a new game of the same spec and variant (for ``player``, if given)."""
        if self.play is not None:
            chosen = self.play.player if player is None else player
            self.load(self.play.spec, variant=self.play.variant, player=chosen)

    def _go_on(self) -> None:
        """Go on from a game that's over: to another, or back."""
        if self.play is not None and self.play.spec.goes_back:
            self.left.emit()
        else:
            self.again()

    def stop(self) -> None:
        """Stop the clock (the page is leaving)."""
        self._timer.stop()
        if self.play is not None:
            self.play.let_go()

    @property
    def paused(self) -> bool:
        """Return whether play is paused."""
        return self.play is not None and self.play.paused

    def set_paused(self, on: bool) -> None:
        """Pause play (letting every key go), or carry on."""
        if self.play is None or on == self.play.paused:
            return
        self.play.set_paused(on)
        self._show_offer()
        self._clock.restart()
        self.update()
        self.changed.emit()

    def tick(self, seconds: float | None = None) -> None:
        """Move the game on by the time since the last frame (or ``seconds``, in tests)."""
        elapsed = self._clock.restart() / 1000 if seconds is None else seconds
        if self.play is None or self.play.paused:
            return
        if self.play.tick(elapsed):
            look = self.play.look()
            if look is None or look != self._painted:
                self.update()
            self.changed.emit()
        self._show_offer()
        if self.play.just_over:
            self.update()
            self.finished.emit()

    def choose(self, key: str) -> None:
        """Pick ``key`` from what the game offers (its button, or its number)."""
        if self.play is not None and self.play.choose(key):
            self._show_offer()
            self.update()
            self.changed.emit()

    def _show_offer(self) -> None:
        """Show what the game offers over the play, or nothing."""
        if self.play is not None and self.play.spec.offer is not None:
            offer, ready = self.play.offer(), self.play.choosable
            self.offer.show_offer(offer, self.host.colours, ready=ready)
        else:
            self.offer.show_offer(None, self.host.colours, ready=False)

    def note(self) -> str:
        """Return what's written over the game: how to start, paused, or over."""
        return self.play.note() if self.play is not None else ""

    def show_map(self, on: bool) -> None:
        """Show the map in place of the game (if it has one), or the game again."""
        if self.play is not None:
            self.play.show_map(on)
            self.update()
            self.changed.emit()

    # ----- input -----

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Pass a mapped key to the game; the pause key pauses; Enter plays again once over.

        Esc closes the map first, whatever pauses. The pause key does nothing to a game
        not under way (waiting, or over): it's passed on, so an Esc that pauses still goes
        back from there.
        """
        play = self.play
        if play is None or event.isAutoRepeat():
            super().keyPressEvent(event)
            return
        key = Qt.Key(event.key())
        self._keys = self._current_keys()
        if key == Qt.Key.Key_Escape and play.mapping:
            self.show_map(False)
        elif key == Qt.Key.Key_Escape and self._pause_menu is not None:
            self.open_menu()
        elif key == qt_key(play.spec.pause_key) and self._can_pause(play):
            self.set_paused(not play.paused)
        elif key == qt_key(MAP_KEY) and play.has_map:
            self.show_map(not play.mapping)
        elif key in qt_key_set(AGAIN_KEYS) and play.game.over:
            self._go_on()
        elif key in self._keys:
            self.set_paused(False)
            play.press(self._keys[key])
            self.update()
        elif key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            pass  # (the game's even unused: passed on, the page would move focus with it)
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def focusNextPrevChild(self, next_: bool) -> bool:  # noqa: N802 - Qt's names
        """Keep Tab (and Shift+Tab) for the game while one's loaded: it never moves focus on."""
        if self.play is not None:
            return False
        return super().focusNextPrevChild(next_)

    def set_pause_menu(self, make: Callable[[], Flow] | None, done: Callable[[int], None]) -> None:
        """Have Esc open the menu ``make`` makes over the paused game; ``done`` hears it quit.

        Going back from it (its status 0, :data:`~arcadeshell.app.RESUME`) carries on
        without ``done``.
        """
        self._pause_menu, self._menu_done = make, done

    @property
    def menu_on_esc(self) -> bool:
        """Return whether Esc opens a pause menu."""
        return self._pause_menu is not None

    def open_menu(self) -> None:
        """Pause, and open the pause menu over the game (if there is one, and it isn't open)."""
        if self._pause_menu is None or self.play is None or self.menu is not None:
            return
        from menukit.qt.view import FlowView  # noqa: PLC0415 - only a game with one needs it

        self.set_paused(True)
        self.menu = FlowView(self._pause_menu(), self.host.colours, self._menu_closed, self)
        self.menu.setGeometry(self.rect())
        self.menu.show()
        self.menu.start()
        self.update()

    def _menu_closed(self, status: int) -> None:
        """Close the pause menu: carry on (its status 0), or tell the page what it chose."""
        menu, self.menu = self.menu, None
        if menu is not None:
            menu.stop()
            menu.hide()
            menu.deleteLater()
        self.setFocus()
        if status == 0:
            self.set_paused(False)
        else:
            self._menu_done(status)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Keep the pause menu, and what's on offer, over the whole view."""
        super().resizeEvent(event)
        self.offer.setGeometry(self.rect())
        if self.menu is not None:
            self.menu.setGeometry(self.rect())

    @staticmethod
    def _can_pause(play: Play) -> bool:
        """Return whether the pause key pauses (or carries on) now: a game under way."""
        return play.paused or play.game.phase is Phase.PLAYING

    def _current_keys(self) -> dict[Qt.Key, Any]:
        """Return the keys as the spec has them now: its live ones (names Qt lacks left out)."""
        assert self.play is not None
        live = self.play.spec.live_keys
        if live is None:
            return self._keys
        keys: dict[Qt.Key, Any] = {}
        for name, control in live().items():
            try:
                keys[qt_key(name)] = control
            except KeyError:
                continue
        return keys

    def _mouse_control(self, button: Qt.MouseButton) -> Control | None:
        """Return what the spec's keys have ``button`` hold, if it's one they name."""
        assert self.play is not None
        spec = self.play.spec
        keys = spec.keys if spec.live_keys is None else spec.live_keys()
        return keys.get(MOUSE_NAMES.get(button, ""))

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Let a mapped key go."""
        if self.play is None or event.isAutoRepeat():
            return
        key = Qt.Key(event.key())
        if key in self._keys:  # (as they were when it was pressed)
            self.play.release(self._keys[key])

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Carry on if paused; otherwise pass the click to the game, in its units."""
        self.setFocus()
        if self.play is None:
            return
        if self.play.paused:
            self.set_paused(False)
            return
        if self.play.game.over and self.play.spec.goes_back:
            self._go_on()
            return
        x, y = event.position().x(), event.position().y()
        if self.play.camera is not None and event.button() == Qt.MouseButton.LeftButton:
            self._drag_from, self._dragging = (x, y), False
        held = self.play.spec.mouse_button
        if held is not None and event.button() == Qt.MouseButton.LeftButton:
            self.play.aim(x, y)  # (aimed where it's pressed, then held)
            self.play.press(held)
            self.update()
            return
        control = self._mouse_control(event.button())
        if control is not None:
            self.play.aim(x, y)
            self._mouse_held[event.button()] = control
            self.play.press(control)
            self.update()
            return
        if self.play.spec.tap_flags:
            self._flagging_press(event, x, y)
            return
        if self._drag_from is not None and event.button() == Qt.MouseButton.LeftButton:
            self._pressed_at = (x, y)  # (it may be a drag: a click once it's let go)
            return
        if self.play.spec.drags and event.button() == Qt.MouseButton.LeftButton:
            self._carry_from = (x, y)
            return
        alt = event.button() == Qt.MouseButton.RightButton
        if self.play.click(x, y, alt=alt):
            self.update()

    def _flagging_press(self, event: QMouseEvent, x: float, y: float) -> None:
        """Where taps flag: the second button flags now; the first waits to see if it's held."""
        assert self.play is not None
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed_at = (x, y)
            self._hold.start()
        elif event.button() == Qt.MouseButton.RightButton and self.play.click(x, y, alt=True):
            self.update()

    def _held(self) -> None:
        """The first button stayed down: a press and hold, the first button's work."""
        at, self._pressed_at = self._pressed_at, None
        if at is not None and self.play is not None and self.play.click(*at, alt=False):
            self.update()

    def _drop_press(self) -> None:
        self._hold.stop()
        self._pressed_at = None
        self._carry_from = None

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Let go: of the control the button holds, or of a click that waited for it."""
        if self.play is None:
            return
        bound = self._mouse_held.pop(event.button(), None)
        if bound is not None:  # (as it was when it was pressed)
            self.play.release(bound)
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.play.spec.drags:
            self._put_down(event)
            return
        dragged, self._dragging, self._drag_from = self._dragging, False, None
        if dragged:
            return
        held = self.play.spec.mouse_button
        if held is not None:
            self.play.release(held)
            return
        if self._pressed_at is None:
            return
        at = self._pressed_at
        self._drop_press()
        if self.play.click(*at, alt=self.play.spec.tap_flags):
            self.update()

    def _put_down(self, event: QMouseEvent) -> None:
        """Drop what's carried where the mouse is, or, with nothing picked up, click there."""
        assert self.play is not None
        start, self._carry_from = self._carry_from, None
        if self.play.game.dragging:
            self.play.drop(event.position().x(), event.position().y())
        elif start is not None:
            self.play.click(*start)
        self.update()

    def _carry(self, x: float, y: float) -> None:
        """Pick up what was under the press, once the mouse has moved enough; then carry it."""
        assert self.play is not None
        if self._carry_from is not None:
            dx, dy = x - self._carry_from[0], y - self._carry_from[1]
            if dx * dx + dy * dy < GRAB * GRAB:
                return
            self.play.grab(*self._carry_from)
            self._carry_from = None
        self.play.drag(x, y)
        self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Start a new game once one is over; while playing, it's another click."""
        if self.play is not None and self.play.game.over:
            self._drop_press()
            self._go_on()
            event.accept()
            return
        self.mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Drag a game that zooms; pass the mouse's moves to a game steered by it."""
        if self.play is None:
            return
        x, y = event.position().x(), event.position().y()
        if self._drag_from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._drag(x, y)
            return
        if self.play.spec.drags and event.buttons() & Qt.MouseButton.LeftButton:
            self._carry(x, y)
            return
        if self.play.spec.follows_mouse:
            self.play.aim(x, y)

    def _drag(self, x: float, y: float) -> None:
        """Move the game with the mouse, once it has moved far enough to be a drag."""
        assert self.play is not None and self._drag_from is not None
        dx, dy = x - self._drag_from[0], y - self._drag_from[1]
        if not self._dragging:
            if dx * dx + dy * dy < DRAG * DRAG:
                return
            self._dragging = True
            self._drop_press()  # (a drag, not a click or a hold)
        self.play.pan(dx, dy)
        self._drag_from = (x, y)
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt's name
        """Zoom a game that zooms round the mouse."""
        if self.play is None or self.play.camera is None:
            super().wheelEvent(event)
            return
        self.fit()  # (so the play knows its size)
        at = event.position()
        self.play.zoom(WHEEL_ZOOM ** event.angleDelta().y(), at.x(), at.y())
        self.update()
        event.accept()

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802 - Qt's name
        """Pause when the player looks away (a click being held is dropped)."""
        self._drop_press()
        self.set_paused(True)
        super().focusOutEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt's name
        """Pause when the view is hidden."""
        self.set_paused(True)
        super().hideEvent(event)

    # ----- drawing -----

    def _sized(self) -> None:
        if self.play is not None:
            self.play.width, self.play.height = float(self.width()), float(self.height())

    def fit(self) -> Fit:
        """Return how the game's units sit on the view."""
        self._sized()
        if self.play is None:
            return Fit.of(1.0, 1.0, self.width(), self.height(), self.margin)
        return self.play.fit()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the game, and a note over it when it's waiting, paused or over."""
        del event
        play = self.play
        if play is None:
            return
        painter = QPainter(self)
        try:
            fit = self.fit()
            self._painted = play.look()
            overview = play.spec.overview
            if play.mapping and overview is not None and not play.hidden:
                sketch = QtSketch(painter, play.map_fit(), self.host.colours)
                overview(sketch, play.game, play.seen())
            elif play.hidden:  # against the clock, a pause hides the play: no free thinking
                QtSketch(painter, fit, self.host.colours).frame(
                    0, 0, play.game.width, play.game.height
                )
            else:
                draw = play.spec.drawing(too_far=play.too_far)
                draw(QtSketch(painter, fit, self.host.colours), play.game)
            note = play.note() if self.menu is None else ""  # (the menu says it's paused)
            if note:
                self._banner(painter, note)
        finally:
            painter.end()

    def banner_top(self, height: float) -> float:
        """Return where a note's band ``height`` pixels tall starts, from the view's top."""
        spec = self.spec
        if spec is not None and spec.centred_notes:
            return (self.height() - height) / 2  # (the view's middle, wherever the game is)
        fit = self.fit()
        if spec is not None and spec.banner_at is not None:
            return fit.to_screen(0, spec.banner_at)[1] - height / 2
        return fit.top + BANNER_DROP  # near the top, leaving the play in sight

    def _banner(self, painter: QPainter, words: str) -> None:
        colours = self.host.colours
        font = QFont(painter.font())
        font.setPointSizeF(12)
        font.setBold(True)
        painter.setFont(font)
        width = painter.fontMetrics().horizontalAdvance(words) + 48
        height = painter.fontMetrics().height() + 28
        area = QRectF((self.width() - width) / 2, self.banner_top(height), width, height)
        backing = QColor(colours.raised)
        backing.setAlphaF(BANNER_ALPHA)
        painter.setBrush(backing)
        painter.setPen(QColor(colours.border))
        painter.drawRoundedRect(area, 12, 12)
        painter.setPen(QColor(colours.text))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, words)
