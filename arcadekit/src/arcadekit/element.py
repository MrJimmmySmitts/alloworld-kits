"""The one root of everything a game is made of: :class:`Element` (no toolkit).

Every role an element can play inherits from it, each an abstract class in a module of its
own, and a game's own things inherit from a role:

* :class:`~arcadekit.effects.Effect` is on someone for a while.
* :class:`~arcadekit.entities.Entity` is somewhere, and can be met.
* :class:`~arcadekit.behaviours.Behaviour` says where an entity goes next.
* :class:`~arcadekit.actions.Action` is something that can be done, whoever does it.
* :class:`~arcadekit.rules.Rule` is in force, and told of each of the game's moments.
* ``hudkit.pieces.Piece`` is a part of what's on the screen (hudkit's, which can draw).

It says nothing about its elements itself: what each has (a key, a place) is its role's to say.
"""

from __future__ import annotations

from abc import ABC


class Element(ABC):  # noqa: B024 - what's abstract is each role's own
    """Anything a game is made of."""

    __slots__ = ()
