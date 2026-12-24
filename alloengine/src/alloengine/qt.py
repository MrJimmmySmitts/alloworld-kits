"""The game's window on the desktop (the ``qt`` extra: the only toolkit code here)."""

from __future__ import annotations

from alloengine.alone import Keeper
from arcadeshell.app import App
from arcadeshell.qt.app import main

__all__ = ["run"]


def run(app: App[Keeper], arguments: list[str] | None = None) -> int:
    """Open ``app``'s window (``--light``, ``--seed N``) till it's closed; return its status."""
    return main(app, arguments)
