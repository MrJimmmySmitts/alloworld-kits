"""The one root of everything in a game, and the six roles its elements play (no toolkit).

* :class:`Entity` is there: it has a place and a size, and can be reached.
* :class:`Behaviour` says where an entity goes next.
* :class:`Action` is something done, whoever does it.
* :class:`Effect` is on someone for a while.
* :class:`Rule` is in force, told of each of the game's moments; :class:`Rules` are those that are.
* :class:`Piece` is a part of what's on the screen; a :class:`Page` is a piece made of pieces.
"""

from __future__ import annotations

from arcadekit.actions import Action
from arcadekit.behaviours import Behaviour
from arcadekit.effects import Effect
from arcadekit.element import Element
from arcadekit.entities import Entity, in_reach, nearest
from arcadekit.rules import Rule, Rules
from hudkit.pieces import Page, Piece

__all__ = [
    "Action", "Behaviour", "Effect", "Element", "Entity", "Page", "Piece", "Rule", "Rules",
    "in_reach", "nearest",
]  # fmt: skip
