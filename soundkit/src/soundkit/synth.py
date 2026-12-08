"""Notes made from sine waves, laid on a timeline and saved as a WAV file (no dependencies).

Samples are plain floats at :data:`SAMPLE_RATE`; :func:`write_wav` scales them to a
gentle 16-bit level, so they need no particular range.
"""

from __future__ import annotations

import math
import os
import sys
import wave
from array import array
from pathlib import Path

SAMPLE_RATE = 22050
"""Samples a second, for every sound made here."""

BELL = ((1, 1.0), (2, 0.4), (3, 0.15), (4.2, 0.06))
"""A bell-like note's partials: ``(multiple of the frequency, amount)`` pairs."""


def tone(
    frequency: float,
    seconds: float,
    *,
    volume: float = 1.0,
    decay: float = 6.0,
    partials: tuple[tuple[float, float], ...] = BELL,
) -> list[float]:
    """Return a note: a quick attack, an exponential fade and a short tail.

    Args:
        frequency: The note's pitch, in hertz.
        seconds: How long it lasts.
        volume: Its loudness relative to other notes in a :func:`mix`.
        decay: How fast it fades; larger is shorter.
        partials: ``(multiple, amount)`` pairs, the overtones that give it its colour.
    """
    count = int(SAMPLE_RATE * seconds)
    attack = max(int(SAMPLE_RATE * 0.004), 1)
    tail = min(int(SAMPLE_RATE * 0.02), count)
    step = 2 * math.pi / SAMPLE_RATE
    samples = []
    for index in range(count):
        envelope = math.exp(-decay * index / SAMPLE_RATE) * min(index / attack, 1.0)
        if index > count - tail:
            envelope *= (count - index) / tail
        value = sum(
            amount * math.sin(step * frequency * multiple * index) for multiple, amount in partials
        )
        samples.append(volume * envelope * value)
    return samples


def sweep(seconds: float, start: float = 280.0, end: float = 1100.0) -> list[float]:
    """Return a 'power-up' sweep from ``start`` to ``end`` hertz, growing louder as it rises."""
    count = int(SAMPLE_RATE * seconds)
    phase = 0.0
    samples = []
    for index in range(count):
        progress = index / count
        frequency = start * (end / start) ** progress
        phase += 2 * math.pi * frequency / SAMPLE_RATE
        envelope = min(index / (SAMPLE_RATE * 0.01), 1.0) * (0.35 + 0.65 * progress)
        shimmer = 1 + 0.25 * math.sin(2 * math.pi * 28 * index / SAMPLE_RATE)
        value = math.sin(phase) + 0.3 * math.sin(2 * phase) + 0.12 * math.sin(3 * phase)
        samples.append(envelope * shimmer * value * 0.55)
    return samples


def mix(parts: list[tuple[float, list[float]]]) -> list[float]:
    """Lay sounds on a timeline: ``(start_seconds, samples)`` pairs, added where they overlap."""
    length = max(int(start * SAMPLE_RATE) + len(samples) for start, samples in parts)
    mixed = [0.0] * length
    for start, samples in parts:
        offset = int(start * SAMPLE_RATE)
        for index, value in enumerate(samples):
            mixed[offset + index] += value
    return mixed


def write_wav(path: Path, samples: list[float]) -> None:
    """Save ``samples`` as a 16-bit mono WAV file, normalised to a gentle volume.

    It's written to a temporary file first, so a crash never leaves half of one.
    """
    peak = max((abs(value) for value in samples), default=1.0) or 1.0
    scale = 0.6 * 32767 / peak
    data = array("h", (int(value * scale) for value in samples))
    if sys.byteorder == "big":
        data.byteswap()
    temporary = path.with_suffix(".tmp")
    with wave.open(str(temporary), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(data.tobytes())
    os.replace(temporary, path)
