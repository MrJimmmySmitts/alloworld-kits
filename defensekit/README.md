# defensekit

A tower defence, with no toolkit: on `arcadekit`'s fixed steps and vectors, so a
game built on it replays exactly and plays the same on the desktop and a phone.

- `defensekit.defence`: a whole tower defence, played. A `Setup` says what it's made of (the
  ranks, the waves, the towers, the coin and lives, what's paid, the player's own power), and a
  `Defence` plays it: `send()` a wave or let `auto` do it, `place()`, `upgrade()` and `sell()`
  towers, `use_power()`, play it `fast`, win or lose.
- `defensekit.playing`: that, on the screen. A `DefenceGame` is a `Defence` with a frame, the
  panel and a look: picking and placing (on a phone the first tap shows where and the second
  places it), the card, a sale that asks first, and `KEYS`. A game adds to its `pieces()`.
- `defensekit.frame`: where it all goes. `wide()` has the panel beside the field, `upright()`
  under it, each worked out from the field's size and how many towers there are (`Shows`);
  `laid()` puts a map's road on the field, on its side when it's upright.
- `defensekit.panel`: the panel's pieces (hudkit's), and its own words (`Labels`).
- `defensekit.look`: `DefenceLook`, plain shapes for everything on the field, for a game to
  inherit from and draw its own way, a thing at a time.
- `defensekit.news`: what it has to tell the player (`News`: a wave sent, one got through, too
  dear, won, ...), for the setup's `says` to put in the game's own words; `plain()` has some.
- `defensekit.track`: `Track`, the road foes walk, through points. `at(distance)` is the
  spot that far along, `heading(distance)` the way it goes there; `gap(spot)` is how far
  a spot is from the road and `nearest(spot)` how far along its nearest point lies (to
  drop something on it). `transposed()` swaps across and down (a wide map stood upright
  on a phone) and `moved(by)` puts it where its field is drawn.
- `defensekit.following`: `Follow`, arcadekit's `Behaviour` for going along a `Track`: a
  foe's, on rails (`along`), or anything's that's steered and may be knocked off it (`aim`).
- `defensekit.foes`: foes in layers. A `Rank` has a speed, a `toughness` (hits it takes)
  and what it `becomes` when they're spent; it may be `hidden`, shrug off some kinds of harm
  (`shrugs`), and have `tags` of the game's own. A `Ladder` holds the ranks, refusing one that becomes a rank not there or
  itself, and counts each rank's `harm` (its layers: the cost of letting it through) and
  `hits` (every hit to beat it all). A `Horde` is the foes on a track: `add` one, `step`
  them all (returning those through), `hit` one (a hit's extra damage goes on into the
  rank beneath; what it becomes walks on from where it fell, a little apart), `within` a
  reach of a spot, and each `Foe` (an arcadekit `Entity`) can be slowed (`slow_down`) or stunned (`stun`).
- `defensekit.waves`: a `Wave` of `Group`s (so many of a rank, so many seconds apart,
  from so far in); `schedule()` lays it out in steps, and a `Spawner` sends it in.
- `defensekit.targeting`: `Aim` (`FIRST`, `LAST`, `STRONG`, `CLOSE`; `next()` cycles),
  `pick()` the foe a tower aims at within its reach (`sees` leaves out the hidden), and
  `chain()`, a bolt that leaps from foe to foe.
- `defensekit.tiers`: `Paths` of `Tier`s, bought in order: any path up to `open` tiers,
  only `deep` of them farther (`shut()` says why not: `Shut.TOP` or `Shut.OTHER_PATH`),
  and what it all cost (`spent()`, for a sale). A tier can say what it `changes`.
- `defensekit.towers`: a tower, described. A `Kind` is its price, its numbers, the arcadekit
  `Action` it `does` with them, and its paths. A `Tower` is one that stands: buy its tiers, turn
  its aim, and see what it's `worth` sold.
