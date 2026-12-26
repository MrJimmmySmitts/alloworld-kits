# ballkit

A ball kept in play, with no toolkit: a breakout, a pinball table, a bat and ball. It's built on
`arcadekit`'s fixed steps and collisions, so a game made with it replays exactly and plays the
same on the desktop and a phone.

- `ballkit.playing`: the game of it. A `BallGame` has the ball wait to be served (`serve()`),
  flies it, tells the game of each thing it strikes, and counts the balls left as they're lost,
  until the last ends it. A game says where the ball waits (`resting()`), what's solid
  (`solids()`) and what a strike does (`struck()`). It may say more: what's done each step
  (`before()`, `waiting()`, `in_play()`, `flown()`), that a ball is held for now (`held_still()`),
  has rolled back to be served again (`settled()`), or is given back when it's lost (`saved()`).
  Its `flippers` turn by themselves.
- `ballkit.flight`: how a ball goes. A `Flight` has the gravity and the top speed; `fly()` moves a
  ball one step, bouncing, never through anything thin however fast it goes.
- `ballkit.pace`: a `Pace`, the ball's speeds and what speeds it up: a number of hits, or anything
  the game names, each once.
- `ballkit.angles`: `heading()` sends a ball at an angle, `off_bat()` is the angle by where a bat
  met it, `steepened()` keeps it from running flat, and `at_speed()` changes only its speed.
  `sent_off()` is a bumper's kick: it leaves at some speed at least.

```python
class Squash(BallGame):
    width, height = 20.0, 30.0
    flight = Flight(gravity=20)

    def __init__(self, seed):
        super().__init__(seed, radius=0.5)
        self.bat = 10.0
        self.rest()

    def resting(self):
        return Vec(self.bat, 28)

    def solids(self):
        return WALLS

    def struck(self, hit):
        self.score += 1

    def pressed(self, control):
        self.start()
        self.serve(heading(0.3, 20))
```

The whole of The Forge (bricks) and Dungeon Delve (pinball) play the same on it, scene for scene.

## A whole game of bricks

`ballkit.bricks` is all of the above as one game: a `Court` describes the field (its size, where
walls stand, the paddle, the ball's speeds and angles), and a `BrickGame` plays on it. The keys or
the pointer move the paddle and serve; the ball breaks what it hits, speeds up and is lost; and
when a wall's cleared the next goes up, until there are none (won) or no balls. A game says what
each wall is (`build()`), and may say what breaking a block does besides its points (`broke()`),
what a cleared wall does (`cleared()`), and hear of the paddle, the sides and the serve.

- `ballkit.paddle`: the `Paddle` itself, for a game that isn't about bricks.

```python
COURT = Court(20, 30, GRID, paddle_top=27, paddle_width=4, speeds=(15, 20, 25), at_hits=(4, 12))


class Bricks(BrickGame[Kind]):
    def __init__(self, seed):
        super().__init__(seed, COURT)
        self.next_wall()

    def build(self, number):
        if number > len(MAPS):
            return None
        return Wall(GRID, read(MAPS[number - 1], KINDS, GRID), self.random)
```

`ballkit.look` draws it. A `BrickLook` gives each kind of block a colour, its mark and a dot for
each hit left, outlines where one will spread next (`BrickGame.foreseen()`), and puts hudkit's
pieces on the field under the ball: the wall's number and the spare balls, or the game's own words
and bars. A game's own look inherits from it and says only what differs.

`ballkit.worn`: what the player has dressed it in (`game.worn = Worn(ball="#FFAA00")`): the ball,
the paddle, a finish on the blocks, a backdrop, a trail, and a ring round each block broken. The
rules never read it.

`alloengine.bricks.brick_spec()` is what the screens need to show one, and `task table:bricks`
plays one made of nothing but these.

For a ball that heats up away from the paddle, `arcadekit.buildup` counts it.

## A wall to break

- `ballkit.blocks`: what it's made of. A `Kind` has its mark on a map, its health (`None`: it
  never breaks), its points, and whether it may be left standing; a game inherits from it to say
  more. `Kinds` gathers a game's, refusing two with one mark.
