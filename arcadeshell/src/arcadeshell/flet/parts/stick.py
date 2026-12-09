"""A thumb stick on the phone: :class:`ThumbStick`.

A round base with a knob in it. A thumb anywhere on the base takes hold of the
knob, which follows it (no further than the base's edge) and springs back to the
middle when the thumb lifts. Each move tells the play how far the thumb is from
the middle; :func:`~arcadeshell.play.lean` turns that into a lean, past a small
dead zone. Each stick is its own gesture detector, so two thumbs work both at once.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any

import flet as ft

from arcadekit.core import Stick

if TYPE_CHECKING:
    from arcadeshell.play import Play
    from sketchkit.palette import Palette

BASE = 128  # the base's width, in pixels
KNOB = 52  # the knob's
REACH = (BASE - KNOB) / 2  # how far the knob goes from the middle: a full lean
LABELS = {Stick.MOVE: "Move", Stick.AIM: "Aim"}


class ThumbStick:
    """A thumb stick for ``stick``, telling the play of ``play_of()`` how it leans."""

    def __init__(self, stick: Stick, play_of: Any, colours: Palette) -> None:
        """Make the base and knob; ``play_of`` returns the play now (it changes each game)."""
        self.stick = stick
        self.play_of = play_of
        self.knob = ft.Container(
            width=KNOB,
            height=KNOB,
            border_radius=KNOB / 2,
            bgcolor=colours.primary,
            left=REACH,
            top=REACH,
        )
        words = ft.Container(
            ft.Text(LABELS[stick], size=11, color=colours.muted),
            alignment=ft.Alignment.BOTTOM_CENTER,
            left=0,
            top=0,
            right=0,
            bottom=6,
        )
        base = ft.Container(
            ft.Stack([words, self.knob]),
            width=BASE,
            height=BASE,
            border_radius=BASE / 2,
            bgcolor=colours.raised,
            border=ft.Border.all(1, colours.border),
        )
        self.control = ft.GestureDetector(
            content=base,
            on_pan_down=lambda event: self.moved(event.local_position),
            on_pan_update=lambda event: self.moved(event.local_position),
            on_pan_end=lambda _e: self.lifted(),
            on_pan_cancel=lambda _e: self.lifted(),
        )

    def moved(self, position: Any) -> None:
        """Follow a thumb at ``position`` on the base (in its own pixels)."""
        if position is None:
            return
        dx, dy = float(position.x) - BASE / 2, float(position.y) - BASE / 2
        self.play_of().tilt(self.stick, dx, dy, REACH)
        distance = (dx * dx + dy * dy) ** 0.5
        if distance > REACH:  # (the knob stops at the edge)
            dx, dy = dx * REACH / distance, dy * REACH / distance
        self._place(REACH + dx, REACH + dy)

    def lifted(self) -> None:
        """Let go: the stick springs back to the middle."""
        play: Play = self.play_of()
        play.let_go_of(self.stick)
        self._place(REACH, REACH)

    def _place(self, left: float, top: float) -> None:
        self.knob.left, self.knob.top = round(left, 1), round(top, 1)
        with contextlib.suppress(RuntimeError):  # not on the page yet
            self.knob.update()
