"""What a player carries and can use in a game, a button each under the play: a :class:`Tool`.

A game with such things (charms, bombs, potions) says what's carried now (the spec's
``tools``) and uses one by its key (its ``use_tool``). The screens show a row of
buttons under the play area, so each is used in one touch, and on the desktop by the
number keys too. A game with none carried now (another mode, say) shows no row.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tool:
    """One kind of thing carried: its key, a short name, and how many.

    ``ready`` says whether it can be used now, ``held`` that it's in hand, waiting for
    the player's next move; ``tip`` is what it does, for where there's a pointer.
    """

    key: str
    name: str
    count: int
    ready: bool = True
    held: bool = False
    tip: str = ""
