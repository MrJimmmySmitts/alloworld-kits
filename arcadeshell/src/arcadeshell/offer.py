"""Upgrades a game stops to let the player pick from, shown by the screens: an :class:`Offer`.

The upgrades, and drawing which to offer, are arcadekit's (:mod:`arcadekit.upgrades`). A
game that sits still on screen can draw them itself, as ``sketchkit.hud``'s cards; this is
for one that zooms and moves, or needs them stacked on a phone.

A game that offers things says what's on offer now (the spec's ``offer``) and takes one by
its key (its ``choose``). While there's an offer the screens show it over the play, a
button for each choice (on the desktop, the number keys too), and the game itself should
stand still. A choice can't be made in the first moment (:data:`WAIT`), so a tap or a
click meant for the game as the offer came up picks nothing.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.upgrades import Upgrade

WAIT = 0.5  # seconds an offer shows before a choice can be made


@dataclass(frozen=True)
class Offer:
    """What's on offer: what to say over it, and the choices, one to pick."""

    title: str
    choices: tuple[Upgrade, ...]
