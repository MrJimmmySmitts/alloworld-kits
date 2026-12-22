"""A game's variants in groups, each with a name of its own, such as its modes (no toolkit).

A game whose variants are of different kinds (a puzzle's sizes, a long game, a run
against the clock) puts each kind in a :class:`VariantGroup` (the spec's ``groups``).
The screens then show a list of the groups, and beside it only the variants of the
group picked (none, if it has only one). :class:`GroupPicks` remembers the variant
last played in each, so going to another group and back finds it again.

An app that picks the group elsewhere, such as on its title menu, leaves their list out
(the spec's ``lists_groups``).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VariantGroup:
    """A group of variants: its key, its name, and its variants' keys.

    ``first`` is the variant it opens at before one of its own has been played
    (``""``: the first of them). ``modes``: whether the game's modes mean anything
    in it (``False``: their list or buttons aren't shown while it's picked).
    """

    key: str
    name: str
    variants: tuple[str, ...]
    first: str = ""
    modes: bool = True


class GroupPicks:
    """The variant last picked in each of ``groups``."""

    def __init__(self, groups: tuple[VariantGroup, ...]) -> None:
        """Start with none picked."""
        self.groups = groups
        self._last: dict[str, str] = {}

    def of(self, variant: str) -> VariantGroup | None:
        """Return the group ``variant`` (without its mode) is in, if any."""
        return next((group for group in self.groups if variant in group.variants), None)

    def has_modes(self, variant: str) -> bool:
        """Return whether to show the modes with ``variant`` picked (its group may have none)."""
        group = self.of(variant)
        return group is None or group.modes

    def note(self, variant: str) -> None:
        """Remember ``variant`` as its group's last picked."""
        group = self.of(variant)
        if group is not None:
            self._last[group.key] = variant

    def variant_in(self, key: str) -> str:
        """Return the variant to open the group ``key`` at: its last picked, or its first."""
        group = next(group for group in self.groups if group.key == key)
        return self._last.get(key) or group.first or group.variants[0]

    def shown(
        self, variants: tuple[tuple[str, str], ...], variant: str
    ) -> tuple[tuple[str, str], ...]:
        """Return which of ``variants`` to show with ``variant`` picked: its group's."""
        group = self.of(variant)
        if group is None:
            return variants
        return tuple(choice for choice in variants if choice[0] in group.variants)
