"""trekkit: a game played on squares, a cell at a time, with no toolkit (on arcadekit's steps).

A snake, a party in single file, a caterpillar: something long goes from square to square, eats and
grows, and meets what's in its way.

* :mod:`trekkit.trek` - a whole game of it: a :class:`~trekkit.trek.TrekGame`, whose party's length
  is its health, bumping into things, bashing them, opening them, eating and being bitten.
* :mod:`trekkit.snake` - the classic: a :class:`~trekkit.snake.SnakeGame` on a walled field.
* :mod:`trekkit.filing` - what both are: a :class:`~trekkit.filing.FileGame`, steered with the
  arrows, moving once in so many steps.
* :mod:`trekkit.line` - the :class:`~trekkit.line.Line` itself: its cells, growing, and the turns
  queued for it.
* :mod:`trekkit.things` - a :class:`~trekkit.things.Kind` of thing in the way, described (a
  boulder, a gate, a wolf), and one standing.
* :mod:`trekkit.pickups` - a :class:`~trekkit.pickups.Pickup`, described: what it's worth, how much
  it feeds, and what it does for a while.
* :mod:`trekkit.walks` - how creatures get about: wandering, plodding, patrolling, foraging and
  chasing.
* :mod:`trekkit.ground` - where it all is: a :class:`~trekkit.ground.Field`, walled or open.
* :mod:`trekkit.wilds` - a trek with no edge, harder further out: a
  :class:`~trekkit.wilds.WildGame`, played in a land.
* :mod:`trekkit.land` - a :class:`~trekkit.land.Land`, described: where a party starts, what the
  areas past it hold, and handmade landmarks. It checks itself.
* :mod:`trekkit.recipes` - what a made-up area holds, by how far out it is.
* :mod:`trekkit.maps` - ground written out as letters, and what each stands for.
* :mod:`trekkit.world` - a land as a game has left it, an area at a time.
* :mod:`trekkit.window` - what of it is on screen, following the leader.
* :mod:`trekkit.look` - how it's all drawn till it has its own art: a
  :class:`~trekkit.look.TrekLook` and a :class:`~trekkit.look.SnakeLook`.
* :mod:`trekkit.signs` - plain shapes for things, creatures and pickups, from what each does.
* :mod:`trekkit.worn` - the colours a party wears.
* :mod:`trekkit.ways` - the four ways, and cells beside one another.
"""
