# trekkit

A game played on squares, a cell at a time, by something long: a party in single file, a snake, a
caterpillar. No toolkit: it runs on arcadekit's fixed steps, so a game replays exactly, and draws through
sketchkit, so it looks the same on any screen. `task table:trek` plays one.

## A whole trek

Describe what's there, lay it out, and say how fast the party goes. Its length is its health:
running into something costs the one at the back, and a moment's grace follows to turn away in.

```python
from trekkit.ground import Field
from trekkit.pickups import Pickup
from trekkit.things import Kind, Leaves, Thing
from trekkit.trek import Party, TrekGame
from trekkit.walks import Chase

BREAD = Pickup("a", "Bread", worth=1, grows=1)
TONIC = Pickup("p", "Tonic", worth=1, seconds=8, hits=2, braces=True)
CRATE = Kind("c", "Crate", 2, leaves=Leaves(BREAD, 1 / 3))
GOBLIN = Kind("g", "Goblin", 2, worth=2, walk=Chase, every=36)


class Meadow(TrekGame):
    width, height = 20.0, 12.0
    pace = 20  # steps between moves

    def __init__(self, seed):
        field = Field([Thing(CRATE, (9, 6)), Thing(GOBLIN, (15, 3))], size=(20, 12))
        super().__init__(seed, field, start=(6, 6), length=5, party=Party(damage=2))
        field.leave((12, 6), TONIC)

    def came_to(self, cell):  # optional: what reaching a cell leads to
        ...
```

| A `Kind` of thing | Says |
| --- | --- |
| `health`, `toughness` | What it takes to break (`None`: it never does), and the least that harms it |
| `worth`, `leaves` | Points for breaking or opening it, and a pickup it may leave |
| `locked` | A key opens it; bumping it costs nothing |
| `solid=False`, with `keys` or `slows` | It's walked over: a key, or vines |
| `walk`, `every` | How it gets about, and how often |

A `Pickup` feeds (`grows`), and may do something for a while (`seconds`): hit harder (`hits`), bump
for nothing (`braces`), block bites and bumps (`blocks`), or keep creatures off (`calms`).

Creatures walk one of five ways, each a Behaviour of their own: `Wander`, `Plod`, `Patrol`,
`Forage` and `Chase`. A game's own inherits from any of them, or from `Walk`.

Where it all is, is a `Ground`: a `Field`, walled or open, an endless `World`, or a game's own.

## A trek with no edge

A `Land` is a description too: what the letters on its maps stand for, the map a party starts on, a
recipe for every area past it, and handmade landmarks found now and then. Areas are made from the
game's seed as the party comes to them, the same whichever way it comes.

```python
LAND = Land(
    size=16,
    legend=Legend((BOULDER, CRATE, GATE, CHEST, KEY, WOLF, GOBLIN), (BREAD, TONIC)),
    start=CAMP,  # sixteen strings, an S where the leader starts
    recipe=Recipe(
        Clumps(BOULDER, Amount(0, 1, most=3, least=0), extra=1),  # more, further out
        (
            Scatter(CRATE, extra=1),
            Scatter(TONIC, first=2, chance=0.2),  # from the second ring of areas
            Cast(((WOLF, 1), (GOBLIN, 3)), Amount(0, 1, every=3, least=0), extra=1),
        ),
    ),
    landmarks=(Landmark("The vault", 2, VAULT),),
)


class Expedition(WildGame):
    width, height = 24.0, 18.0
    wilds = Wilds(LAND, length=6, slowest=22, fastest=14, points=10)
```

A land checks itself when it's made, and refuses a map with a letter that stands for nothing, a
cell that's cut off, an edge that isn't open, or a chest its own keys can't open.

`game.window` is what's on screen: it follows the leader, with a little slack.

## How it looks

A `TrekLook` draws a trek until it has its own art. It chooses a shape for each thing from what it
does (a gate has a keyhole, a creature its letter, a crate a dot for each hit it takes), so a game
names only what it wants different:

```python
LOOK = TrekLook(
    {GOBLIN: As(creature, "green", "G"), BERRIES: As(berries, "purple")},
    usual((BREAD, TONIC, SHIELD)),  # words: the ring, the keys, the party, what's been had
    top=1,
    bottom=1,  # cells left above and below for them
)
SPEC = trek_spec("mytrek", "My Trek", make, LOOK.draw)  # from alloengine.trek
```

`SnakeLook` draws the classic, and `game.worn` dresses either in a player's colours. A game with
art inherits from a look and says only what's different: `one()` draws someone in the line,
`thing()` something on the ground.

## The classic

`SnakeGame(seed, Classic(columns=24, rows=16))` is the old game: walls, one thing to eat after
another, quicker as it grows, won by filling the field.

## Anything else that goes in a line

`FileGame` is what both are: a `Line` steered by the arrows, a move every `pace` steps. Say what
stops it (`stops()`) and what reaching a cell does (`reached()`).
