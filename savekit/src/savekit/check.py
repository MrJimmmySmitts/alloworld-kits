"""Checking a save's contents before they're used (no dependencies).

A save is read from a file anyone could have changed, so each value is checked
where it's read: its type, and that it's in range. A value that isn't right
raises :class:`DamagedError`, saying what's wrong, and the app starts afresh
(:func:`savekit.jsonfile.load`).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any


class DamagedError(ValueError):
    """A save, or a part of one, that can't be read: what's wrong with it."""


def whole(value: object, what: str, most: int) -> int:
    """Return ``value`` if it's a whole number from 0 to ``most``.

    Raises:
        DamagedError: if it isn't (``True`` and ``False`` aren't numbers here).
    """
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= most:
        raise DamagedError(f"{what} isn't a whole number from 0 to {most}")
    return value


def text(value: object, what: str, longest: int) -> str:
    """Return ``value`` if it's a string of at most ``longest`` characters.

    Raises:
        DamagedError: if it isn't.
    """
    if not isinstance(value, str) or len(value) > longest:
        raise DamagedError(f"{what} isn't text of at most {longest} characters")
    return value


def choice(value: object, what: str, allowed: Collection[str]) -> str:
    """Return ``value`` if it's one of ``allowed``.

    Raises:
        DamagedError: if it isn't.
    """
    if not isinstance(value, str) or value not in allowed:
        raise DamagedError(f"no {what} called {value!r}")
    return value


def table(data: Mapping[str, Any], name: str, longest: int) -> dict[str, Any]:
    """Return ``data[name]`` (empty if missing) if it's a table of at most ``longest`` rows.

    Raises:
        DamagedError: if it isn't a table, or is longer.
    """
    found = data.get(name, {})
    if not isinstance(found, dict) or len(found) > longest:
        raise DamagedError(f"{name} isn't a table of at most {longest} rows")
    return {str(key): value for key, value in found.items()}


def counts(data: Mapping[str, Any], name: str, longest: int, most: int) -> dict[str, int]:
    """Return ``data[name]`` as a table of whole numbers from 0 to ``most``.

    Raises:
        DamagedError: if it isn't one, or is longer than ``longest`` rows.
    """
    rows = table(data, name, longest)
    return {key: whole(value, f"{name}[{key!r}]", most) for key, value in rows.items()}


def items(data: Mapping[str, Any], name: str, longest: int) -> list[Any]:
    """Return ``data[name]`` (empty if missing) if it's a list of at most ``longest`` items.

    Raises:
        DamagedError: if it isn't a list, or is longer.
    """
    found = data.get(name, [])
    if not isinstance(found, list) or len(found) > longest:
        raise DamagedError(f"{name} isn't a list of at most {longest} items")
    return found
