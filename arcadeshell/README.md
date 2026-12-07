# arcadeshell

Runs an `arcadekit` game on screen, the same way in every app: the clock, pausing,
keys, clicks and touches, the notes over the play, the score bar, the record to beat,
variants (such as difficulties) and prizes. The desktop gets a Qt page; the phone a
Flet screen. The game's rules come from `arcadekit` and its drawing from `sketchkit`.

- `arcadeshell.spec`: `GameSpec`, one game as any screen shows it: `make(seed, variant,
  player)`, `draw(sketch, game)`, its keys (named as the keyboard labels them, such as
  `"Left"` or `"Slash"`), its touch controls (`taps`, `slides`, `pad`, `halves`,
  `buttons`, `zooms`...), its notes, variants, counter and prizes.
- `arcadeshell.play`: `Play`, one game being played, with no toolkit: its clock
  (fixed steps from real time), pausing, notes, and the player's input in pixels.
- `arcadeshell.records`: `Records` (the best score, or the fastest win against the
  clock) and `clock_text`.
- `arcadeshell.host`: `GameHost`, what an app gives a screen: who's playing, the
  variant last picked, the records, and what to say when a game ends or earns a prize.
  The app keeps them; the shell keeps nothing.
- `arcadeshell.qt` (`arcadeshell[qt]`): `GameView`, `ScoreBar` and `GamePage` (with
  `extras` for an app's own buttons). Widgets are named for an app's stylesheet
  (see the package's docstring).
- `arcadeshell.flet` (`arcadeshell[flet]`): `Board` (the play area, sending only what
  changed) and `GameScreen`, for a `FletHost` (a `GameHost` with a page, and its own
  controls beside the game's name).

```python
page = GamePage(host, back=go_home, back_text="‹ Home")
page.play(SPEC)
```

Install for development: `python -m pip install -e "arcadeshell[qt,flet]"`. Tests:
`python -m pytest arcadeshell/tests`.
