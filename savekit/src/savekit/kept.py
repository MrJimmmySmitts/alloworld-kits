"""A save described by what it holds: a :class:`Kept` (no dependencies).

``Kept(path, (XP, BACK))`` reads the save at ``path``, checking each field, or starts one afresh.
``save[XP]`` is a value by its :class:`~savekit.fields.Field` (so its type is known), and
:meth:`Kept.store` writes them all.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, TypeVar

from savekit import jsonfile
from savekit.check import DamagedError
from savekit.fields import Field

T = TypeVar("T")

VERSION = "version"
MOST_BYTES = 256 * 1024


class Kept:
    """The save at ``path``: what each of its ``fields`` is now."""

    def __init__(
        self,
        path: Path,
        fields: Iterable[Field[Any]],
        *,
        version: int = 1,
        most_bytes: int = MOST_BYTES,
        mend: Callable[[dict[str, Any]], dict[str, Any]] = dict,
    ) -> None:
        """Read it, or start afresh if there's none.

        ``mend`` is given what an older save holds, not checked yet, and returns it as it would be
        written now.

        If it's damaged it's put aside (never deleted), and :attr:`damaged` says what's wrong.

        Raises:
            ValueError: if two fields have one key, or one is called ``version``.
        """
        self.path = path
        self.fields = tuple(fields)
        self.version = version
        self._mend = mend
        keys = [VERSION, *(field.key for field in self.fields)]
        if len(set(keys)) < len(keys):
            raise ValueError(f"each field needs a key of its own: {keys}")
        self._values, self.damaged = jsonfile.load(path, self._parsed, self._fresh, most_bytes)

    def _fresh(self) -> dict[str, Any]:
        return {field.key: field.fresh() for field in self.fields}

    def _parsed(self, data: object) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise DamagedError("not a save")
        if data.get(VERSION) != self.version:
            raise DamagedError(f"version {data.get(VERSION)!r}, not {self.version}")
        data = self._mend(data)
        return {field.key: field.read(data) for field in self.fields}

    def __getitem__(self, field: Field[T]) -> T:
        """Return what ``field`` is now."""
        value: T = self._values[field.key]
        return value

    def __setitem__(self, field: Field[T], value: T) -> None:
        """Set ``field`` (:meth:`store` writes it)."""
        if field.key not in self._values:
            raise KeyError(field.key)
        self._values[field.key] = value

    def to_dict(self) -> dict[str, Any]:
        """Return the save as JSON can hold it."""
        written = {field.key: field.written(self[field]) for field in self.fields}
        return {VERSION: self.version, **written}

    def store(self) -> None:
        """Write it whole (making its folder if needed)."""
        jsonfile.write(self.path, self.to_dict())
