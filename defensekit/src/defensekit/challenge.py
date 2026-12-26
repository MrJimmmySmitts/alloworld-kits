"""How hard it is: a :class:`Challenge` makes a harder (or gentler) defence of the same one.

A game describes its defence once, at its ordinary pace, and each way to play it::

    NORMAL = Challenge("", "Normal")
    HARD = Challenge("hard", "Hard", pace=1.25, coin=0.75)
    CHALLENGES = (NORMAL, HARD)
    setup = challenge_of(CHALLENGES, key).of(SETUP)

``alloengine.defence.defence_spec`` takes the same ``challenges``, for the player to pick from.
The first, keyed ``""``, is the one a game had before it had any, so its records stay where they
were. No toolkit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from defensekit.defence import Setup


@dataclass(frozen=True)
class Challenge:
    """One way to play: how fast the foes walk, and how much coin there is, as shares."""

    key: str
    name: str
    pace: float = 1.0  # of every foe's speed
    coin: float = 1.0  # of what's there to start, and of the pay for each wave held

    def __post_init__(self) -> None:
        """Check it can be played.

        Raises:
            ValueError: if the foes would stand still, or there'd be less than no coin.
        """
        if self.pace <= 0 or self.coin < 0:
            raise ValueError(f"{self.key!r} can't be played: pace {self.pace}, coin {self.coin}")

    def of(self, setup: Setup) -> Setup:
        """Return ``setup`` played this way."""
        return replace(
            setup,
            ladder=setup.ladder.paced(self.pace),
            coin=round(setup.coin * self.coin),
            pay=round(setup.pay * self.coin),
        )


def challenge_of(challenges: Sequence[Challenge], key: str) -> Challenge:
    """Return the one of ``challenges`` called ``key`` (the first, for any other)."""
    return next((each for each in challenges if each.key == key), challenges[0])
