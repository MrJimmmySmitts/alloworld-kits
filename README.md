# alloworld-kits

Libraries shared by AlloWorld's apps (Number Go Up, The Forge, the Greenhouse, and what
comes next).
Each is its own installable package in its own folder, with its own `pyproject.toml`,
README and tests, and none imports any app.

| Library | What it is | Needs |
| --- | --- | --- |
| [`arcadekit`](arcadekit) | A 2D arcade game core: fixed steps, seeded replays, vectors, collisions, the pinball flipper, timed effects, things that build up, turns that can be taken back, levels from experience and stats that grow with them | nothing |
| [`sketchkit`](sketchkit) | Drawing in a game's own units (`Sketch`, `Fit`, `Palette`, `Camera`), sprites and animations from sprite sheets, with Qt and Flet back ends | nothing; `[qt]` or `[flet]` for a back end |
| [`arcadeshell`](arcadeshell) | A game on screen: its clock, pausing, keys and touches, score bar, variants (in groups, if they're of different kinds), a button for each thing the player carries, a pick of upgrades over the play, the records popped up after a win or a place in the top 10, and a spotlight tour of a window or a game (`tour`), for Qt and Flet; the app keeps the records. A game that stands alone gets its whole window and phone app from an `App` | `arcadekit`, `sketchkit`, `recordkit`, `menukit`; `[qt]` or `[flet]` for a back end |
| [`sealbox`](sealbox) | Encryption in an app's own `Format`: a data key sealed under a password and a recovery code; offline licence keys (Ed25519); secrets kept by the OS for "Remember me" (DPAPI, Secret Service, Keychain) | `cryptography` (`keyring` on Linux and macOS, optional) |
| [`savekit`](savekit) | A small app's save on the device: where it's kept on each platform, written whole, checked when read, put aside if damaged | nothing |
| [`recordkit`](recordkit) | A game's records: a top 10 for each board (a size, a mode), by fastest win or highest score, kept in a save and checked when read; notes toward leaderboards | `savekit` |
| [`settingskit`](settingskit) | A game's settings: switches, choices and stepped numbers, each checked, kept in a file beside the save and written as they change | `savekit` |
| [`menukit`](menukit) | The screens around play: title menus, loading screens that take as long as they're told, and a settings screen over `settingskit`, drawn through `sketchkit`; a window for them with Qt, and a canvas on the phone with Flet | `arcadekit`, `hudkit`, `sketchkit`, `settingskit`; `[qt]` or `[flet]` for a back end |
| [`defensekit`](defensekit) | A tower defence's rules: a road through points, foes in layers that walk it (slowed, stunned, struck down a rank at a time), waves sent in step by step, aiming (first, last, strong, close, and a bolt that leaps), upgrade paths with only one taken far, where a tower may stand, and the battle itself: towers written as descriptions, what they do (shooting, pulses, leaping bolts, traps), and a sweep of the whole road, and a whole game from a description: waves, coin, lives, winning and losing | `arcadekit` |
| [`ballkit`](ballkit) | A game of a ball kept in play (a breakout, a pinball table): whole games of bricks and of pinball from a description; serving it, how it flies (gravity, a top speed, off flippers), what speeds it up, the angles it's sent at, what it strikes, and losing it; a wall of blocks to break, from a map or made up by chance, some of them spreading; and how it all looks, in colours worn | `arcadekit`, `sketchkit`, `hudkit` |
| [`trekkit`](trekkit) | A game played on squares, a cell at a time: a party in single file whose length is its health, steered with queued turns, that bumps, bashes, opens, eats and is bitten its way through things, pickups and creatures, each described; across a field, or an endless land made from the seed, with landmarks and a view that follows; the classic snake; and how it all looks, in plain shapes chosen from what each thing does, until it has its own art | `arcadekit`, `hudkit`, `sketchkit` |
| [`cardkit`](cardkit) | A card game's parts: cards and suits, a deck dealt the same from the same number, piles with some cards face down, runs, fanning a column to fit, and a whole solitaire described by the rules on its piles (its deal, moves, undo and ending worked out from that), laid out, drawn, dragged and gliding on a wide or an upright screen, with hints and a solver that lists the deals that can be won | `arcadekit`, `hudkit`, `sketchkit` |
| [`hudkit`](hudkit) | What's on a game's screen: pieces, pages of them (a HUD, a menu), buttons, words, bars and rows of dots, things dragged and dropped, all held to its edges and corners, and the world seen through a view that can move and scale | `arcadekit`, `sketchkit` |
| [`alloengine`](alloengine) | **AlloEngine**: the kits above brought together as an engine, by the roles a game's parts play (entity, behaviour, action, effect, piece), with a guide to each; a game's records kept and its window opened with nothing written for it; its design document kept in a set pattern, half of it read from its code; and how it plays recorded, to prove a change changed nothing | `arcadekit`, `sketchkit`, `hudkit`, `arcadeshell`, `recordkit`, `savekit`; `[qt]` for the window, `[design]` for the document as a page |
| [`glitchkit`](glitchkit) | Breaks a game stages on purpose: fixed-size numbers that wrap round and say they overflowed, a player's typed number read safely, and a meter for button spam | none |
| [`soundkit`](soundkit) | Sound effects: notes made into WAV files, a volume for players without one, a player for the desktop and (`[flet]`) the phone | nothing; `[flet]` for the phone |

They came from Number Go Up's `libs/` folder (2026-12-08), with their history.

## Using one in an app

Pin a release by its tag and the library's folder:

```
arcadekit @ git+https://github.com/MrJimmmySmitts/alloworld-kits@v0.10.2#subdirectory=arcadekit
sketchkit[qt] @ git+https://github.com/MrJimmmySmitts/alloworld-kits@v0.10.2#subdirectory=sketchkit
```

A library that needs another of these names it plainly (`arcadeshell` needs
`arcadekit`): pin every one you use, from the same tag, so pip takes them from here.

While working on a library and an app together, install the library editable from
a copy of this repository beside the app's (`python -m pip install -e ../alloworld-kits/arcadekit`),
so a change takes effect in the app at once.

## Working here

The tasks are in `Taskfile.yml` ([taskfile.dev](https://taskfile.dev)):

| When | Task |
| --- | --- |
| Once, and after the requirements change | `task setup` |
| While working | `task fix`, `task test` |
| Before every commit | `task check` (lint, types, dependencies, bandit, tests) |
| Packaging | `task test:packages` (each wheel alone in a new virtual environment) |
| Adding or upgrading a package | `task cves` (known vulnerabilities; CI looks on Mondays) |

AGENTS.md says how the work is done. A release bumps each changed library's
version in its `pyproject.toml`, then tags the repository (`v0.2.0`); apps move
their pins to the new tag.

Licence: proprietary, © 2026 AlloWorld, all rights reserved (see LICENSE).
