"""A spec's keys, named as the keyboard labels them, as Qt's keys."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from PySide6.QtCore import Qt

from arcadekit.core import Control

MOUSE_NAMES = {
    Qt.MouseButton.RightButton: "Right click",
    Qt.MouseButton.MiddleButton: "Middle click",
}
"""The mouse's other buttons, as a spec's keys may name them (as menukit's screens do)."""


def qt_key(name: str) -> Qt.Key:
    """Return Qt's key for ``name`` (such as ``"Left"`` or ``"Slash"``); ``KeyError`` if none."""
    key = getattr(Qt.Key, f"Key_{name}", None)
    if not isinstance(key, Qt.Key):
        raise KeyError(f"no key called {name!r}")
    return key


def qt_keys(keys: Mapping[str, Control]) -> dict[Qt.Key, Control]:
    """Return ``keys`` by Qt's keys (the mouse's buttons among them left out)."""
    mouse = MOUSE_NAMES.values()
    return {qt_key(name): control for name, control in keys.items() if name not in mouse}


def qt_key_set(names: Iterable[str]) -> frozenset[Qt.Key]:
    """Return Qt's keys for ``names``."""
    return frozenset(qt_key(name) for name in names)