- `ballkit.grid`: a `WallGrid`, where the blocks go and how big each is.
- `ballkit.maps`: a wall written out, a character a block, and `read()`, which refuses one that's
  wrong. `ballkit.making` makes them up by chance instead, to a `Recipe`: how common each kind
  is, runs of one kind, and gaps.
- `ballkit.wall`: a `Wall`, those standing. `solids()` is what the ball could touch, `hit()` which
  block it did, `strike()` harms one and says what came of it, and `cleared` is whether all that
  must be broken is.
- `ballkit.changing`: kinds that do something to the wall, each by a rule: `Changes` turns the
  blocks beside one that's broken into others, such as a flux that cleans slag into iron. A rule
  of a game's own is a `WallRule`, told of each block broken and each step.
- `ballkit.spreading`: kinds that spread into the blocks beside them, each by a rule: `RunsOn` when
  one's broken, `Creeps` every so often. Where each goes next is chosen ahead, for a game to show
  (`Wall.next_for()`).

```python
ICE = Kind("i", "Ice", points=1)
MOSS = Kind("m", "Moss", optional=True)
GRID = WallGrid(columns=10, rows=6, width=2.0)
blocks = read(WallMap("The gate", ("iiiiiiiiii", "iii iiimii")), Kinds((ICE, MOSS)), GRID)
wall = Wall(GRID, blocks, game.random, (Creeps(MOSS, seconds=6),))
```

## A whole game of pinball

`ballkit.pinball` is a game on a table that's described. Left and right flip; holding the main
button pulls the plunger, and letting go launches; up nudges the table, and too many nudges at once
tilt it, so that nothing kicks, flips or scores till that ball's lost. A game says what each thing
hit is worth (`bumped()`, `slung()`, `target_hit()`), with `gain()`, which multiplies by `times`.
It may say more: what else is solid (`extras()`), which holes are open (`holes()`, `fell()`), that a
ball lost soon is given back (`save_for()`), and hear of a launch and a ball lost. `say()` shows a
few words for a moment, and `go_to()` plays on at another table.

- `ballkit.tables`: a `Table` is its walls (`curve()` bends them round a corner), its `Bumper`s,
  `Sling`s (`mirrored()` makes the other side's), `Bank`s of targets, one-way `Gate`s and `Pair`s
  of flippers.
- `ballkit.plunger`, `ballkit.nudging`, `ballkit.lights` and `ballkit.holes` are the parts, for a
  game that isn't pinball: the pull and the launch, the danger and the tilt, things lit one by one
  until they all are, and a hole that catches the ball and throws it out.
- `ballkit.tablelook` draws it, in plain shapes: a `TableLook`, with `usual()`'s words (tilted,
  careful, what the game says) and spare balls on it. A game's own look inherits from it and says
  only what differs; `spikes()` are along a slingshot's face.

For a goal to play for and combos to make, `arcadekit.goals` and `arcadekit.combos` are told of what
the ball hits. `alloengine.pinball.pinball_spec()` is what the screens need to show it all, and
`task table:pinball` plays a table made of nothing but these.

```python
LEFT = Sling(Vec(2, 21), Vec(2, 25), Vec(4, 27))
TABLE = Table(
    width=20,
    height=36,
    walls=WALLS,
    plunger=Plunger(left=18.5, right=20, top=34.5),
    pairs=(Pair(Vec(9.25, 30.5), spread=4.2, length=3.2),),
    bumpers=(Bumper(Vec(6, 9), radius=1.2), Bumper(Vec(12, 9), radius=1.2)),
    slings=(LEFT, LEFT.mirrored(9.25)),
    banks=(Bank.column(left=0, tops=(13, 15, 17), width=0.6, height=1.4),),
    gates=(Gate(Vec(18.5, 9), Vec(20, 7.8)),),
)


class Pinball(PinballGame):
    def __init__(self, seed):
        super().__init__(seed, TABLE)

    def bumped(self, index):
        self.gain(100)

    def target_hit(self, bank, index, lit):
        self.gain(5000 if lit is Lit.ALL else 500)
```
