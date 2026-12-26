"""Towers that strengthen their neighbours: what :class:`~defensekit.stats.AidStats` do.

A tower with those numbers helps every other in its reach that fights: it acts more often,
reaches farther, hurts more, or sees the hidden, for as long as both stand there. Help doesn't
add up: with two helpers near, a tower has the best of each kind of it. One that helps isn't
helped itself, nor is one that does nothing in a fight.

:class:`~defensekit.battle.Battle` works it out whenever a tower comes, goes or is upgraded, so
a tower's :attr:`~defensekit.towers.Tower.stats` are always what it fights with. No toolkit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from arcadekit.vector import Vec
from defensekit.stats import AidStats, Stats
from defensekit.towers import Tower


def helped(stats: Stats, spot: Vec, towers: Sequence[Tower[Any]]) -> list[Tower[Any]]:
    """Return which of ``towers`` one with ``stats`` helps from ``spot`` (it needn't stand yet)."""
    if not isinstance(stats, AidStats):
        return []
    return [
        tower for tower in towers
        if tower.kind.does is not None and not isinstance(tower.stats, AidStats)
        and (tower.position - spot).length <= stats.reach
    ]  # fmt: skip


def aid(towers: Sequence[Tower[Any]]) -> None:
    """Give each of ``towers`` its own numbers, and the help of the others."""
    for tower in towers:
        tower.stats, tower.aided = tower.kind.stats(tower.levels), False
    for tower in towers:
        help_near = [
            other.stats for other in towers
            if isinstance(other.stats, AidStats) and helped(other.stats, other.position, [tower])
        ]  # fmt: skip
        if help_near:
            tower.stats, tower.aided = _with(tower.stats, help_near), True


def _with(own: Stats, help_near: Sequence[AidStats]) -> Stats:
    """Return ``own`` numbers with the best of each kind of help."""
    sharper = max(each.sharpens for each in help_near) if own.damage else 0  # (if it hurts at all)
    return replace(
        own,
        wait=own.wait * min(each.quickens for each in help_near),
        reach=own.reach + max(each.lengthens for each in help_near),
        damage=own.damage + sharper,
        keen=own.keen or any(each.reveals for each in help_near),
    )
