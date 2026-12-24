"""What's in force in a game: told of each of its moments, and may act on it (no toolkit).

A :class:`Rule` is one thing in force whole: an upgrade taken, a part of a run, a curse on a room.
The game never asks which it is, only tells every one of them what's happening, so a new rule is a
class of its own and one more in the list, and nothing else changes.

What the moments are is each game's own: it makes an abstract class of its own from
:class:`Rule`, with a method for each that does nothing, and its rules inherit from that and say
only what they do. :class:`Rules` is those in force, in order::

    class Upgrade(Rule):
        def cleared(self, run): ...          # nothing, unless it says
        def more_sand(self): return 0

    rules.tell(Upgrade.cleared, run)         # each of them, in turn
    sum(rules.ask(Upgrade.more_sand))        # what each of them says
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from typing import Concatenate, Generic, ParamSpec, TypeVar

from arcadekit.element import Element


class Rule(Element):
    """Something in force, told of each of a game's moments."""

    __slots__ = ()


R = TypeVar("R", bound=Rule)
P = ParamSpec("P")
T = TypeVar("T")


class Rules(Generic[R]):
    """The rules in force, in the order they're told (one in force twice is told twice)."""

    def __init__(self, rules: Iterable[R] = ()) -> None:
        """Hold ``rules``, in this order."""
        self._rules = tuple(rules)

    def __iter__(self) -> Iterator[R]:
        """Yield each, in order."""
        return iter(self._rules)

    def __len__(self) -> int:
        """Return how many are in force."""
        return len(self._rules)

    def tell(
        self, moment: Callable[Concatenate[R, P], object], *args: P.args, **kwargs: P.kwargs
    ) -> None:
        """Tell each of them of ``moment``, a method of their class: each does its own."""
        for rule in self._rules:
            getattr(rule, moment.__name__)(*args, **kwargs)

    def ask(
        self, moment: Callable[Concatenate[R, P], T], *args: P.args, **kwargs: P.kwargs
    ) -> Iterator[T]:
        """Yield what each of them says of ``moment``, asked only as it's reached.

        So ``any(rules.ask(...))`` asks no more once one has said yes.
        """
        for rule in self._rules:
            yield getattr(rule, moment.__name__)(*args, **kwargs)
