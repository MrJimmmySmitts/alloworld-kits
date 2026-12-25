"""The calls worth trying in a test that plays every one it's given."""

from __future__ import annotations

from cardkit.bidding import Auction, Call


def likely(stage: Auction) -> list[Call]:
    """Return the lowest few calls, and any that's alone."""
    calls = stage.choices()
    return [*calls[:4], *(call for call in calls[4:] if call.bid is not None and call.bid.alone)]