- `defensekit.stats`: a tower's numbers. `Stats` are all towers' (reach, wait, damage, slow, stun
  and so on), `ShotStats`, `BoltStats` and `TrapStats` those of one that shoots, casts a bolt or
  leaves traps, `EarnStats` those of one that brings in coin and lives after each wave, and `AidStats` those of one
  that strengthens its neighbours; tiers change them with `sets()`, `adds()` and `times()`.
- `defensekit.aiding`: a tower with `AidStats` helps every other in its reach that fights: it acts
  more often, reaches farther, hurts more or sees the hidden. Help doesn't add up: the best of
  each kind counts. The look marks who is helped, and the card counts them.
- `defensekit.attacks`: what towers do. `Pulse` is everyone near, `Bolt` leaps from foe to foe,
  `Lay` leaves traps on the road; one that shoots does arcadekit's own `Shoot`. `Sweep` is the
  player's: everyone on the road, for an arcadekit `Power` that recharges. Each shows a flash
  (`battle.flashes`) that looks as its key says, for the game to draw.
- `defensekit.challenge`: how hard it is. A `Challenge` (the foes' `pace`, the share of the
  `coin`) makes a harder or gentler `Setup` of the same one, and `challenge_of()` finds the one picked.
- `defensekit.battle`: the fight. A `Battle` on a `Field` places towers where they may stand,
  moves everything on a `step()`, has each tower act when it's ready, and strikes foes
  (`strike()`, with a kind of harm); what's beaten waits in `takings()`.
- `defensekit.working`: a tower at work, for an attack of a game's own: the foe it aims at, those
  near, the road in reach, and striking, slowing, shooting and flashing.
- `defensekit.traps`: a `Trap` left on the road, for so many foes or so long.
- `defensekit.placing`: `blocked()`, what's in a tower's way at a spot: `Blocked.OUTSIDE`
  the field, on a `ROAD`, or `CROWDED` by another (`None`: nothing).

```python
ladder = Ladder([Rank("page", 2.0), Rank("knight", 1.6, becomes=("page",))])
track = Track.of([(0, 5), (10, 5), (10, 0)])
horde = Horde(track, ladder)
spawner = Spawner(Wave.of(Group("knight", 5, gap=0.8)))
# each step: for rank in spawner.step(): horde.add(rank); through = horde.step()
target = pick(horde, Vec(5, 3), reach=3.0, aim=Aim.FIRST)
```

Two towers, a power of the player's own, and a game of them:

```python
EMBER = Kind(
    "ember",
    "Ember",
    200,
    ShotStats(reach=3.6, wait=0.6, harm="fire"),
    does=Shoot(key="fireball", name="Fireball"),
    paths=Paths(((Tier("Twin flame", 320, "Two at once", (sets(shots=2, spread=12),)),),)),
)
FROST = Kind(
    "frost",
    "Frost",
    300,
    Stats(reach=2.3, wait=1.3, damage=0, slow=0.55, slow_for=1.4),
    does=Pulse(key="chill", name="Chill"),
    aims=False,
)
ROAR = Sweep(key="roar", name="Roar", stun_for=2.0)
SETUP = Setup(
    ladder,
    [Wave.of(Group("knight", 5, gap=0.8))],
    (EMBER, FROST),
    coin=650,
    power=ROAR,
    recharge=45,
)
game = Defence(seed, SETUP, Field(track, area=(0, 0, 10, 8)))
ember = game.place(EMBER, Vec(5, 3))  # (None if it can't stand there, or is too dear)
game.upgrade(ember, 0)
game.send()
# each step: game.step(); then game.coin, game.lives, game.note, game.over, game.won
```

The same on the screen, to click (`alloengine.defence.defence_spec` makes an app of it):

```python
WIDE = wide(24, 16, Shows(kinds=2))
road = Track.of([(0, 5), (20, 5), (20, 12)])  # a map, laid out wide from (0, 0)
game = DefenceGame(seed, SETUP, WIDE, WIDE.laid(road, width=1.2, keep=2.0))
game.point(x, y)  # a click or a tap; game.aim(x, y) as the mouse moves
game.draw(sketch)
```

Install for development: `python -m pip install -e defensekit`. Tests:
`python -m pytest defensekit/tests`.
