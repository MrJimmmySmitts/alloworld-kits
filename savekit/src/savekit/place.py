"""Where an app's save is kept on each platform (no dependencies).

In order: a folder an environment variable of the app's own names (for trying
it out with a throwaway save), the phone's app storage (Flet's
``FLET_APP_STORAGE_DATA``), ``%APPDATA%/<windows>`` on Windows, or
``$XDG_DATA_HOME/<other>`` (by default ``~/.local/share/<other>``) elsewhere.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path

PHONE_STORAGE = "FLET_APP_STORAGE_DATA"


def save_dir(
    home: str,
    windows: str,
    other: str,
    environ: Mapping[str, str] | None = None,
    platform: str = sys.platform,
) -> Path:
    """Return the folder an app's save is kept in on this device.

    ``home`` is the app's own variable (such as ``THEFORGE_HOME``); ``windows``
    and ``other`` are its folder's names on Windows (``TheForge``) and elsewhere
    (``theforge``). ``environ`` and ``platform`` default to this device's.
    """
    environ = os.environ if environ is None else environ
    for name in (home, PHONE_STORAGE):
        if environ.get(name):
            return Path(environ[name])
    if platform == "win32" and environ.get("APPDATA"):
        return Path(environ["APPDATA"]) / windows
    data = environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / other
