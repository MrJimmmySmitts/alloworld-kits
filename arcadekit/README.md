# arcadekit

A small core for 2D arcade games: no toolkit, no dependencies.

- `arcadekit.core`: `ArcadeGame` (subclass it: `update()` each fixed step, `pressed()` / `pointed()` for input), `Phase`, `Control`, `Stick` (twin-stick play: `tilt()` a stick, read `steering()` and `aiming()`, which fall back on the arrows and the mouse), the `Stepper` that turns real time into steps, and `replay()` to play a recorded game again exactly.
- `arcadekit.vector`: `Vec`.
- `arcadekit.collide`: `Ball`, `Wall`, `Box`, `Post` and `move()`, which never lets a fast ball pass through a thin wall; `boxes_of()` joins a tiled room's wall cells into a few boxes.
- `arcadekit.flipper`: a pinball `Flipper`.
- `arcadekit.effects`: `Effects`, timed effects (buffs, shields, stuns) counted in fixed steps, some with charges to use.
- `arcadekit.combat`: `Fighter` (a ball with health, a team and timed effects), `hurt()` (damage and knockback, then a moment guarded or stunned), `heal()`, `moved()` (its own way plus the push, through walls) and `Arc`, a melee swing that strikes each fighter in it once. `core.steps()` and `core.per_step()` turn seconds and speeds into steps.
- `arcadekit.projectiles`: shots for players and enemies alike. A `Weapon` fires a `Launcher`'s shots (speed, damage, knock, range, pierce, a spread of several, the wait between) once `pay` pays its cost: an `Ammo` pool, the shooter's own health, or nothing (`free`). `advance()` flies them all a step, stops them at walls and the end of their range, and lands them on other teams, returning each hit.
- `arcadekit.growth`: `Levels` and `Progress` (the experience each level takes, and where a player is), and `raise_in_turn()`, a game's stats raised one a level, in turn.

Install for development: `python -m pip install -e arcadekit`. Tests: `python -m pytest arcadekit/tests`.
