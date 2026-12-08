"""What plays a sound file: :class:`SoundOutput`, and the desktop's :class:`DesktopOutput`.

The desktop's output plays one sound at a time: a new one cuts off the last.
"""

from __future__ import annotations

import contextlib
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Protocol

if sys.platform == "win32":
    import winsound


class SoundOutput(Protocol):
    """Something that plays a WAV file without waiting for it."""

    def play(self, path: Path) -> None:
        """Start playing ``path``, cutting off anything still playing."""
        ...

    def stop(self) -> None:
        """Stop whatever is playing."""
        ...


class DesktopOutput:
    """Plays WAVs with ``winsound`` on Windows, else ``afplay``, ``paplay`` or ``aplay``.

    Where no player is found, nothing plays, and nothing fails.
    """

    def __init__(self) -> None:
        """Start with nothing playing."""
        self._process: subprocess.Popen[bytes] | None = None

    def play(self, path: Path) -> None:
        """Play the sound file at ``path``, stopping anything already playing."""
        self.stop()
        with contextlib.suppress(OSError, RuntimeError):
            if sys.platform == "win32":
                winsound.PlaySound(
                    str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                )
                return
            player = shutil.which("afplay" if sys.platform == "darwin" else "paplay") or (
                shutil.which("aplay")
            )
            if player:
                self._process = subprocess.Popen(  # noqa: S603 - a fixed player program, no shell, the app's own file
                    [player, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )

    def stop(self) -> None:
        """Stop whatever is playing."""
        with contextlib.suppress(OSError, RuntimeError):
            if sys.platform == "win32":
                winsound.PlaySound(None, 0)
            elif self._process is not None and self._process.poll() is None:
                self._process.terminate()
        self._process = None
