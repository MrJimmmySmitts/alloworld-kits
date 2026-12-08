"""A volume from 0 to 100, and a quieter copy of a WAV for players without one (no dependencies).

The desktop's players (``winsound`` on Windows) can't play quieter, so a
:class:`~soundkit.player.SoundPlayer` below full volume plays a copy whose samples are
scaled by :func:`volume_gain`, made by :func:`write_scaled_wav`.
"""

from __future__ import annotations

import math
import os
import sys
import wave
from array import array
from pathlib import Path

MAX_VOLUME = 100
"""Full volume: the effects as made."""
VOLUME_STEP = 5
"""Volumes go up and down in steps of this many."""


def clamp_volume(value: object) -> int:
    """Return ``value`` as a volume from 0 to 100 in steps of :data:`VOLUME_STEP`.

    Anything that isn't a finite number (``None``, ``"loud"``, NaN) is full volume.
    """
    try:
        number = float(value)  # type: ignore[arg-type]  # anything float() takes
    except (TypeError, ValueError):
        return MAX_VOLUME
    if not math.isfinite(number):
        return MAX_VOLUME
    stepped = round(number / VOLUME_STEP) * VOLUME_STEP
    return int(min(max(stepped, 0), MAX_VOLUME))


def volume_gain(volume: int) -> float:
    """Return the sample multiplier for ``volume``; squared, so a slider feels even."""
    return (clamp_volume(volume) / MAX_VOLUME) ** 2


def write_scaled_wav(source: Path, target: Path, gain: float) -> None:
    """Save a copy of the 16-bit WAV ``source`` with every sample multiplied by ``gain``."""
    with wave.open(str(source), "rb") as stream:
        params = stream.getparams()
        frames = stream.readframes(stream.getnframes())
    data = array("h")
    data.frombytes(frames)
    if sys.byteorder == "big":
        data.byteswap()
    scaled = array("h", (int(value * gain) for value in data))
    if sys.byteorder == "big":
        scaled.byteswap()
    temporary = target.with_suffix(".tmp")
    with wave.open(str(temporary), "wb") as stream:
        stream.setparams(params)
        stream.writeframes(scaled.tobytes())
    os.replace(temporary, target)
