"""ballkit: a game of a ball kept in play, with no toolkit (on arcadekit's steps and collisions).

A breakout, a pinball table, a bat and ball: whatever it bounces off, a ball waits to be served,
flies, strikes things, and is lost.

* :mod:`ballkit.bricks` - a whole game of breaking walls: a :class:`~ballkit.bricks.BrickGame` on
  its :class:`~ballkit.bricks.Court`.
* :mod:`ballkit.pinball` - a whole game of pinball: a :class:`~ballkit.pinball.PinballGame` on a
  table described, drawn by :mod:`ballkit.tablelook`. Its parts are further down.
* :mod:`ballkit.look` - how that's drawn until it has its own art: a
  :class:`~ballkit.look.BrickLook`, in the colours :mod:`ballkit.worn`.
* :mod:`ballkit.paddle` - the :class:`~ballkit.paddle.Paddle` that sends the ball back.
* :mod:`ballkit.playing` - any game of a ball: a :class:`~ballkit.playing.BallGame` serves it,
  flies it, tells of what it strikes, and counts the balls left as it's lost.
* :mod:`ballkit.flight` - how a ball goes: a :class:`~ballkit.flight.Flight` (gravity, a top
  speed) through what's solid and off any flippers.
* :mod:`ballkit.pace` - a :class:`~ballkit.pace.Pace`: the ball's speeds, and what speeds it up.
* :mod:`ballkit.angles` - sending a ball at an angle, off where it met a bat, and never too flat.
* :mod:`ballkit.wall` - a wall to break: a :class:`~ballkit.wall.Wall` of blocks, what the ball
  hits and what that does, until it's cleared. The rest are its parts:
* :mod:`ballkit.blocks` - a :class:`~ballkit.blocks.Kind` of block, described, and one standing.
* :mod:`ballkit.grid` - where they go: a :class:`~ballkit.grid.WallGrid`.
* :mod:`ballkit.maps` - walls written out as maps, and :func:`~ballkit.maps.read`.
* :mod:`ballkit.making` - walls made up by chance, to a :class:`~ballkit.making.Recipe`.
* :mod:`ballkit.changing` - blocks that change those beside them when they're broken.
* :mod:`ballkit.spreading` - blocks that spread into their neighbours.
* :mod:`ballkit.tables` - a pinball :class:`~ballkit.tables.Table`: its walls and curves, bumpers,
  slingshots, banks of targets, one-way gates and flippers.
* :mod:`ballkit.plunger` - the :class:`~ballkit.plunger.Plunger` that launches the ball.
* :mod:`ballkit.nudging` - nudging the table, and tilting it.
* :mod:`ballkit.lights` - things lit one by one, until they all are.
* :mod:`ballkit.holes` - a :class:`~ballkit.holes.Hole` that catches the ball and throws it out.
"""
