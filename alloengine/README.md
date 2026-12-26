# AlloEngine

AlloWorld's 2D game engine: the kits brought together by the roles a game's parts play. No
toolkit, except the window (`alloengine[qt]`).

Everything in a game is an `Element`, and plays one of six roles. A game inherits from the
roles, and the engine does the rest.

| Role | What it is | You write |
| --- | --- | --- |
| `Entity` | Something that's there | its `position` and `radius` |
| `Behaviour` | Where an entity goes next | `aim` |
| `Action` | Something done, whoever does it | `land` |
| `Effect` | On someone for a while | its `key`, and `act` if it does something |
| `Rule` | In force, and told of each moment | what it does at its moments |
| `Piece` | A part of what's on the screen | how it's drawn |

## An entity

```python
from dataclasses import dataclass

from alloengine.play import Vec
from alloengine.roles import Entity, in_reach


@dataclass
class Coin(Entity):
    position: Vec
    radius: float = 0.3


coins = [Coin(Vec(1, 1)), Coin(Vec(9, 9))]
assert in_reach(coins, Vec(1.5, 1), 0.5) == coins[:1]
```

One that fights and shoots is a `Shooter` (`alloengine.shooter`): a player and an enemy alike.

## A behaviour

```python
import random

from alloengine.play import open_world
from alloengine.roles import Behaviour


class Fall(Behaviour):
    def aim(self, here, world):
        return here + Vec(0, 1)


world = open_world(20, 15, random.Random(1))
coins[0].position += Fall().steer(coins[0], world, 0.25)
assert coins[0].position == Vec(1, 1.25)
```

## An action

```python
from alloengine.fight import Launcher, Load, Shoot
from alloengine.shooter import Shooter

SPIT = Shoot(key="spit", name="Spit")
CANNON = Shoot(key="cannon", name="Cannon", load=Load(damage=3, speed=0.5))

hero = Shooter(Vec(5, 9), 0.4, 3, team="us", launcher=Launcher(speed=12), way=Vec(0, -1))
(shot,) = hero.does(CANNON)
assert shot.damage == 3
```

`does` waits out the launcher's wait itself; call `hero.tick()` once a step.

In a game played a turn at a time, what's on the table is a value that's never changed, and `Turns`
keeps every one there's been. An action is done by the turns, so each can be taken back:

```python
from alloengine.play import Turns
from alloengine.roles import Action


@dataclass(frozen=True, kw_only=True)
class Take(Action):
    count: int

    def ready(self, by):
        return by.now >= self.count

    def land(self, by):
        by.play(by.now - self.count)


matches = Turns(21)
assert matches.do(Take(key="take", name="Take", count=3)) and matches.now == 18
assert matches.undo() and matches.now == 21
```

With several players, `Seats` says who sits where and on whose side, and `SeatedTurns` lets only the
one whose turn it is play. In a card game, each player is given a `View` of the table
(`cardkit.seeing`): what they can see, and no way to the rest.

## An effect

```python
from alloengine.fight import Shield, Status, hurt

hero.fighter.effects.put(Shield.until_hit())
hurt(hero.fighter, 1)
assert hero.fighter.health == 3 and not hero.fighter.effects.on(Status.SHIELDED)
```

A thing that's moved can be seen on its way there: `Glide` (`alloengine.play`) is an effect too.

One that only needs to be on or off needs no class: `effects.start("quick", steps(8))`.

## A rule

What a game's moments are is its own to say: a class of its own from `Rule`, with a method for
each that does nothing. Each rule inherits from that, and says only what it does. The game tells
them all, and never asks which they are.

```python
from alloengine.roles import Rule, Rules


class Upgrade(Rule):
    def hatched(self, hero):
        """The hero's just begun."""

    def luck(self):
        return 0


class Tough(Upgrade):
    def hatched(self, hero):
        hero.fighter.health += 2


class Clover(Upgrade):
    def luck(self):
        return 5


taken = Rules([Tough(), Clover(), Clover()])
taken.tell(Upgrade.hatched, hero)
assert hero.fighter.health == 5
assert sum(taken.ask(Upgrade.luck)) == 10
```

Two sorts of rule come ready made, both told of what the player does (`arcadekit.deeds`): a
`Goal` counts towards something asked of them, such as a floor's quest (`arcadekit.goals`), and a
`Combo` is a named run of deeds done soon after each other (`arcadekit.combos`). A game describes
its own.

`any(taken.ask(...))` stops at the first that says yes.

## A piece

```python
from alloengine.roles import Piece
from alloengine.screen import Anchor, Hud, Place


def health(sketch, box, game):
    sketch.text(*box.centre, str(game.hero.fighter.health))


HUD = Hud([Piece("health", Place(Anchor.TOP_LEFT, 2, 0.5, 0.2, 0.2), health)])
```

A piece that answers a press is a class of its own, and a `Page` is a piece made of pieces:

```python
from alloengine.roles import Page, Piece
from alloengine.screen import Anchor, Place


class Done(Piece):
    def draw(self, sketch, box, game):
        sketch.text(*box.centre, "Done")

    def press(self, at, box, game):
        game.open = False


BAG = Page([Done("done", Place(Anchor.BOTTOM, 3, 1, 0, 0.5))], shown=lambda game: game.open)
```

`BAG.press(at, box, game)` hands a press to the piece it landed on.

Most buttons need no class: `Button("undo", place, "Undo", MyGame.undo, live=MyGame.moved)`, from
`alloengine.screen`, which has `Carried` and `landing` too, for what's dragged and dropped.

## The game, and its window

A game is an `ArcadeGame` (`alloengine.play`) moved on by `update`, 120 times a second. Its
`GameSpec` says how it's made, drawn and played, and `alone` makes an app of that, with its
records kept:

