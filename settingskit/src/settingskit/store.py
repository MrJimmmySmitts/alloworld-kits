"""Settings in a file of their own, through savekit: written whole, read with care.

:func:`load` reads them (a damaged file is put aside and the defaults used, saying why);
:func:`keep` makes them write themselves each time one changes.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from savekit import jsonfile
from settingskit.sheet import Settings, Sheet

NAME = "settings.json"
"""A settings file's usual name, beside the game's save."""
MOST_BYTES = 16 * 1024


def load(path: Path, sheet: Sheet) -> tuple[Settings, str]:
    """Return the settings at ``path`` and ``""``; or the defaults and why the file was set aside.

    No file yet is no problem: the defaults, and ``""``.
    """
    settings, why = jsonfile.load(path, sheet.from_dict, sheet.defaults, MOST_BYTES)
    return settings, (f"The settings were damaged ({why}), so they start afresh." if why else "")


def store(path: Path, settings: Settings) -> None:
    """Write ``settings`` to ``path`` whole."""
    jsonfile.write(path, settings.to_dict())


def keep(
    path: Path, sheet: Sheet, changed: Callable[[str], None] = lambda _key: None
) -> tuple[Settings, str]:
    """Return the settings at ``path`` (as :func:`load`), written back after every change.

    ``changed`` hears each key that changed, once it's written.
    """
    settings, why = load(path, sheet)

    def written(key: str) -> None:
        store(path, settings)
        changed(key)

    settings.changed = written
    return settings, why
