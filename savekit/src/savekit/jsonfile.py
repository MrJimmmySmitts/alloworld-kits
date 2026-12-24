"""A save as one JSON file: written whole, read with care, put aside if damaged.

* :func:`write` writes through a temporary file beside it and swaps it in, so a
  crash can't leave half of one.
* :func:`read` refuses a file bigger than the save could be, or one that isn't
  JSON Python can take in, before it's parsed any further.
* :func:`load` reads and parses a save; if that fails, the file is put aside
  (``<name>.damaged``, so nothing is lost) and the app starts afresh, told why.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from savekit.check import DamagedError

T = TypeVar("T")

PARTIAL = ".partial"  # what's being written, beside the save
DAMAGED = ".damaged"  # a save that couldn't be read, put aside


def read(path: Path, most_bytes: int) -> object | None:
    """Return the JSON at ``path`` (``None`` if there's no file).

    Raises:
        DamagedError: if it's bigger than ``most_bytes``, isn't JSON, or is JSON
            Python can't take in (nested too deeply, or a number of thousands of digits).
    """
    try:
        size = path.stat().st_size
    except FileNotFoundError:
        return None
    if size > most_bytes:
        raise DamagedError(f"{size:,} bytes, more than a save's {most_bytes:,}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DamagedError(f"not JSON: {error}") from error
    except (RecursionError, ValueError) as error:  # ValueError: Python's limit on digits
        raise DamagedError(f"JSON nested too deeply, or too long a number: {error}") from error


def write(path: Path, data: object) -> None:
    """Write ``data`` to ``path`` as JSON, whole (making its folder if needed)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + PARTIAL)
    partial.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(partial, path)


def put_aside(path: Path) -> Path:
    """Move a damaged save out of the way (replacing one put aside before); return where."""
    aside = path.with_name(path.name + DAMAGED)
    path.replace(aside)
    return aside


def load(
    path: Path, parse: Callable[[object], T], fresh: Callable[[], T], most_bytes: int
) -> tuple[T, str]:
    """Return the save at ``path``, and ``""``; or, if it's damaged, a fresh one and why.

    ``parse`` turns the JSON into the save, raising :class:`DamagedError` if it
    can't; ``fresh`` makes a new save (also when there's no file yet). A
    damaged file is put aside (:func:`put_aside`), never deleted.
    """
    try:
        data = read(path, most_bytes)
        return (fresh() if data is None else parse(data)), ""
    except DamagedError as error:
        put_aside(path)
        return fresh(), str(error)
