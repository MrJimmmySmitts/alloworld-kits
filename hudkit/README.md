# hudkit

What's on a game's screen, apart from the world it's drawn over. No toolkit: it
draws on any `sketchkit` sketch, so it works with Qt and Flet. Needs `arcadekit` (for `Element`, the root of everything in a game)
and `sketchkit`.

Everything on the screen is a piece, as on a web page, and a page is a piece that holds pieces:

- `hudkit.pieces`: a `Piece(key, place, draw, shown)`, made from a function or a class of its
  own, which can answer a press (`press`) or let the pointer through (`takes`). A `Page` draws
  the pieces that show, each in its box, and hands a press to the one it landed on: what's seen
  and what can be pressed are the same.

- `hudkit.buttons`: `Button(key, place, words, does, live=...)`, bright when it's what to do next
  and dimmed when it can do nothing; one whose words change is a class of its own.
- `hudkit.showing`: pieces only looked at, which let the pointer through: `Words`, a `Bar` filled
  by how much there is of something, and `Dots`, one for each (lives, spare balls). Each asks the
  game what to show.
- `hudkit.choosing`: `Chooser`, a button that turns to the next thing the player has opened, from
  arcadekit's `Unlocks` (card backs, hats), or says at what level the next opens.
- `hudkit.carrying`: `Carried`, what's being dragged and where it's held, and `landing()`, which
  place it's dropped on: the one it covers most that takes it.

A game's screen has a fixed size, in units of its own, and two layers that know nothing of
each other:

- `hudkit.place`: `Screen(width, height)`, and `Place(anchor, width, height, across, down)`,
  held to a corner, an edge or the middle, so a screen of another size moves it.
  `screen.put(place)` is its `Box`; `Place.fixed(box)` is always there.
  A `Box` splits evenly `across()` and `down()`, for a bar of buttons.
- `hudkit.hud`: `Hud`, the page over the play: it draws its pieces on a `Screen` and says which
  one the pointer is on (`at`).
- `hudkit.view`: `View(port, corner, scale)`, the part of the world on the screen.
  `view.through(sketch)` is a sketch in the world's units; `view.to_world(point)` is where
  in the world the pointer is.

```python
SCREEN = Screen(16, 11)
HUD: Hud[MyGame] = Hud(
    (
        Piece("health", Place(Anchor.TOP_LEFT, 6, 0.4, 1, 0.3), draw_health),
        Piece("boss", Place(Anchor.BOTTOM, 8, 0.3, 0, 0.25), draw_boss, shown=has_boss),
    )
)


def draw(sketch, game):
    draw_world(game.view.through(sketch), game)
    HUD.draw(sketch, SCREEN, game)
```

With `arcadeshell`, make the game's `width` and `height` the screen's: the pointer then
comes in the screen's units, for the HUD as it is and for the world through the view.

What a piece looks like is the game's own; `sketchkit.hud` has gauges, pips, prompts and
panels to draw in its box (`box.area`, `box.sides`).

A view doesn't clip: a world bigger than its port must draw only what `seen()` says.

Install for development: `python -m pip install -e hudkit`. Tests:
`python -m pytest hudkit/tests`.
