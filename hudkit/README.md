# hudkit

A game's HUD as a thing of its own, apart from the world it's drawn over. No toolkit: it
draws on any `sketchkit` sketch, so it works with Qt and Flet.

A game's screen has a fixed size, in units of its own, and two layers that know nothing of
each other:

- `hudkit.place`: `Screen(width, height)`, and `Place(anchor, width, height, across, down)`,
  held to a corner, an edge or the middle, so a screen of another size moves it.
  `screen.put(place)` is its `Box`.
- `hudkit.hud`: `Hud` of `Piece(key, place, draw, shown)`s: draws those that show, each in
  its box, and says which one the pointer is on (`at`).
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
