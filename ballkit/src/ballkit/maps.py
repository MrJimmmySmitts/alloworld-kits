"""Walls written out as maps (no toolkit).

A :class:`WallMap` is a name and a string for each row, from the top: each character a kind's
mark, a space for no block. A row that's short is empty to its end. :func:`read` turns one into
blocks, refusing one that's wrong, so a mistake in a map shows as soon as it's read.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.paths import Cell
from ballkit.blocks import EMPTY, Block, K, Kinds
from ballkit.grid import WallGrid


@dataclass(frozen=True)
class WallMap:
    """One wall: its name, and its rows."""

    name: str
    rows: tuple[str, ...]


def read(wall: WallMap, kinds: Kinds[K], grid: WallGrid) -> dict[Cell, Block[K]]:
    """Return ``wall``'s blocks, whole, by their places on ``grid``.

    Raises:
        ValueError: if it doesn't fit, has a mark that's none of ``kinds``, or has nothing that
            must be broken.
    """
    if len(wall.rows) > grid.rows:
        raise ValueError(f"{wall.name}: {len(wall.rows)} rows, not {grid.rows}")
    blocks: dict[Cell, Block[K]] = {}
    for row, line in enumerate(wall.rows):
        if len(line) > grid.columns:
            raise ValueError(f"{wall.name}: row {row} is longer than {grid.columns}")
        for column, mark in enumerate(line):
            if mark == EMPTY:
                continue
            kind = kinds.marked(mark)
            if kind is None:
                raise ValueError(f"{wall.name}: {mark!r} stands for nothing")
            blocks[column, row] = Block(kind)
    if not any(block.kind.needed for block in blocks.values()):
        raise ValueError(f"{wall.name}: nothing to break")
    return blocks
