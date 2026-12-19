"""A boss's routine: moves telegraphed, made, recovered from, harder as it weakens (no toolkit).

* A :class:`Move` is one thing a boss does: its ``name`` (the game's to act on), a
  ``windup`` (seconds it shows what's coming, so the player can read and dodge it), a
  ``recover`` (seconds after, open to hits) and a ``weight`` (how likely it's picked).
* A :class:`Phase` is the moves a boss uses from when its health falls to ``below``
  (a share of its most: 1.0 from the start) and the ``rest`` between them.
* A :class:`Routine` steps through them: resting, then picking a move from the phase
  its health is in (by weight, and not the same move twice running while there are
  others), winding it up, making it, recovering. :meth:`Routine.tick` returns the move
  on the step its wind-up ends, for the game to make it; :attr:`Routine.winding` and
  :attr:`Routine.progress` are for drawing the telegraph.

All of it is counted in the game's fixed steps and picked from its seeded random, so a
replay is the same.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum

from arcadekit.core import steps


@dataclass(frozen=True)
class Move:
    """One move: its name, the seconds it's telegraphed and recovered from, its weight."""

    name: str
    windup: float
    recover: float = 0.5
    weight: int = 1


@dataclass(frozen=True)
class Phase:
    """The moves used once health is at or below ``below`` of the most, and the rest between."""

    below: float
    moves: tuple[Move, ...]
    rest: float = 1.0

    def __post_init__(self) -> None:
        """Refuse a phase with no move that can be picked."""
        if not any(move.weight > 0 for move in self.moves):
            raise ValueError("a phase needs a move with weight")


class Stage(Enum):
    """Where a routine is in its round: resting, winding a move up, or recovering."""

    RESTING = "resting"
    WINDING = "winding"
    RECOVERING = "recovering"


def ring(count: int) -> float:
    """Return the spread (in degrees) that sends ``count`` shots evenly all round.

    (For a :class:`~arcadekit.projectiles.Launcher`: its shots go across the spread
    end to end, so a full circle would put the first and last together.)
    """
    return 360.0 * (count - 1) / count if count > 1 else 0.0


@dataclass
class Routine:
    """A boss's way through its phases' moves (the first phase's ``below`` should be 1.0)."""

    phases: Sequence[Phase]
    stage: Stage = Stage.RESTING
    move: Move | None = None  # the move being wound up or recovered from
    left: int = 0  # steps left of the stage
    length: int = 0  # steps the stage began with
    last: str = ""  # the last move made
    made: list[str] = field(default_factory=list)  # every move made, in order

    def __post_init__(self) -> None:
        """Start resting the first phase's rest; refuse a routine with no phases."""
        if not self.phases:
            raise ValueError("a routine needs a phase")
        self._begin(Stage.RESTING, None, steps(self.phases[0].rest))

    def phase(self, share: float) -> Phase:
        """Return the phase for health at ``share`` of the most: the lowest it has reached."""
        reached = [phase for phase in self.phases if share <= phase.below]
        return min(reached, key=lambda phase: phase.below) if reached else self.phases[0]

    @property
    def winding(self) -> Move | None:
        """Return the move being telegraphed, if one is."""
        return self.move if self.stage is Stage.WINDING else None

    @property
    def progress(self) -> float:
        """Return how far through its stage it is, from 0 to 1."""
        return 1.0 - self.left / self.length if self.length else 1.0

    def tick(self, rng: random.Random, share: float) -> Move | None:
        """Step on, health at ``share`` of the most; return a move to make as its wind-up ends."""
        if self.left > 0:
            self.left -= 1
        if self.left > 0:
            return None
        phase = self.phase(share)
        if self.stage is Stage.RESTING:
            move = self._pick(rng, phase)
            self._begin(Stage.WINDING, move, steps(move.windup))
            return None
        if self.stage is Stage.WINDING and self.move is not None:
            move = self.move
            self.last = move.name
            self.made.append(move.name)
            self._begin(Stage.RECOVERING, move, steps(move.recover))
            return move
        self._begin(Stage.RESTING, None, steps(phase.rest))
        return None

    def _begin(self, stage: Stage, move: Move | None, length: int) -> None:
        self.stage, self.move = stage, move
        self.left = self.length = max(length, 1)

    def _pick(self, rng: random.Random, phase: Phase) -> Move:
        moves = [move for move in phase.moves if move.weight > 0]
        fresh = [move for move in moves if move.name != self.last] or moves
        return rng.choices(fresh, weights=[move.weight for move in fresh])[0]
