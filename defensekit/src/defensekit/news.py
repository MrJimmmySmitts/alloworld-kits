"""What a tower defence has to tell its player: the :class:`News`, and plain words for it.

A :class:`~defensekit.defence.Defence` never writes a line itself. It says what's happened, and
what it's about, and its setup ``says`` that in the game's own words; :func:`plain` does until a
game has some, or for the news it has nothing to say about. Returning ``""`` says nothing. No
toolkit.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import Enum, auto
from typing import TYPE_CHECKING, Any

from defensekit.placing import Blocked

if TYPE_CHECKING:
    from defensekit.defence import Defence


class News(Enum):
    """What's happened. Each is about something: what, is beside it."""

    SENT = auto()  # a wave sets off (its number)
    LEAKED = auto()  # foes got through (the lives they cost)
    WON = auto()  # every wave's held (the last one's number)
    LOST = auto()  # no lives left (the wave it was lost on)
    LOCKED = auto()  # a tower that can't be placed yet (its kind)
    BLOCKED = auto()  # one that can't stand there (the Blocked)
    DEAR = auto()  # it can't be paid for (its price)
    TOP = auto()  # its path has no more tiers (the tower)
    SHUT = auto()  # its other path went too far (the tower)
    AGAIN = auto()  # tapped where one can go: again to place it (its kind)
    SURE = auto()  # asked to sell one: again to sell it (what it's worth)
    RESTING = auto()  # the power hasn't recharged (the power)


WORDS: Mapping[News, str] = {
    News.WON: "Every wave held!",
    News.LOST: "They got through.",
    News.LEAKED: "One got through!",
    News.DEAR: "Not enough coin.",
    News.TOP: "It can't go any further.",
    News.SHUT: "Only one path can go that far.",
    News.AGAIN: "Tap there again to place it.",
    News.RESTING: "Not yet: it's still recharging.",
}
WHY = {
    Blocked.OUTSIDE: "That's off the field.",
    Blocked.ROAD: "Not on the road.",
    Blocked.CROWDED: "Too close to something else.",
}


def plain(news: News, about: Any, game: Defence[Any]) -> str:
    """Return ``news`` in plain words."""
    if news is News.SENT:
        return f"Wave {about} of {game.setup.last}"
    if news is News.SURE:
        return f"Again to sell it, for {about}."
    if news is News.LOCKED:
        return f"{about.name} comes at level {about.level}."
    return WHY[about] if news is News.BLOCKED else WORDS[news]
