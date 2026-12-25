# menukit

The screens around play: a title menu, a loading screen that takes as long as it's told,
a settings screen. Drawn through `sketchkit` in a stage of the game's own units (1600 by
900 by default), so they fit any window; no toolkit in the core. Needs `arcadekit`, `hudkit`,
`sketchkit` and `settingskit`; `menukit[qt]` for the window.

- `screen`: a `Screen` draws on a `Stage` and answers the clock, keys (by their names:
  `"Up"`, `"Enter"`, `"Escape"`, `"W"`) and the pointer with a move: `Push(screen)`,
  `Swap(screen)`, `Back()` or `Quit(status)`.
  It draws its `layout(stage)`, a hudkit `Page` of pieces.
- `pieces`: what the screens are made of: a `Heading`, `Words`, and `Control`s (a menu's
  `Button`, a setting's `Row`), which a `Controls` screen gives the focus and presses.
- `flow.Flow`: the screens, one over another, from the first; it makes their moves.
  `Back` from the last one quits.
- **The safety net** (`flow`, `faults`, `recovery`): every call into a screen is guarded.
  A failure nobody planned becomes a `Fault` (where, which screen, what, the traceback),
  goes to the flow's `faulted` (a `FaultLog` appends it to `crashes.log`, kept short, and
  never raises), and a recovery screen takes the failed one's place (`recovery()`, or the
  game's own `recover`). Too many faults at once, or a recovery screen that fails too, and
  the flow quits cleanly with status 70. `Flow.report` takes errors from outside any screen.
- **Sane input**: ticks are 0 to 0.25 seconds (never negative or infinite); at most 24 keys
  and clicks reach a screen between ticks (the rest counted in `Flow.dropped`); points off
  in infinity and odd key names are ignored; at most 64 screens stack up. A `Reset(screen)`
  move clears every screen away (a checkpoint).
- `menu.Menu`: a title over a column of `Item` buttons. Arrows or W and S move, Enter or
  Space presses, the pointer focuses and clicks; Escape makes its `leave` move.
- `loading.Loading`: words (`Line`) over a bar, black behind, for `seconds`; then the move
  `then()` gives. Its `pace` is `steady` or `fitful(seed)`, which stalls and lurches.
- `reading.Reading`: a title over lines of words (records, things collected) and Back;
  the lines shrink together to fit.
- `options.OptionsScreen`: a `settingskit` sheet's settings as rows (arrows or clicks
  step them), then a game's `extra` buttons, then Back. A game can stretch a setting by
  overriding `step(key, by)` (every change goes through it, and it may answer with a
  move) and `shown(key)` (every value drawn comes from it). A `KeyBind` row listens
  on Enter or a click and takes the next key (Escape leaves it; `reserved` keys aren't
  taken); a key bound elsewhere swaps, so no key does two things. Rows too many for the
  stage are made less tall, so all of them fit.
- `look`: the headings and buttons they draw, in the theme's colours.
- `qt.view.FlowView`, `qt.window.FlowWindow` and `qt.window.run`: a flow in a Qt widget,
  ticked about 60 times a second, as a game's whole window. `run` also sends errors Qt and
  threads would only print to the flow (`qt.faults`).

```python
from menukit.flow import Flow
from menukit.loading import Line, Loading, fitful
from menukit.menu import Item, Menu
from menukit.screen import Quit, Swap
from menukit.qt.window import FlowWindow, run

title = Menu("My Game", (Item("Play", start), Item("Quit", Quit)), leave=Quit())
flow = Flow(
    Loading((Line("Loading", 80, bold=True),), 3.0, lambda: Swap(title), pace=fitful(seed=1))
)
raise SystemExit(run("My Game", lambda: FlowWindow("My Game", flow, DARK)))
```

- **On a phone held upright**, a flow that `turns` (`Flow(..., turns=True)`) has a stage of the
  phone's own shape, 760 units wide (`Stage.shaped`), so words and buttons are big enough to read
  and touch. Words too long for a line go on to another (`look.wrapped`, `look.set_heading`), and
  a `Reading` too long for a page has a **Next page** button. On its side, the stage is the wide
  one. A look or a screen of a game's own should take its sizes from `menu.button_size(stage)`.
- `flet.view.FlowView`: the same on a Flet canvas, for the phone. Its clock runs on the
  page's event loop; taps, the hovering pointer and keys reach the flow, and only what
  changed is sent (sketchkit's shape cache). The screens need no change.

Install for development: `python -m pip install -e menukit[qt,flet]`. Tests:
`python -m pytest menukit/tests`.

## A menu that changes

`LiveMenu(title, make, words)` asks `make` for its buttons each time it's shown, for a menu whose
buttons depend on what's kept: a Continue while there's a game to go back to, a theme by name.
