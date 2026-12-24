"""hudkit: what's on a game's screen, apart from the world it's drawn over (no toolkit).

Everything on it is a :class:`~hudkit.pieces.Piece`, and a :class:`~hudkit.pieces.Page` is a
piece that holds pieces (:mod:`hudkit.pieces`): a HUD, and menukit's menus and settings.

A game's screen is a :class:`~hudkit.place.Screen` of a fixed size, in units of its own.
On it are two layers, neither knowing where the other is:

* :mod:`hudkit.hud` - the :class:`~hudkit.hud.Hud`: its pieces, each at a place held to an
  edge or corner of the screen, drawn in order, and which one the pointer is on.
* :mod:`hudkit.view` - the :class:`~hudkit.view.View` the world is seen through: any part of
  it, at any scale, drawn on the same sketch; and where on it the pointer is.

:mod:`hudkit.place` says where things go. What a piece looks like is the game's own, or
:mod:`sketchkit.hud`'s (gauges, pips, prompts, panels).
"""
