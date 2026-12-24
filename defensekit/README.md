# defensekit

A tower defence's rules, with no toolkit: on `arcadekit`'s fixed steps and vectors, so a
game built on it replays exactly and plays the same on the desktop and a phone.

- `defensekit.track`: `Track`, the road foes walk, through points. `at(distance)` is the
  spot that far along, `heading(distance)` the way it goes there; `gap(spot)` is how far
  a spot is from the road and `nearest(spot)` how far along its nearest point lies (to
  drop something on it). `transposed()` swaps across and down (a wide map stood upright
  on a phone) and `moved(by)` puts it where its field is drawn.
- `defensekit.following`: `Follow`, arcadekit's `Behaviour` for going along a `Track`: a
  foe's, on rails (`along`), or anything's that's steered and may be knocked off it (`aim`).
- `defensekit.foes`: foes in layers. A `Rank` has a speed, a `toughness` (hits it takes)
  and what it `becomes` when they're spent, with `tags` of the game's own (hidden,
  fireproof). A `Ladder` holds the ranks, refusing one that becomes a rank not there or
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
  and what it all cost (`spent()`, for a sale).
- `defensekit.placing`: `blocked()`, what's in a tower's way at a spot: `Blocked.OUTSIDE`
  the field, on a `ROAD`, or `CROWDED` by another (`None`: nothing).

```python
ladder = Ladder([Rank("page", 2.0), Rank("knight", 1.6, becomes=("page",))])
horde = Horde(Track.of([(0, 5), (10, 5), (10, 0)]), ladder)
spawner = Spawner(Wave.of(Group("knight", 5, gap=0.8)))
# each step: for rank in spawner.step(): horde.add(rank); through = horde.step()
target = pick(horde, Vec(5, 3), reach=3.0, aim=Aim.FIRST)
```

Install for development: `python -m pip install -e defensekit`. Tests:
`python -m pytest defensekit/tests`.
