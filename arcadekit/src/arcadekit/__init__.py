"""arcadekit: a small core for 2D arcade games, with no toolkit and no dependencies.

* :mod:`arcadekit.core` - a game's rules move on in fixed steps
  (:class:`~arcadekit.core.ArcadeGame`), with seeded randomness, so a game played
  from the same seed with the same inputs always plays out the same
  (:func:`~arcadekit.core.replay`); :class:`~arcadekit.core.Stepper` turns real
  time into steps. Buttons, the mouse, and two thumb sticks (:class:`~arcadekit.core.Stick`):
  one to move, one to aim.
* :mod:`arcadekit.vector` - 2D vectors (``y`` grows downwards, as on screen).
* :mod:`arcadekit.collide` - a ball against walls, boxes and posts, moved in
  small enough steps that it can never pass through anything.
* :mod:`arcadekit.flipper` - a pinball flipper that strikes the ball as it swings.
* :mod:`arcadekit.combat` - fighters with health and a team, hits that knock back
  and guard, healing, and a melee arc.
* :mod:`arcadekit.projectiles` - shots for players and enemies: weapons with a wait
  and a cost (ammo, health, or none), spreads, range, pierce, and landing them.
* :mod:`arcadekit.paths` - shortest ways round a grid's walls, stepping away, and line
  of sight.
* :mod:`arcadekit.behaviours` - how enemies move: wander, pace, patrol, chase, flee,
  and hunt by sight, searching where the target was last seen.
* :mod:`arcadekit.floors` - a floor of rooms joined by doors (in a row, or grown at
  random), and a crawl through it, each room's doors shut until it's cleared.
* :mod:`arcadekit.upgrades` - level-ups in a run, and three upgrades offered at each.
* :mod:`arcadekit.interactables` - chests, levers and pressure plates, locked or not,
  linked to the targets they power.
* :mod:`arcadekit.element` - the one root of the roles a game's elements play.
* :mod:`arcadekit.entities` - what's there, with a place and a size, and who's within reach;
  :mod:`arcadekit.combatants` - one with a fighter for its body.
* :mod:`arcadekit.effects` - what's on someone for a while (buffs, poisons), counted in
  steps, some with charges to use; :mod:`arcadekit.conditions` - the usual ones: guarded,
  stunned, burning, slowed and shielded.
* :mod:`arcadekit.powers` - an action that takes time to come back; :mod:`arcadekit.buildup` -
  something that builds up, level by level, until it's let go.
* :mod:`arcadekit.notices` - what a game says for a moment.
* :mod:`arcadekit.goals` - what a player's asked to do, stage by stage, and how far they've got;
  :mod:`arcadekit.combos` - named runs of things done soon after each other. Both are told of
  the same :mod:`arcadekit.deeds`.
* :mod:`arcadekit.turns` - a game played a turn at a time, that can be taken back;
  :mod:`arcadekit.seats` - players round a table, their sides, and whose turn it is.
* :mod:`arcadekit.actions` - what can be done, whoever does it: a player, an enemy or a tower;
  :mod:`arcadekit.tags` - what a thing's tags are for, and what gives it more.

A UI only draws a game and passes it the player's input; see ``sketchkit`` for
drawing one.
"""
