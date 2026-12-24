"""The one root of everything in a game, and the five roles its elements play (no toolkit).

* :class:`Entity` is there: it has a place and a size, and can be reached.
* :class:`Behaviour` says where an entity goes next.
* :class:`Action` is something done, whoever does it.
* :class:`Effect` is on someone for a while.
* :class:`Piece` is a part of the screen over the play. (It's hudkit's, which knows nothing of
  the others, so it's a role by what it does and not by inheriting from :class:`Element`.)
"""

from __future__ import annotations

from arcadekit.actions import Action
from arcadekit.behaviours import Behaviour
from arcadekit.effects import Effect
from arcadekit.element import Element
from arcadekit.entities import Entity, in_reach, nearest
from hudkit.hud import Piece

__all__ = ["Action", "Behaviour", "Effect", "Element", "Entity", "Piece", "in_reach", "nearest"]
