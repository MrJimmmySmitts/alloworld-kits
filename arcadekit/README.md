# arcadekit

A small core for 2D arcade games: no toolkit, no dependencies.

- `arcadekit.core`: `ArcadeGame` (subclass it: `update()` each fixed step, `pressed()` / `pointed()` for input), `Phase`, `Control`, `Stick` (twin-stick play: `tilt()` a stick, read `steering()` and `aiming()`, which fall back on the arrows and the mouse), the `Stepper` that turns real time into steps, and `replay()` to play a recorded game again exactly.
- `arcadekit.vector`: `Vec`.
- `arcadekit.collide`: `Ball`, `Wall`, `Box`, `Post` and `move()`, which never lets a fast ball pass through a thin wall; `boxes_of()` joins a tiled room's wall cells into a few boxes.
- `arcadekit.flipper`: a pinball `Flipper`.
- `arcadekit.effects`: `Effects`, timed effects (buffs, shields, stuns) counted in fixed steps, some with charges to use.
- `arcadekit.growth`: `Levels` and `Progress` (the experience each level takes, and where a player is), and `raise_in_turn()`, a game's stats raised one a level, in turn.

Install for development: `python -m pip install -e arcadekit`. Tests: `python -m pytest arcadekit/tests`.
