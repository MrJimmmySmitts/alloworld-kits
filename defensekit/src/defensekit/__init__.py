r"""defensekit: a tower defence's rules, with no toolkit (on arcadekit's steps and vectors).

* :mod:`defensekit.defence` - a whole one, played: a :class:`~defensekit.defence.Defence`
  from its :class:`~defensekit.defence.Setup` (its waves, towers, coin and lives), telling the
  player its :mod:`defensekit.news` in the game's own words. The rest are its parts:
* :mod:`defensekit.challenge` - how hard it is: a :class:`~defensekit.challenge.Challenge`
  makes the same defence faster and poorer (or gentler).
* :mod:`defensekit.track` - the road: a :class:`~defensekit.track.Track` through
  points, a distance along it turned into a spot and a heading, how far a spot is
  from it, and the same road stood upright (:meth:`~defensekit.track.Track.transposed`).
* :mod:`defensekit.following` - going along it: a :class:`~defensekit.following.Follow`,
  the behaviour of whatever walks the road.
* :mod:`defensekit.foes` - foes in layers: a :class:`~defensekit.foes.Rank` (speed,
  toughness, what it becomes when beaten), a :class:`~defensekit.foes.Ladder` of them
  (each rank's harm and hits), and the :class:`~defensekit.foes.Horde` walking the
  road: slowed, stunned, struck (a hit's extra damage carrying into the rank beneath)
  and let through.
* :mod:`defensekit.waves` - a :class:`~defensekit.waves.Wave` of
  :class:`~defensekit.waves.Group`\ s, and the :class:`~defensekit.waves.Spawner`
  that sends one in, step by step.
* :mod:`defensekit.targeting` - a tower's :class:`~defensekit.targeting.Aim` (first,
  last, strong, close), :func:`~defensekit.targeting.pick` and
  :func:`~defensekit.targeting.chain`, a strike that leaps from foe to foe.
* :mod:`defensekit.tiers` - upgrade :class:`~defensekit.tiers.Paths` of
  :class:`~defensekit.tiers.Tier`\ s, only one of them taken far.
* :mod:`defensekit.placing` - :func:`~defensekit.placing.blocked`: whether a tower
  may stand at a spot (on the field, off the roads, clear of the others).
* :mod:`defensekit.towers` - towers, described: a :class:`~defensekit.towers.Kind` (its
  price, numbers, what it does and what its tiers change), and a
  :class:`~defensekit.towers.Tower` that stands.
* :mod:`defensekit.stats` - their numbers, and what a tier does to them.
* :mod:`defensekit.aiding` - towers that strengthen their neighbours.
* :mod:`defensekit.attacks` - what they do: a pulse, a bolt that leaps, traps laid, and the
  player's own sweep of the road (shooting is arcadekit's own
  :class:`~arcadekit.actions.Shoot`, its shots :mod:`defensekit.missiles`).
* :mod:`defensekit.working` - a tower at work, as what it does sees it.
* :mod:`defensekit.battle` - the :class:`~defensekit.battle.Battle` between them, step by
  step, and what beating foes pays.
* :mod:`defensekit.traps` - a :class:`~defensekit.traps.Trap` left on the road.
"""
