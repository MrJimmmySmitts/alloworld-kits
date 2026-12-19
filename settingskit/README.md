# settingskit

A game's settings: what it offers, what the player chose, and the file they're kept in.
Needs `savekit`; no toolkit.

- `options`: the kinds of setting. `Toggle` (on or off), `Choice` (one of a few names,
  going round) and `Steps` (a whole number in range, in steps, such as a volume). Each
  checks a value read from a file, steps it one way or the other (an arrow key), and
  says it in words. `KeyBind` holds the key for something the game does (`"E"`), set
  by pressing one rather than stepped.
- `sheet.Sheet`: the game's settings, in order, fixed in its code. `Sheet.from_dict`
  checks a saved set against it: a setting gone is let go, a new one takes its default,
  a wrong value makes the file damaged.
- `sheet.Settings`: what the player chose. `step`, `set` (checked), `shown`, `reset`;
  `changed` hears each key that changes.
- `store`: `load(path, sheet)` (a damaged file is put aside, the defaults used, and
  why said); `keep(path, sheet, changed)` writes the settings back after each change.

```python
from settingskit import store
from settingskit.options import Choice, Steps, Toggle
from settingskit.sheet import Sheet

SHEET = Sheet(
    "mygame",
    (
        Choice("theme", "Theme", ("Dark", "Light")),
        Toggle("full", "Full screen"),
        Steps("music", "Music", 0, 100, every=10, default=70, unit="%"),
    ),
)

settings, why = store.keep(save_dir / store.NAME, SHEET, changed=print)
settings.step("music", 1)  # 80%, written at once
```

`menukit.options.OptionsScreen` shows a sheet's settings as a screen to change them on.

Install for development: `python -m pip install -e settingskit`. Tests:
`python -m pytest settingskit/tests`.
