"""Where each card of a fanned column sits: overlapping, and squeezed to fit (no toolkit)."""

from __future__ import annotations


def fan(down: int, up: int, room: float, *, down_step: float, up_step: float) -> list[float]:
    """Return how far along each card starts: ``down`` cards face down, then ``up`` face up.

    Each card shows ``down_step`` or ``up_step`` of itself past the one after it. If the
    last would start farther than ``room`` along, every step is squeezed alike to fit.
    """
    starts = [0.0]
    for card in range(down + up - 1):
        starts.append(starts[-1] + (down_step if card < down else up_step))
    if starts[-1] > room > 0:
        squeeze = room / starts[-1]
        starts = [start * squeeze for start in starts]
    return starts[: down + up]
