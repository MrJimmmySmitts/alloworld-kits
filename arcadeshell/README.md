# arcadeshell

Runs an `arcadekit` game on screen, the same way in every app: the clock, pausing,
keys, clicks and touches, the notes over the play, the score bar, the records,
variants (such as difficulties) and prizes. The desktop gets a Qt page; the phone a
Flet screen. The game's rules come from `arcadekit` and its drawing from `sketchkit`.

- `arcadeshell.spec`: `GameSpec`, one game as any screen shows it: `make(seed, variant,
  player)`, `draw(sketch, game)`, its keys (named as the keyboard labels them, such as
  `"Left"` or `"Slash"`), the mouse (`follows_mouse`, and `mouse_button`, a control
  held with the main button: aim and fire; `hides_cursor` for a game that draws its
  own), `live_keys` (the player's bindings, asked at each key), its touch controls (`taps`, `slides`,
  `pad`, `sticks` for twin-stick play, `halves`, `buttons`, `zooms`...), its notes,
  variants and `modes` (the variant picked is the two joined, `"vault.zen"`, with
  `join_variant` and `split_variant`; a mode keyed `""` is the variant alone, so a
  game's records from before it had modes carry on as that mode's), counter, a
  figure of its own (`status`, such as lives left) and prizes.
- **Dragging.** A game with `drags` has its things (cards, pieces) picked up and put down
  by the mouse or a finger: a press that moves calls the game's `grabbed`, `aimed` as it
  goes and `dropped` (or `lost`, if play pauses midway); one that doesn't is a click or tap.
- **The map.** A game that `zooms` with an `overview` gets a Map button (M on the
  keyboard): the whole game in place of the play, the part in view outlined. A tap
  or click there centres the view on it and goes back to play; Back (Esc) goes back
  without moving. The clock runs on.
- **Far out.** A game that `zooms` may say how it's drawn while it's zoomed out too
  far to touch (`distant`): plainer, without the numbers and details a player can't
  point at yet. Below a finger's size on the phone, or the mouse's on the desktop, the
  screens draw it that way, and redraw as it crosses back.
- `arcadeshell.play`: `Play`, one game being played, with no toolkit: its clock
  (fixed steps from real time), pausing, notes, and the player's input in pixels. A
  spec's `pause_key` pauses on the desktop (Space unless it says; `"Escape"` makes Esc
  pause, going back only from a game not under way, unless the app has a pause menu), and a `timed` game's pause hides
  the play unless its `pause_hides` is False.
- `arcadeshell.records`: the record to beat (`record_text`: the best on a recordkit
  `Board`), and the records as the pop-up shows them (`after_game`, `browsing`). A
  spec's `ranking` is the fastest win if it's `timed`, else the highest score.
- After a game that wins, or places in the top 10, the screen pops up the records
  (`StandingsDialog` on the desktop, `StandingsPopup` on the phone): the board just
  played on, the new game marked, any other variant's and mode's a pick away, and Play
  again.
- `arcadeshell.host`: `GameHost`, what an app gives a screen: who's playing, the
  variant last picked, the records (`records(spec, variant)`, a recordkit `Board`), and
  what to say when a game ends or earns a prize.
  The app keeps them; the shell keeps nothing.
