"""A power that takes time to come back: a :class:`Power` (no toolkit).

It's an :class:`~arcadekit.actions.Action` and how far it has recharged. A game calls
:meth:`Power.step` for each step it recharges in (only while there's a fight on, say), shows its
:attr:`~Power.share`, and does it with :meth:`Power.use`, which says whether it could::

    roar = Power(ROAR, seconds=45)
    roar.use(battle)
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from arcadekit.actions import Action
from arcadekit.core import steps

By = TypeVar("By")


class Power(Generic[By]):
    """An action that can be done again only once it's recharged."""

    def __init__(self, action: Action[By, Any], seconds: float, *, charged: bool = False) -> None:
        """Take ``seconds`` to recharge: from nothing, unless it starts ``charged``."""
        self.action = action
        self.full = steps(seconds)
        self.held = self.full if charged else 0

    @property
    def ready(self) -> bool:
        """Return whether it's recharged."""
        return self.held >= self.full

    @property
    def share(self) -> float:
        """Return how far it has recharged, 0 to 1."""
        return min(self.held / self.full, 1.0) if self.full else 1.0

    def step(self) -> None:
        """Recharge for a step."""
        self.held = min(self.held + 1, self.full)

    def use(self, by: By) -> bool:
        """Do it, if it's recharged and there's any point; return whether it was done."""
        if not self.ready or not self.action.ready(by):
            return False
        self.action.land(by)
        self.held = 0
        return True
