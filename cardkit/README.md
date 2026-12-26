# cardkit

A card game's parts, with no toolkit: solitaires first, but no solitaire in particular. A game
describes its own.

- `cardkit.cards`: `Card(rank, suit)` (`red`, `letter`, `court`), `Suit`, and `deck()`,
  all 52. `deck(2)` is two packs, each card knowing its `pack`. A `joker()` has no suit.
- `cardkit.packs`: a `Pack` that isn't all 52, such as 500's
  `Pack(reds=down_to(4), blacks=down_to(5), jokers=1)`.
- `cardkit.dealing`: `shuffled(number)`, a deck shuffled by its number: the same number is
  the same deal on every device and version of Python, so a game can ship a list of deals
  it knows can be won. `mixed(cards, number)` shuffles any cards so, and `Shares` deals them out:
  `Shares(4, rounds=(3, 4, 3), aside=(1, 1, 1))` is 500's, ten each and a kitty of three.
- `cardkit.piles`: `Pile(cards, down)`, the first `down` cards face down. It's never
  changed but replaced (`without`, `with_cards`, `turned_up`), so undoing a move is putting
  the old piles back.
- `cardkit.runs`: `next_in_suit` (building a suit up from its ace), `alternates` (down, in
  turns of red and black) and `run_length`.
- `cardkit.fan`: `fan()`, where each card of an overlapping column starts, squeezed to fit
  its room.

- `cardkit.table`: a `Table` of piles, each at its `Spot` (its kind, and which of them), never
  changed but replaced.
- `cardkit.seeing`: a `View`, what one player sees of the table, by the game's `Secrets` (who sees
  each kind of pile). It holds their own cards, the open ones, and how many there are of the rest,
  and nothing in it leads to the table, so a machine player given one can't cheat.
  `Hands.laid()` puts dealt hands on a table for it.
- `cardkit.stages`: a hand goes through `Stage`s, each with a `turn` and the `choices()` there are
  now; the last `Choice` of one leads to the next. The whole of it is one `SeatedTurns[Stage]`.
- `cardkit.bids`: what may be bid, described: `row(7, ORDER)` is seven in each suit, a `Bid` can be
  played alone, open, or only once the bidding's reached so many tricks, and a `Ladder` is all of
  them, the lowest first.
- `cardkit.bidding`: an `Auction` up a ladder, where whoever passes is out, then the `Exchange`:
  the winner takes the kitty and puts as many cards down. 
- `cardkit.five_hundred`: Australian 500, described: `FIVE_HUNDRED` is its rules, and `HELP` how
  it's played, in topics.
