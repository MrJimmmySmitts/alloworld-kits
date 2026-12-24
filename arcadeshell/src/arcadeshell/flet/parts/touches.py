"""A phone game's play area under a finger: taps, holds, drags and pinches.

:class:`PlayAreaTouches` is the part of the game screen that passes the play
area's gestures to the game as its spec says. Where the spec says, a tap once
the game is over starts again (and plays on). A game whose things are dragged (the
spec's ``drags``) has a finger that moves pick up what it first touched. A game bigger
than the screen is dragged around and pinched to zoom; the next frame draws it, as touches can
come faster than frames.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from arcadeshell.flet.parts.state import GameState

if TYPE_CHECKING:
    import flet as ft
    import flet.canvas as cv


class PlayAreaTouches(GameState):
    """A game screen's play area gestures (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def redraw(self) -> None:
            """Draw the game as it is now (``clock``)."""

        def new_game(self, variant: str | None = None) -> None:
            """Start again (the screen itself)."""

    def _resized(self, event: cv.CanvasResizeEvent) -> None:
        self.play.width, self.play.height = float(event.width), float(event.height)
        self.redraw()

    def _pinched(self, _event: ft.ScaleStartEvent[Any]) -> None:
        self._pinch = 1.0

    def _pinching(self, event: ft.ScaleUpdateEvent[Any]) -> None:
        moved, focus = event.focal_point_delta, event.local_focal_point
        if moved is not None:
            self.play.pan(moved.x, moved.y)
        if event.pointer_count >= 2 and focus is not None and event.scale > 0:
            self.play.zoom(event.scale / self._pinch, focus.x, focus.y)
            self._pinch = event.scale
        # (The next frame draws it: touches can come faster than frames.)

    def _tapped(self, event: ft.TapEvent[Any]) -> None:
        if self._resumed():
            return
        if self.play.restarting:  # (and the tap plays on, setting the new game off)
            self.new_game()
        position = event.local_position
        if position is not None:
            self.play.tap(position.x, position.y)

    def _touched(self, event: ft.DragDownEvent[Any]) -> None:
        """Note where a finger came down: a drag picks up what's there, not where it began."""
        self._touched_at = event.local_position

    def _grabbed(self, event: ft.DragStartEvent[Any]) -> None:
        if self._resumed():
            return
        start = self._touched_at or event.local_position
        if start is not None:
            self.play.grab(start.x, start.y)
            self.play.drag(event.local_position.x, event.local_position.y)

    def _carried(self, event: ft.DragUpdateEvent[Any]) -> None:
        self.play.drag(event.local_position.x, event.local_position.y)
        # (The next frame draws it, as with a pinch.)

    def _dropped(self, event: ft.DragEndEvent[Any]) -> None:
        self.play.drop(event.local_position.x, event.local_position.y)

    def _let_fall(self, _event: ft.Event[Any]) -> None:
        self.play.game.lose()

    def _held(self, event: ft.LongPressStartEvent[Any]) -> None:
        if self._resumed():
            return
        position = event.local_position
        if position is not None:
            self.play.hold(position.x, position.y)

    def _resumed(self) -> bool:
        """Carry on if the game's paused (the touch does only that); return whether it was."""
        if not self.play.resume():
            return False
        self.redraw()
        return True
