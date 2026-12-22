"""A phone game's variants and modes, to pick from: buttons side by side, or lists.

:class:`GamePickers` is the part of the game screen that shows them. Variants (such as
difficulties) get a button each, or a list if there are more than fit; modes, a button
each, or a list where the spec names one (``mode_label``). Variants in groups
(:mod:`arcadeshell.groups`) get a list of the groups, then one of the variants in the
group picked, all in one row.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

from arcadeshell.flet.parts.state import GameState
from arcadeshell.flet.picklist import PickList
from arcadeshell.groups import GroupPicks
from arcadeshell.spec import shut_variants, split_variant

SEGMENTS = 4  # the most variants shown as buttons side by side (more: a list)


class GamePickers(GameState):
    """A game screen's variants and modes (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def pick_variant(self, variant: str) -> None:
            """Start a new game at ``variant`` (``records``)."""

        def pick_mode(self, mode: str) -> None:
            """Start a new game in ``mode`` (``records``)."""

    def make_pickers(self) -> ft.Row | None:
        """Make the pickers the game needs; return their row (``None``: nothing to pick).

        (Flet refuses an empty segmented button, even hidden.)
        """
        spec = self.spec
        self.group_picks = GroupPicks(spec.groups)
        self.groups = self.variants = self.modes = None
        variant, mode = self._picked(self.play.variant)
        if spec.groups:
            if spec.lists_groups:
                self.groups = PickList("What to play", self.host.colours, self.pick_group)
            self.variants = PickList("Size", self.host.colours, self.pick_variant)
        elif len(spec.variants) > SEGMENTS:
            self.variants = ft.Dropdown(
                options=[ft.DropdownOption(key=key, text=name) for key, name in spec.variants],
                value=variant,
                dense=True,
                on_select=lambda event: self.pick_variant(str(event.control.value)),
            )
        elif spec.variants:
            self.variants = _segments(spec.variants, variant, self.pick_variant)
        if spec.modes and spec.mode_label:
            self.modes = PickList(spec.mode_label, self.host.colours, self.pick_mode)
        elif spec.modes:
            self.modes = _segments(spec.modes, mode, self.pick_mode)
        self.show_picked(self.play.variant)
        self.show_shut()
        made = [each for each in (self.groups, self.variants, self.modes) if each is not None]
        if not made:
            return None
        controls = [each.control if isinstance(each, PickList) else each for each in made]
        return ft.Row(
            list[ft.Control](controls),
            wrap=not spec.groups,  # (the lists share one row's width)
            alignment=ft.MainAxisAlignment.CENTER,
        )

    def pick_group(self, key: str) -> None:
        """Start a new game in the group ``key``, at the variant last played in it."""
        self.pick_variant(self.group_picks.variant_in(key))

    def show_picked(self, variant: str) -> None:
        """Show ``variant`` (joined with its mode, if any) picked."""
        plain, mode = self._picked(variant)
        self.group_picks.note(plain)
        group = self.group_picks.of(plain)
        if self.groups is not None and group is not None:
            names = tuple((each.key, each.name) for each in self.spec.groups)
            if self.groups.show(names, group.key):
                self.groups.update()
        if isinstance(self.variants, PickList):
            shown = self.group_picks.shown(self.spec.variants, plain)
            if self.variants.show(shown, plain, self.variants.shut):
                self.variants.update()
        elif isinstance(self.variants, ft.Dropdown):
            self.variants.value = plain
        elif self.variants is not None:
            self.variants.selected = [plain]
        if isinstance(self.modes, PickList):
            modes = self.spec.modes if self.group_picks.has_modes(plain) else ()
            if self.modes.show(modes, mode):
                self.modes.update()
        elif self.modes is not None:
            self.modes.selected = [mode]

    def show_shut(self) -> None:
        """Put a lock by each size in the list whose game won't open for the player now."""
        if self.variants is None or isinstance(self.variants, ft.SegmentedButton):
            return
        player = self.host.player(self.spec)  # (as they are now: a win may open one)
        shut = shut_variants(self.spec, player, self.play.variant)
        if isinstance(self.variants, PickList):
            if self.variants.show(self.variants.choices, self.variants.value, shut):
                self.variants.update()
        elif _show_shut(self.variants, shut):
            with contextlib.suppress(RuntimeError):  # (not on the page yet)
                self.variants.update()

    def _picked(self, variant: str) -> tuple[str, str]:
        return split_variant(variant) if self.spec.modes else (variant, "")


def _show_shut(listed: ft.Dropdown, shut: frozenset[str]) -> bool:
    """Put a lock by each option of ``listed`` in ``shut``, none by the rest; say if any moved."""
    moved = False
    for option in listed.options or []:
        icon = ft.Icons.LOCK_OUTLINE if option.key in shut else None
        if option.leading_icon != icon:
            option.leading_icon = icon
            moved = True
    return moved


def _segments(
    choices: tuple[tuple[str, str], ...], chosen: str, pick: Callable[[str], None]
) -> ft.SegmentedButton:
    """Return a button for each of ``choices``, ``chosen`` pressed; a press calls ``pick``."""
    return ft.SegmentedButton(
        segments=[ft.Segment(value=key, label=ft.Text(name)) for key, name in choices],
        selected=[chosen],
        show_selected_icon=False,
        on_change=lambda event: pick(str(event.control.selected[0])),
    )