- `arcadeshell.qt` (`arcadeshell[qt]`): `GameView`, `ScoreBar` and `GamePage` (with
  `extras` for an app's own buttons). Widgets are named for an app's stylesheet
  (see the package's docstring). Where a spec's `tap_flags` makes a tap flag on the
  phone, the mouse works as a finger: a click (either button) flags, and a click held
  for half a second is the press and hold. Without it the buttons are the mouse's own, and
  `hold_flags` makes a press and hold on the phone the second. A double click, like Enter, plays again once
  a game is over. A game that `zooms` is dragged round and zoomed with the wheel, and
  opens close enough to click. With a `look`, the view repaints only when it changes,
  so a puzzle waiting for a move costs nothing while its clock runs. More than five
  variants are a list rather than buttons.
- `arcadeshell.flet` (`arcadeshell[flet]`): `Board` (the play area, sending only what
  changed) and `GameScreen`, for a `FletHost` (a `GameHost` with a page, and its own
  controls beside the game's name). A spec's `look(game)` says what its drawing shows:
  the phone then draws the game only when that, its place or its size changes, so a
  game still between moves (a puzzle) costs nothing a frame, and a drag round a zoomed
  one only moves it until new parts come near sight. A zoomed game is drawn on `Tiles`
  (`arcadeshell.flet.tiles`), a canvas each, so a change updates only its tiles, a
  drag sends only their place, and tiles coming near sight are drawn a few a frame
  before they're seen: a drag keeps 60 frames a second on a phone. A pinch stretches
  the tiles as drawn; once it stops, the game is drawn at the new scale on a second
  set behind them, a few tiles a frame, and the two swap in one update. What a game
  draws past its edge (a rim round a board, said in the spec's `edge`) shows there too,
  out to `BLEED` pixels (a tile can't hold it, so it goes under or over them, and is sent
  again after a pinch), and stays on screen when the game fits whole. A spec's
  `says(game)` puts the game's own words in the banner (a lock that won't open, say),
  the same size on screen whatever the zoom (with `centred_notes`, in the middle of the
  play area, for news the player should see wherever they're looking), and `shut(game)` says a game won't open
  yet: the variants' list puts a lock by its name (`shut_variants`). A mark drawn after
  one over the tiles stays over it (a card's words over the card). While a game's
  clock runs, what the app made before is frozen out of Python's garbage collector,
  so a full collection doesn't stall a frame. More than four variants are a drop-down
  rather than segments.

```python
page = GamePage(host, back=go_home, back_text="‹ Home")
page.play(SPEC)
```

A game that stands alone (outside an app such as Number Go Up) needs no window or
phone code of its own: describe it with an `App` and the frames build the rest.

- `arcadeshell.app`: `App`, a game as an app of its own: its title, spec, light and
  dark themes, how to make its host (its `Keeper`, over the save), where the save is
  kept, the level shown beside the title and the records' lines. `AppHost` is a
  `GameHost` whose colours the frame can set. An `App` with a `menu` opens on that
  title menu (a menukit `Flow`, made afresh each time from the host and a `Frame`
  that says whether it's on a touch screen, how to fill the screen and which theme to
  use); quitting it with `PLAY` starts a game, and the back button (Esc, or Menu on
  the phone) goes back to it. With `full_window` (and both menus), the desktop's game fills its
  window: no title, score bar, help line or status bar, so its HUD and menus say what they
  did, and what the host says shows over the foot of the window a while.
  With a `pause_menu` (made the same way), Esc on the
  desktop pauses and opens it over the game, any time: quitting it with `RESUME`
  (or going back) carries on, `PLAY` starts a new game, `TO_MENU` goes to the title
  menu. Tab is the game's on the desktop: it never moves focus to the page's buttons.
  A game's own buttons beside the title, after the level, come from
  `desktop_extras(host, window)` (adds its widgets to `window.page.extras`) and
  `phone_extras(host, phone_host)` (returns its controls; `phone_host.screen` is the
  game screen while one's up).
- `arcadeshell.qt.app`: `GameWindow` (the page in a window, with the level, the
  records button and a light/dark switch; what's said in the status bar),
  `stylesheet()`, and `main(app)` with `--light` and `--seed N`.
- `arcadeshell.flet.app`: `PhoneHost`, `Phone`, `build()` (the theme follows the phone; the
  game pauses in the background) and `entry(app)`, Flet's entry point.

```python
APP = App(
    title="The Forge",
    name="forge",
    spec=SPEC,
    light=LIGHT,
    dark=DARK,
    make_host=Keeper,
    save_path=lambda: save_dir() / NAME,
    level_text=lambda keeper: smith_text(keeper.progress),
    record_lines=lambda keeper: rack_lines(keeper.save),
    records_label="Blades",
    records_tip="The blades you've made, and your best scores",
    size=(900, 1000),
    back_tip="Close the forge (Esc)",
)
# desktop:  sys.exit(arcadeshell.qt.app.main(APP))
# phone:    ft.run(arcadeshell.flet.app.entry(APP))
```

Install for development: `python -m pip install -e "arcadeshell[qt,flet]"`. Tests:
`python -m pytest arcadeshell/tests`.
