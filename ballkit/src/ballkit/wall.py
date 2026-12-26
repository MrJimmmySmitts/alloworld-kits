"""A wall of blocks for the ball to break (no toolkit).

A :class:`Wall` is the blocks standing on a :class:`~ballkit.grid.WallGrid`: what the ball could
hit (:meth:`Wall.solids`), which block it did (:meth:`Wall.hit`), what a strike does to one
(:meth:`Wall.strike`), and whether it's all cleared. In a :class:`~ballkit.playing.BallGame`::

    def solids(self):
        return SIDES + self.wall.solids(self.ball)

    def struck(self, hit):
        cell = self.wall.hit(hit)
        done = self.wall.strike(cell) if cell else None
        if done and done.broke:
            self.score += done.kind.points

Some kinds change the wall round them (:mod:`ballkit.changing`) or spread through it
(:mod:`ballkit.spreading`), each by its own rule; the game tells the wall of each step with the
ball in play (:meth:`Wall.passed`).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from random import Random
from typing import Generic

from arcadekit.collide import Ball, Box, Hit
from arcadekit.paths import Cell
from arcadekit.rules import Rules
from ballkit.blocks import Block, K
from ballkit.changing import WallRule
from ballkit.grid import BLOCK, WallGrid
from ballkit.spreading import Spreader, planned


@dataclass(frozen=True)
class Struck(Generic[K]):
    """What a strike did: the kind of block harmed, and whether that broke it."""

    kind: K
    broke: bool


class Wall(Generic[K]):
    """The blocks standing, by their places."""

    def __init__(
        self,
        grid: WallGrid,
        blocks: dict[Cell, Block[K]],
        random: Random,
        rules: Iterable[WallRule[K]] = (),
    ) -> None:
        """Stand ``blocks`` on ``grid``; its own ``rules`` spread by ``random``."""
        self.grid = grid
        self.blocks = blocks
        self.random = random
        self.rules = Rules(rules)
        self.going: dict[Cell, Cell] = {}  # where each that spreads goes next
        self._plan()

    # ----- the ball -----

    def solids(self, ball: Ball) -> tuple[Box, ...]:
        """Return the boxes of the blocks the ball could be touching."""
        near = self.grid.near(ball.position, 2 * ball.radius)
        return tuple(self.grid.box(cell) for cell in near if cell in self.blocks)

    def hit(self, hit: Hit) -> Cell | None:
        """Return the place of the block hit (``None``: it wasn't one, or it's gone)."""
        solid = hit.solid
        if not isinstance(solid, Box) or solid.tag != BLOCK:
            return None
        cell = self.grid.at(solid.centre)
        return cell if cell in self.blocks else None

    def strike(self, cell: Cell, damage: int = 1) -> Struck[K] | None:
        """Do ``damage`` to the block at ``cell`` (``None``: there's none there that can break)."""
        block = self.blocks.get(cell)
        if block is None or not block.kind.breakable:
            return None
        broke = block.harm(damage)
        if broke:
            del self.blocks[cell]
            target = self.going.pop(cell, None)
            self.rules.tell(WallRule.broken, self, block.kind, cell, target)
            self._plan()
        return Struck(block.kind, broke)

    @property
    def cleared(self) -> bool:
        """Return whether every block that must be broken is gone."""
        return not any(block.kind.needed for block in self.blocks.values())

    # ----- what changes it -----

    def put(self, cell: Cell, kind: K) -> None:
        """Stand a whole ``kind`` at ``cell``, in place of whatever's there."""
        self.blocks[cell] = Block(kind)

    def passed(self) -> None:
        """Note a step gone by with the ball in play."""
        self.rules.tell(WallRule.passed, self)

    def next_for(self, kinds: Collection[K]) -> list[Cell]:
        """Return the places those of ``kinds`` will spread into next, for showing."""
        return sorted(
            target for source, target in self.going.items() if self.blocks[source].kind in kinds
        )

    def spread(self, kind: K) -> None:
        """Spread every ``kind`` block into where it was going."""
        for source in tuple(self.blocks):
            if self.blocks[source].kind == kind:
                self.turn(self.going.get(source), kind)
        self._plan()

    def turn(self, cell: Cell | None, kind: K) -> None:
        """Turn the block at ``cell`` into a whole ``kind``, if one that must be broken's there."""
        if cell is not None and self._good(cell):
            self.put(cell, kind)

    def _plan(self) -> None:
        kinds = {rule.kind for rule in self.rules if isinstance(rule, Spreader)}
        sources = [cell for cell, block in self.blocks.items() if block.kind in kinds]
        self.going = planned(sources, self.going, self._good, self.random)

    def _good(self, cell: Cell) -> bool:
        return cell in self.blocks and self.blocks[cell].kind.needed
