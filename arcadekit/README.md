# arcadekit

A small core for 2D arcade games: no toolkit, no dependencies.

- `arcadekit.core`: `ArcadeGame` (subclass it: `update()` each fixed step, `pressed()` / `pointed()` for input), `Phase`, `Control`, `Stick` (twin-stick play: `tilt()` a stick, read `steering()` and `aiming()`, which fall back on the arrows and the mouse), the `Stepper` that turns real time into steps, and `replay()` to play a recorded game again exactly.
- `arcadekit.vector`: `Vec`.
- `arcadekit.collide`: `Ball`, `Wall`, `Box`, `Post` and `move()`, which never lets a fast ball pass through a thin wall; `boxes_of()` joins a tiled room's wall cells into a few boxes.
- `arcadekit.flipper`: a pinball `Flipper`.
- `arcadekit.effects`: `Effects`, timed effects (buffs, shields, stuns) counted in fixed steps, some with charges to use.
- `arcadekit.combat`: `Fighter` (a ball with health, a team and timed effects), `hurt()` (damage and knockback, then a moment guarded or stunned), `heal()`, `moved()` (its own way plus the push, through walls) and `Arc`, a melee swing that strikes each fighter in it once. `core.steps()` and `core.per_step()` turn seconds and speeds into steps.
- `arcadekit.projectiles`: shots for players and enemies alike. A `Weapon` fires a `Launcher`'s shots (speed, damage, knock, range, pierce, a spread of several, the wait between) once `pay` pays its cost: an `Ammo` pool, the shooter's own health, or nothing (`free`). `advance()` flies them all a step, stops them at walls and the end of their range, and lands them on other teams, returning each hit.
- `arcadekit.paths`: a `Grid` of cells, some blocked: `distances()` from a goal (breadth-first, kept while the grid lasts), `towards()` and `away()` a step, `path()`, and `sees()`, a line of sight. Steps never cut a wall's corner.
- `arcadekit.behaviours`: how enemies move. Each behaviour's `aim(here, world)` says where to head for this step, round the walls, and `velocity()` turns that into a step at the enemy's speed, so they suit grid games and free-moving ones alike: `Wander` (with rests), `Pace` (turning back, or right to follow the walls), `Patrol` (a route, looped or back and forth), `Chase`, `Flee`, and `Hunter`, which goes about an idle behaviour until its `Senses` notice the target (by range and sight), chases it (keeping its distance if told to), then searches where it was last seen.
- `arcadekit.floors`: a `Floor` of rooms joined by doors: `Floor.line()` lays them in a row, and `Floor.grown()` grows a branching floor at random from the start, the farthest dead end the boss's and the next the treasure's. A `Crawl` is the way through it: the room it's in, the rooms seen and cleared, and the doors, shut until a room is cleared; `go()` through one. `doorways()` puts a room's doors in the middle of its walls, `arrival()` is where someone coming through stands, and `through()` says which door a position is in.
- `arcadekit.growth`: `Levels` and `Progress` (the experience each level takes, and where a player is), and `raise_in_turn()`, a game's stats raised one a level, in turn.

Install for development: `python -m pip install -e arcadekit`. Tests: `python -m pytest arcadekit/tests`.