```python
from alloengine.alone import GameSpec, alone
from alloengine.play import ArcadeGame


class Tiny(ArcadeGame):
    width, height = 20, 15

    def update(self):
        self.score += 1


SPEC = GameSpec(
    "tiny", "Tiny", lambda seed, variant, player: Tiny(seed), lambda sketch, game: None
)
```

Then `run(alone(SPEC, LIGHT, DARK))`, with `run` from `alloengine.qt` and the game's two
`Palette`s. `<KEY>_HOME` in the environment puts the save elsewhere, to try the game.

Slime Invaders is a whole game made of nothing else.

A solitaire needs less: `card_spec("yukon", "Yukon", make)`, from `alloengine.cards`, is the spec
of a `cardkit.game.SolitaireGame`, all but its name and how to play.
`trick_spec` is the same for a `cardkit.trickgame.TrickGame`, a match by tricks against machines
(`task table:500` plays one). `alloengine.defence.defence_spec` is the same for a tower defence, a
`defensekit.playing.DefenceGame` (`task table:defence` plays one), and `alloengine.bricks.brick_spec`
is the same for a game of bricks, a `ballkit.bricks.BrickGame` (`task table:bricks` plays one).
`alloengine.pinball.pinball_spec` is the same for a `ballkit.pinball.PinballGame`
(`task table:pinball` plays one), and `alloengine.trek.trek_spec` for a line on squares, a
`trekkit.filing.FileGame` (`task table:trek` plays one).

### What it keeps between games

`alone` keeps the records and the last variant by itself. For more, a `Progression` says what's
counted as each game finishes, which of those raises the player's level, and what that opens:

```python
from alloengine.progress import Most, PerVariant, Pick, Progression, Unlock, Unlocks
from arcadekit.growth import Levels

WON = PerVariant("won", lambda game: game.won)
DEEPEST = Most("deepest", lambda game: game.score)
HAT = Pick("hat", Unlocks("hat", (Unlock("cap", "Cap"), Unlock("crown", "Crown", level=3))))
PROGRESSION = Progression(
    (WON, DEEPEST),
    xp=WON,
    levels=Levels(step=1, top=12),
    picks=(HAT,),
    player=lambda keeper: keeper.progress.level,
    who="Digger",
    unit="wins",
)
```

Given to `alone(..., progression=PROGRESSION)`, it's all of the save, its checking, the level by the
title and the records. `Total` adds up and `Kinds` counts by kind. What it says after a game, and
the lines of its records, can be the game's own (`says`, `lines`), and `also` is for fields only
the game understands. `player` is who plays, as the game's `make` is given them.

## Its design document

Every game's design document keeps one pattern: what it is, the world, how it plays, what's in
it, what it's made of, how it looks and sounds, what was decided, where it stands, what's next.

```
python -m alloengine.design mygame
```

writes `docs/design.md`. The controls, every element by its role, and the kits used are read from
the game, between marks. The rest asks for the maker's own words, and those are never touched.

* Run it again after a change. `--check`, among the game's checks, fails if it's out of date.
* `--page design.html` also makes a web page of it, in the game's colours
  (`alloengine[design]`).
* What a class says is its docstring's first paragraph, so a good one is worth writing.
* It imports the whole game, and sees what's at the top of its modules: an action or a piece made
  inside a function isn't listed.

## Recording how it plays

Proves a change in a game's code changed nothing in play. The game keeps its scenes in
`tools/scenes.py`, each a function that plays from fixed seeds and yields what's going on:

```
from alloengine.recording import Look

def fight():
    game = Tiny(seed=1)
    for step in range(10 * 120):
        game.step()
        yield f"{game.score} {game.hero.position}"
        yield Look(repr(drawn(game)))  # what was asked of a sketch that notes it

SCENES = {"a fight": fight}
```

Then, from the game's folder, before the change and after it:

```
python -m alloengine.recording
python -m alloengine.recording check
```

It says which scenes differ, from what second, and whether in the play or only in the look. The
recording is kept in `.record/`, which isn't committed: it's only good on the computer that made
it.

## Not in it

What only some games need stays in its own kit, used beside the engine: dungeon floors and paths
(`arcadekit`), sprites (`sketchkit`), title menus (`menukit`), settings (`settingskit`), sound
(`soundkit`), cards (`cardkit`: whole solitaires, described), tower defence (`defensekit`) and a ball kept in
play (`ballkit`). Numbers with limits aren't a role: a second game hasn't needed them yet.

## Menus round a card game

`Titles` makes a game's menus from its name, how it's played and what there is to play: Continue
for a game left partway (asking before it's replaced), how to play, the records and the settings.
`carried` keeps every move, so a match closed partway goes on from the same card:

```python
from alloengine.alone import alone
from alloengine.cards import carried, trick_spec
from alloengine.progress import Progression
from alloengine.screen import Palette
from alloengine.titles import SETTINGS, Titles, Topic
from cardkit.five_hundred import FIVE_HUNDRED, HELP
from cardkit.trickgame import TrickGame

DARK, LIGHT = (Palette(name, *["#112233"] * 19) for name in ("dark", "light"))
SPEC = trick_spec(
    "five",
    "Five",
    carried(lambda seed, _table, _player: TrickGame(seed, FIVE_HUNDRED)),
    goes_back=True,
)
KEPT = Progression(player=lambda keeper: keeper, carries_on=True, also=SETTINGS)
MENUS = Titles("Five", [Topic(*topic) for topic in HELP], noun="match")
FIVE = MENUS.round(alone(SPEC, LIGHT, DARK, progression=KEPT))
assert FIVE.full_window
```

A game given levels later says what its older saves count as: `Progression(renamed={"": "hard"})`.
