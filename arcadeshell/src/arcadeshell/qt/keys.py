"""A spec's keys, named as the keyboard labels them, as Qt's keys."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from PySide6.QtCore import Qt

from arcadekit.core import Control


def qt_key(name: str) -> Qt.Key:
    """Return Qt's key for ``name`` (such as ``"Left"`` or ``"Slash"``); ``KeyError`` if none."""
    key = getattr(Qt.Key, f"Key_{name}", None)
    if not isinstance(key, Qt.Key):
        raise KeyError(f"no key called {name!r}")
    return key


def qt_keys(keys: Mapping[str, Control]) -> dict[Qt.Key, Control]:
    """Return ``keys`` by Qt's keys."""
    return {qt_key(name): control for name, control in keys.items()}


def qt_key_set(names: Iterable[str]) -> frozenset[Qt.Key]:
    """Return Qt's keys for ``names``."""
    return frozenset(qt_key(name) for name in names)
