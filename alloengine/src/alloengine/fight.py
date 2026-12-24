"""What's hurt and what hurts it: fighters, shots, and a fight's usual effects (no toolkit)."""

from __future__ import annotations

from arcadekit.actions import Load, Shoot
from arcadekit.combat import Fighter, hurt
from arcadekit.combatants import Combatant
from arcadekit.conditions import Shield, Slow, Status, Stun
from arcadekit.projectiles import Landed, Launcher, Shot, advance

__all__ = [
    "Combatant",
    "Fighter",
    "Landed",
    "Launcher",
    "Load",
    "Shield",
    "Shoot",
    "Shot",
    "Slow",
    "Status",
    "Stun",
    "advance",
    "hurt",
]
