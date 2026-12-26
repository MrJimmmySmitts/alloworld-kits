"""AlloEngine: a 2D game engine, the kits brought together by the roles a game's parts play.

A game is made of elements (:class:`~alloengine.roles.Element`), and each plays a role: it's an
entity, or it says where one goes, or it's something done, or something on someone for a while,
or a piece of the screen. A game inherits from the roles, and the engine does the rest.

* :mod:`alloengine.roles` - the root, and the six roles.
* :mod:`alloengine.play` - the game itself: fixed steps, chance, controls, vectors.
* :mod:`alloengine.fight` - fighters, hits, shots, and the usual effects of a fight.
* :mod:`alloengine.shooter` - an entity that fights, and can do any action that shoots.
* :mod:`alloengine.screen` - drawing, colours, and the HUD.
* :mod:`alloengine.alone` - the game as an app of its own, its records kept.
* :mod:`alloengine.progress` - what it keeps between games: what's counted, levels, what opens.
* :mod:`alloengine.keeper` - the keeper of that, for the screens.
* :mod:`alloengine.cards` - a solitaire (cardkit's) as the screens show it.
* :mod:`alloengine.qt` - its window on the desktop (the ``qt`` extra: the only toolkit here).
* :mod:`alloengine.design` - its design document, in a set pattern, kept true to its code.
* :mod:`alloengine.recording` - how it plays and looks, recorded, to prove a change kept both.

It only brings the kits together: a game that needs more of one (a dungeon's floors, a tower
defence's roads) uses that kit beside it.
"""
