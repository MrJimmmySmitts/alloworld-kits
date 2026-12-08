"""An app's named sound effects, written once to a folder and played at a volume (no dependencies).

The app names its effects and says how each is made (a function returning samples,
built with :mod:`soundkit.synth`); :class:`SoundPlayer` writes each to
``<name>-v<version>.wav`` the first time, and plays them through a
:class:`~soundkit.output.SoundOutput`. Raising ``version`` makes changed effects be
written again.
"""

from __future__ import annotations

import contextlib
import os
import wave
from collections.abc import Callable, Mapping
from pathlib import Path

from soundkit.output import DesktopOutput, SoundOutput
from soundkit.synth import write_wav
from soundkit.volume import MAX_VOLUME, clamp_volume, volume_gain, write_scaled_wav

Builder = Callable[[], list[float]]
"""Makes one effect's samples."""


class SoundPlayer:
    """Plays an app's sound effects without blocking its window.

    The desktop's players (``winsound`` on Windows) have no volume control, so
    below full volume each effect plays from a quieter copy of its WAV file,
    written the first time it's needed at that volume.
    """

    def __init__(
        self,
        folder: Path,
        builders: Mapping[str, Builder],
        *,
        version: int = 1,
        silent_env: str | None = None,
        enabled: bool = True,
        volume: object = MAX_VOLUME,
        output: SoundOutput | None = None,
    ) -> None:
        """Make sure the effect files exist in ``folder``; play them through ``output``.

        Args:
            folder: Where the WAV files are kept; made if missing. If it can't be,
                the effects are silent rather than an error.
            builders: Each effect's name and how it's made.
            version: Part of each file's name; raise it when an effect changes.
            silent_env: An environment variable that, while set, silences every effect
                (for tests and tools).
            enabled: Whether effects play at all.
            volume: 0 (silent) to 100 (as made); see :func:`~soundkit.volume.clamp_volume`.
            output: What plays the files; the desktop's :class:`DesktopOutput` if ``None``.
        """
        self.enabled = enabled
        self._volume = clamp_volume(volume)
        self._folder = folder
        self._silent_env = silent_env
        self._paths: dict[str, Path] = {}
        self._output: SoundOutput = output if output is not None else DesktopOutput()
        with contextlib.suppress(OSError):
            folder.mkdir(parents=True, exist_ok=True)
            for name, build in builders.items():
                path = folder / f"{name}-v{version}.wav"
                if not path.exists():
                    write_wav(path, build())
                self._paths[name] = path

    @property
    def volume(self) -> int:
        """Return the volume, 0 (silent) to 100 (the effects as made)."""
        return self._volume

    @volume.setter
    def volume(self, value: object) -> None:
        self._volume = clamp_volume(value)

    @property
    def output(self) -> SoundOutput:
        """Return what plays the files."""
        return self._output

    @output.setter
    def output(self, output: SoundOutput) -> None:
        self._output.stop()
        self._output = output

    def path_for(self, name: str) -> Path | None:
        """Return the file to play for effect ``name`` at the current volume (``None``: none)."""
        base = self._paths.get(name)
        if base is None or self._volume >= MAX_VOLUME:
            return base
        target = self._folder / f"{base.stem}-vol{self._volume:03d}.wav"
        if not target.exists():
            write_scaled_wav(base, target, volume_gain(self._volume))
            for old in self._folder.glob(f"{base.stem}-vol*.wav"):
                if old != target:
                    with contextlib.suppress(OSError):
                        old.unlink()
        return target

    def files(self) -> list[Path]:
        """Return the file each effect plays at the current volume (to load ahead)."""
        found = []
        for name in self._paths:
            with contextlib.suppress(OSError, wave.Error, EOFError):
                path = self.path_for(name)
                if path is not None:
                    found.append(path)
        return found

    def play(self, name: str) -> None:
        """Start playing an effect, cutting off any that is still playing.

        Nothing plays while switched off, at volume 0, or while ``silent_env`` is set.
        """
        if not self.enabled or self._volume == 0:
            return
        if self._silent_env is not None and os.environ.get(self._silent_env):
            return
        try:
            path = self.path_for(name)
        except (OSError, wave.Error, EOFError):
            path = self._paths.get(name)
        if path is None:
            return
        self._output.play(path)

    def stop(self) -> None:
        """Stop whatever is playing (a cancelled charge-up, for example)."""
        self._output.stop()
