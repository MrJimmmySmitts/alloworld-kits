"""When a screen's code fails for real: a :class:`Fault`, and the :class:`FaultLog` it's kept in.

A game may stage its own crashes, but these are the ones nobody planned. The flow catches
them (:class:`~menukit.flow.Flow`), and each becomes a :class:`Fault`: where it happened,
on which screen, what was raised, and the traceback. A :class:`FaultLog` appends them to a
text file beside the game's save, kept short, for the player to send in. Writing the log
never raises: a game that can't write its crash log carries on without it.
"""

from __future__ import annotations

import datetime
import os
import traceback
from dataclasses import dataclass
from pathlib import Path

NAME = "crashes.log"
"""A crash log's usual name, beside the game's save."""
MOST_TRACE = 8000
"""The most characters of traceback a fault keeps (a deep recursion's is enormous)."""
MOST_MESSAGE = 500
MOST_LOG_BYTES = 256 * 1024
"""How big the log grows before it's moved aside to ``<name>.old`` and begun again."""
OLD = ".old"


def _cut(text: str, most: int) -> str:
    """Return ``text``, or its start and end with a note between if it's longer than ``most``."""
    if len(text) <= most:
        return text
    half = most // 2
    return f"{text[:half]}\n... ({len(text) - most:,} characters left out) ...\n{text[-half:]}"


@dataclass(frozen=True)
class Fault:
    """A failure nobody planned: what was raised, where, on which screen, and when."""

    where: str
    screen: str
    kind: str
    message: str
    trace: str
    at: float = 0.0  # seconds of the flow's own clock

    @classmethod
    def of(cls, error: BaseException, where: str, screen: str, at: float = 0.0) -> Fault:
        """Return the fault ``error`` makes, raised in ``where`` on ``screen``."""
        try:
            message = str(error)
        except Exception:  # noqa: BLE001 - a hostile __str__ mustn't stop the record
            message = "(its message couldn't be read)"
        trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        return cls(where, screen, type(error).__name__, _cut(message, MOST_MESSAGE),
                   _cut(trace, MOST_TRACE), at)  # fmt: skip

    @property
    def summary(self) -> str:
        """Return one line: what was raised, and where."""
        line = f"{self.kind} in {self.screen}.{self.where}"
        return f"{line}: {self.message}" if self.message else line

    def text(self, when: datetime.datetime) -> str:
        """Return the fault as the log keeps it, stamped ``when``."""
        stamp = when.isoformat(timespec="seconds")
        return f"=== {stamp} (flow clock {self.at:.2f}s) {self.summary}\n{self.trace.rstrip()}\n\n"


class FaultLog:
    """Faults appended to the text file at ``path``, moved aside once it's grown too big."""

    def __init__(self, path: Path, most_bytes: int = MOST_LOG_BYTES) -> None:
        """Keep faults at ``path`` (made, with its folder, on the first one)."""
        self.path = path
        self.most_bytes = most_bytes
        self.written = 0
        self.failed = 0

    def write(self, fault: Fault) -> bool:
        """Append ``fault``; return whether it was written (never raise)."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists() and self.path.stat().st_size > self.most_bytes:
                os.replace(self.path, self.path.with_name(self.path.name + OLD))
            text = fault.text(datetime.datetime.now().astimezone())
            with self.path.open("a", encoding="utf-8", errors="replace") as log:
                log.write(text)
        except (OSError, ValueError):
            self.failed += 1
            return False
        self.written += 1
        return True

    def __call__(self, fault: Fault) -> None:
        """Append ``fault`` (so a log can be a flow's ``faulted``)."""
        self.write(fault)
