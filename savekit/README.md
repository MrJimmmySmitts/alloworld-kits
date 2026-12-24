# savekit

A small app's save on the device, kept safe. No dependencies.

- `place.save_dir(home, windows, other)`: where the save is kept. The app's own
  variable (such as `THEFORGE_HOME`) wins, for trying it out with a throwaway save; then
  the phone's app storage (Flet's `FLET_APP_STORAGE_DATA`); then `%APPDATA%/<windows>` on
  Windows, or `$XDG_DATA_HOME/<other>` (`~/.local/share/<other>`) elsewhere.
- `jsonfile.write(path, data)` writes JSON whole, through a temporary file, so a crash
  can't leave half of one; `jsonfile.read(path, most_bytes)` refuses a file too big, not
  JSON, nested too deeply or with too long a number; `jsonfile.load(path, parse, fresh,
  most_bytes)` reads and parses a save, and if it's damaged, puts it aside as
  `<name>.damaged` (never deleted) and returns a fresh one with why.
- `check`: whole numbers in range, short text, a choice from a list, short tables and
  lists. A wrong value raises `DamagedError`, saying what's wrong.

```python
from savekit import check, jsonfile
from savekit.check import DamagedError
from savekit.place import save_dir

path = save_dir("MYGAME_HOME", "MyGame", "mygame") / "save.json"


def parse(data: object) -> dict[str, int]:
    if not isinstance(data, dict):
        raise DamagedError("not a save")
    return check.counts(data, "best", longest=8, most=10**12)


best, why = jsonfile.load(path, parse, dict, most_bytes=64 * 1024)
jsonfile.write(path, {"best": best})
```

Install for development: `python -m pip install -e savekit`. Tests: `python -m pytest savekit/tests`.