- `cardkit.trumps`: `Trumps(Suit.HEARTS, bowers=True)`, which card beats which: the joker, the right
  bower, the left (a trump, whatever's printed on it), then the ace down. `Trumps()` is no trumps.
- `cardkit.tricks`: `Tricks`, a hand played for tricks: who leads, the `choices()` whoever's turn it
  is has, and how many each side has `won()`. Any player may sit it out. A `Play` is a card, and
  the suit it names, if it's a joker led with no trumps.
- `cardkit.scoring`: a `Match` of hands. `Scoring(target=500, each=10, all_won=100)` is 500's: a bid
  made or missed scores its value, the other side its tens, and only a bid made wins the match.
- `cardkit.sight`: a `Sight`, all one player knows of a stage; `imagined()` deals the rest as it
  might be, never giving anyone a suit they've shown they lack.
- `cardkit.machine`: a `Machine` plays a whole hand from its sight alone: `choose(sight, rolls)`, or
  `thinking()` to spread it over a game's steps. It imagines many deals, plays each out quickly
  (`cardkit.playout`, by the plain `cardkit.habits`; `cardkit.putting` for the kitty), and does
  what scores best. The same rolls always come to the same choice.
- `Machine.skilled(scoring, 0.4)` is one that makes mistakes: from 0, careless and shy to bid, to
  1, its best. `task skills` measures how much each step is worth. A `TrickGame` can have a
  different one in each seat (`machines={1: ..., 3: ...}`).
- `cardkit.trickgame`: a `TrickGame`, a match against machines from its `TrickRules`: bidding, the
  kitty, naming a suit for a joker, tricks and scores, hand after hand. What's on the table is
  `cardkit.trickpieces` and `cardkit.bidpanel`; its shape, `cardkit.ring` (`RING_WIDE`,
  `RING_UPRIGHT`); and one hand as a player sees it, `cardkit.handtable`.
- `cardkit.laid`: `Laid`, what any table on a screen has: cards gliding, lit, and found under a
  finger. `cardkit.tabletop` (a solitaire) and `cardkit.handtable` inherit from it.
- `cardkit.placing`: the rules on a kind of pile, each a `PileRule` (an engine `Rule`). What goes
  on: `Builds`, `Starts`, `OwnSuit`, `Takes`, `Holds`, `OneByOne`, `Closed`. What lifts: `Lifts`,
  `LiftsRun`.
- `cardkit.solitaire`: a `Solitaire`, described, and a `Round` of one being played.

```python
cards = shuffled(1234)
column = Pile(tuple(cards[:3]), down=2)
moved = column.last(1)
column = column.without(1).turned_up()
```

- `cardkit.layout`: `seated()` puts the piles of a table where rows of words say, in any box, so
  the same rows do for a wide screen and an upright one; each kind lies `Stacked`, `Fanned` or
  `Side` by side.
- `cardkit.tabletop`: a `Tabletop`, a round as it's seen and handled: cards that glide, light
  up, and are picked up, carried and put down.
- `cardkit.look`, `cardkit.pieces`: `Cards`, a piece that draws a tabletop, in a `CardLook`
  (plain cards, until a game draws its own).

## A solitaire

Say what the piles are and what goes on each, and how it's dealt. The rest is worked out: the
deal by its number, what may move where, every move there is, undo, and whether it's won.

```python
FREECELL = Solitaire(
    kinds=(
        Kind("cell", 4, rules=(Holds(1), Lifts(1))),
        Kind(
            "home",
            4,
            home=True,
            rules=(Takes(1), OwnSuit(tuple(Suit)), Builds(next_in_suit), Starts(ACE), Lifts(1)),
        ),
        Kind("column", 8, rules=(Builds(alternates), OneByOne(), LiftsRun(alternates))),
    ),
    dealt=Dealt("column", up=(7,) * 4 + (6,) * 4, across=True),
)
game = Round(FREECELL, FREECELL.deal(1234))
game.do(Move(Spot("column", 0), 1, Spot("cell", 0)))  # True: it went
game.undo()
FREECELL.moves(game.now)  # every move there is
```

A `Stock(draw=3)` turns cards onto the waste, with `game.do(TURN)`. A game with a rule of its own
adds a `PileRule` with one method.

On the screen, it's a `Tabletop`, and `Cards` draws it for a game with a `top` and a `look`:

```python
layout = seated(
    ("cell " * 4 + "home " * 4, "column " * 8),
    Box(2, 2, 96, 130),
    lies={"column": Fanned(up=0.3, down=0.14)},
)
top = Tabletop(game, layout)
top.pick_up(Vec(6, 110)) or top.do(Move(Spot("column", 0), 1, Spot("cell", 0)))
top.step()  # once a step: glides land, lights fade
```

The game hands it the player's drags (`pick_up`, `carry`, `put_down`, `let_go`).

A `Guided` tabletop knows how to play, too: `tap()` sends a card where it's best, `ask()` lights a
hint, `stuck` says there's nothing left to do, and `finish()` takes the rest home once that's only
tidying up. What makes a move worth making is described as well, as `Tip`s:

```python
advised = Guided(game, layout, Advice((*USUAL, *CELLS)))  # (without cells, Guided(game, layout))
advised.ask()
```

A hint is a useful move, not a promise that it wins.

For deals that can all be won, list them before the game's released (`module:NAME` is where the
`Solitaire` is) and have a seed pick one, `Proven.shipped("mygame.data", "freecell.txt").pick(seed)`:

    python -m cardkit.prove mygame.games:FREECELL src/mygame/data/freecell.txt

Each is listed only once its solution has been played through the game's own rules, and `--check`
tries a spread of them again after a rule changes. Nothing's written for a new solitaire: the
solver (`cardkit.solving`) goes by its description.

## A whole game

`cardkit.game` puts all of that together. A `Setup` is one solitaire ready to play (its rules, its
rows of seats, its deals, its advice), and a `SolitaireGame` a deal of it: taps, drags, keys,
Undo, Hint, Restart, Finish, the clock and winning.

```python
SETUP = Setup(
    FREECELL,
    ("cell " * 4 + "home " * 4, "column " * 8),
    partial(Proven.shipped, "mygame.data", "freecell.txt"),
    Advice((*USUAL, *CELLS)),
)
game = SolitaireGame(seed, SETUP, MyLook(), frame=UPRIGHT)
game.draw(sketch)
```

- `cardkit.frame`: a `Frame`, the table's shape: `WIDE` for a computer, `UPRIGHT` for a phone.
- `cardkit.helping`: the buttons every solitaire has, Hint turning into Finish.
- `solitaire.homes()`: the four homes nearly every solitaire has.

A game with more on its table inherits from it and adds to `buttons()` or `pieces()`.
`alloengine.cards.card_spec` shows it in arcadeshell's screens. The Fortune Teller is one, and
`task table` plays another, made of nothing else.

Not here yet: a stock dealt over the columns, or a finished run going home by itself (Spider).

To let the player drag cards, set `drags` on the game's `arcadeshell` spec.

Install for development: `python -m pip install -e cardkit`. Tests:
`python -m pytest cardkit/tests`.
