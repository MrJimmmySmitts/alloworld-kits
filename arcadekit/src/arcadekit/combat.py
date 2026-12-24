"""Fights: what can be hurt, hits that knock back, and a melee arc (no toolkit).

Anything that can be hurt is a :class:`Fighter`: a ball to collide with, its health,
its team (a hit never lands on its own side), its effects (:mod:`arcadekit.conditions`)
and a push that knocks it back and fades step by step.

* :func:`hurt` lands a hit unless the fighter is guarded or already down; its
  armour takes some off (less by the hit's penetration, but a hit always does 1);
  it can then be guarded (nothing more lands for a moment), stunned (it can't move
  of its own accord) and set burning.
* :func:`critical` rolls a crit, from the game's own random (so replays are exact).
* :func:`smoulder`, once a step, hurts a burning fighter every half second.
* :func:`heal` gives health back, up to the fighter's most.
* :func:`moved` moves a fighter one step: its own way (unless stunned) plus its push,
  through the walls (:func:`arcadekit.collide.move`).
* :class:`Arc` is a melee swing: an arc ahead of the attacker that hits each fighter
  in it once.
* :class:`Dash` is a dash or a dodge: a burst of distance as a push (so it fades and
  stops at walls), guarded for a moment, then a wait before the next.
* :class:`Boost` is a power for a while (more damage, say): paid for, on for a
  time, then a wait before the next. A cost is paid by a :data:`Pay`.

Times are in seconds and speeds in units a second; they're counted in the game's
fixed steps, so a fight replays exactly.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass, field

from arcadekit.collide import Ball, Solid, move
from arcadekit.conditions import (
    BURN_EVERY,  # noqa: F401 - it was here first: games may still ask for it here
    Burn,
    Status,
    effects,
)
from arcadekit.core import per_step, steps
from arcadekit.effects import Effects
from arcadekit.entities import Entity
from arcadekit.vector import Vec

PUSH_FADE = 0.93
"""What's left of a push after each step: a push carries about 14 steps' worth of itself."""
STILL = 1e-3
"""A push slower than this (units a step) is over."""
CRIT_TIMES = 2.0
"""What a crit multiplies a hit's damage by."""
BURN_DAMAGE = 1
"""What each hurt of a burn takes, unless the fighter says (:attr:`Fighter.burns`)."""


Pay = Callable[[int], bool]
"""Pays a cost (a shot's, a boost's); returns whether it could (and so whether it happens)."""


def free(cost: int) -> bool:
    """Pay nothing, always: for something that costs nothing (or a game with no ammo)."""
    del cost
    return True


@dataclass
class Fighter(Entity):
    """Something that can be hurt: where it is, its health and its side.

    ``most`` is the health it can be healed to (0: as much as it starts with).
    ``team`` says whose side it's on: hits from its own team never land.
    """

    body: Ball
    health: int
    team: str = ""
    most: int = 0
    armour: int = 0  # taken off each hit (less the hit's penetration)
    effects: Effects[Hashable] = field(default_factory=effects)
    push: Vec = field(default_factory=Vec)  # units a step, fading
    burns: int = BURN_DAMAGE  # what each of a burn's hurts takes, past guard and armour

    def __post_init__(self) -> None:
        """Take the health it starts with as its most, unless a most was given."""
        if self.most <= 0:
            self.most = self.health

    @property
    def position(self) -> Vec:
        """Return where it is: its body's middle."""
        return self.body.position

    @position.setter
    def position(self, spot: Vec) -> None:
        self.body.position = spot

    @property
    def radius(self) -> float:
        """Return how big its body is."""
        return self.body.radius

    @radius.setter
    def radius(self, radius: float) -> None:
        self.body.radius = radius

    @property
    def alive(self) -> bool:
        """Return whether it has health left."""
        return self.health > 0

    @property
    def stunned(self) -> bool:
        """Return whether it's knocked back, out of its own control."""
        return self.effects.on(Status.STUNNED)

    @property
    def guarded(self) -> bool:
        """Return whether hits can't land on it for now."""
        return self.effects.on(Status.GUARD)

    @property
    def burning(self) -> bool:
        """Return whether it's alight."""
        return self.effects.on(Status.BURNING)

    @property
    def shielded(self) -> bool:
        """Return whether something will take the next hit for it."""
        return self.effects.on(Status.SHIELDED)


def hurt(
    fighter: Fighter,
    damage: int,
    push: Vec | None = None,
    *,
    guard: float = 0.0,
    stun: float = 0.0,
    penetration: int = 0,
    burn: float = 0.0,
    by: object = None,
) -> bool:
    """Land a hit of ``damage`` on ``fighter``, knocking it by ``push``; return whether it did.

    ``push`` is in units a step (:func:`~arcadekit.core.per_step` of a speed). A
    guarded fighter, or one already down, takes nothing. Its armour, less the hit's
    ``penetration``, comes off the damage, though a hit always does at least 1.
    After a hit it's guarded for ``guard`` seconds, stunned for ``stun`` and alight
    for ``burn``, which is ``by`` whoever the game says. A shield
    (:class:`~arcadekit.conditions.Shield`) takes the hit instead: it still lands, but
    leaves nothing except the moment's guard.
    """
    if not fighter.alive or fighter.guarded:
        return False
    if fighter.effects.use(Status.SHIELDED):
        damage, push, stun, burn = 0, None, 0.0, 0.0
    fighter.health = max(fighter.health - taken(fighter, damage, penetration), 0)
    fighter.push = push if push is not None else Vec()
    if guard > 0:
        fighter.effects.start(Status.GUARD, steps(guard))
    if stun > 0:
        fighter.effects.start(Status.STUNNED, steps(stun))
    if burn > 0 and fighter.alive:
        fighter.effects.replace(Burn(steps(burn), by=by))
    return True


def taken(fighter: Fighter, damage: int, penetration: int = 0) -> int:
    """Return what a hit of ``damage`` takes from ``fighter``, through its armour."""
    if damage <= 0:
        return 0
    return max(damage - max(fighter.armour - penetration, 0), 1)


def critical(
    damage: int, chance: float, rng: random.Random | None, times: float = CRIT_TIMES
) -> tuple[int, bool]:
    """Return ``damage``, and whether it's a crit: ``chance`` (0 to 1) of ``times`` as much.

    ``rng`` is the game's own random (no roll without one, nor with no chance).
    """
    if rng is None or chance <= 0 or rng.random() >= chance:
        return damage, False
    return round(damage * times), True


def smoulder(fighter: Fighter) -> bool:
    """Hurt ``fighter`` if it's alight and a hurt is due; return if so.

    Call it once a step, before its effects tick, for a game that only counts them down:
    :meth:`Effects.step <arcadekit.effects.Effects.step>` does this and every other effect.
    """
    burn = fighter.effects.get(Status.BURNING)
    if burn is None or not burn.act(fighter):
        return False
    if not fighter.alive:
        fighter.effects.end(Status.BURNING)
    return True


def heal(fighter: Fighter, amount: int) -> int:
    """Give ``fighter`` up to ``amount`` health back, no more than its most; return what it got."""
    if not fighter.alive:
        return 0
    gained = max(min(amount, fighter.most - fighter.health), 0)
    fighter.health += gained
    return gained


def moved(fighter: Fighter, own: Vec, solids: Iterable[Solid]) -> None:
    """Move ``fighter`` a step by ``own`` (units a step; ignored while stunned) plus its push."""
    fighter.body.velocity = (Vec() if fighter.stunned else own) + fighter.push
    move(fighter.body, solids)
    fighter.body.velocity = Vec()
    fighter.push = fighter.push * PUSH_FADE
    if fighter.push.length < STILL:
        fighter.push = Vec()


@dataclass
class Arc:
    """A melee swing: an arc ``reach`` from the attacker, ``half_angle`` (radians) each side.

    It lasts ``steps_left`` steps (count them down with :meth:`tick`) and hits each
    fighter in it once (:meth:`strike`).
    """

    way: Vec  # length 1
    reach: float
    half_angle: float
    steps_left: int
    damage: int
    push: float  # how hard it knocks, in units a step
    struck: set[int] = field(default_factory=set)  # the fighters hit, by id()
    penetration: int = 0  # of their armour, ignored
    crit_chance: float = 0.0  # 0 to 1: of CRIT_TIMES the damage
    burn: float = 0.0  # seconds what it hits burns
    crits: set[int] = field(default_factory=set)  # the fighters it crit, by id()

    @classmethod
    def swung(
        cls,
        way: Vec,
        *,
        reach: float,
        degrees: float,
        seconds: float,
        damage: int,
        push: float,
        penetration: int = 0,
        crit_chance: float = 0.0,
        burn: float = 0.0,
    ) -> Arc:
        """Return an arc swung ``way`` (any length), ``degrees`` wide.

        It lasts ``seconds`` and knocks what it hits ``push`` units a second.
        """
        return cls(
            way.normalised(),
            reach,
            math.radians(degrees) / 2,
            steps(seconds),
            damage,
            per_step(push),
            penetration=penetration,
            crit_chance=crit_chance,
            burn=burn,
        )

    @property
    def over(self) -> bool:
        """Return whether the swing has ended."""
        return self.steps_left <= 0

    def tick(self) -> None:
        """Count the swing down a step."""
        self.steps_left -= 1

    def reaches(self, origin: Vec, spot: Vec, radius: float) -> bool:
        """Return whether the arc from ``origin`` reaches something ``radius`` round ``spot``."""
        offset = spot - origin
        if offset.length > self.reach + radius:
            return False
        if offset.length <= radius:
            return True
        return offset.normalised().dot(self.way) >= math.cos(self.half_angle)

    def strike(
        self,
        origin: Vec,
        fighters: Iterable[Fighter],
        *,
        team: str = "",
        guard: float = 0.0,
        stun: float = 0.0,
        rng: random.Random | None = None,
    ) -> list[Fighter]:
        """Hit each fighter in the arc from ``origin`` not yet struck, but not ``team``'s.

        Returns the fighters it landed on (a guarded one counts as struck, but not hit);
        those it crit (rolled from ``rng``, the game's random) go in :attr:`crits`.
        """
        landed = []
        for fighter in fighters:
            body = fighter.body
            if id(fighter) in self.struck or not fighter.alive:
                continue
            if team and fighter.team == team:
                continue
            if not self.reaches(origin, body.position, body.radius):
                continue
            self.struck.add(id(fighter))
            damage, crit = critical(self.damage, self.crit_chance, rng)
            if hurt(
                fighter, damage, self.way * self.push, guard=guard, stun=stun,
                penetration=self.penetration, burn=self.burn,
            ):  # fmt: skip
                landed.append(fighter)
                if crit:
                    self.crits.add(id(fighter))
        return landed


@dataclass
class Dash:
    """A dash: a burst of ``distance`` units, guarded for ``guard`` seconds, then a ``wait``.

    The burst is a push (:attr:`Fighter.push`), so it carries the fighter about
    ``distance`` as it fades, stops at walls like a knock, and the fighter can still
    steer while it lasts. ``waiting`` counts the steps until it can dash again.
    """

    distance: float
    wait: float
    guard: float = 0.0
    waiting: int = 0

    @property
    def ready(self) -> bool:
        """Return whether it can dash now."""
        return self.waiting == 0

    def tick(self) -> None:
        """Count the wait down a step."""
        self.waiting = max(self.waiting - 1, 0)

    def go(self, fighter: Fighter, way: Vec) -> bool:
        """Send ``fighter`` dashing ``way`` (any length) if it can; return whether it did.

        Not while waiting, nor for a fighter that's down or stunned, nor towards
        nowhere. The push replaces any knock it was carrying.
        """
        if not self.ready or way.length == 0 or not fighter.alive or fighter.stunned:
            return False
        fighter.push = way.normalised() * (self.distance * (1 - PUSH_FADE))
        if self.guard > 0:
            fighter.effects.start(Status.GUARD, steps(self.guard))
        self.waiting = steps(self.wait)
        return True


@dataclass
class Boost:
    """A power for a while: on for ``seconds`` once paid ``cost``, then ``wait`` from its start.

    Count it down each step with :meth:`tick`; :attr:`on` says whether it's on now.
    """

    seconds: float
    wait: float
    cost: int = 0
    steps_left: int = 0
    waiting: int = 0

    @property
    def on(self) -> bool:
        """Return whether it's on now."""
        return self.steps_left > 0

    @property
    def ready(self) -> bool:
        """Return whether it can start now (cost aside)."""
        return self.waiting == 0

    def tick(self) -> None:
        """Count it, and its wait, down a step."""
        self.steps_left = max(self.steps_left - 1, 0)
        self.waiting = max(self.waiting - 1, 0)

    def go(self, pay: Pay = free) -> bool:
        """Start it if it's ready and ``pay`` pays its cost; return whether it started."""
        if not self.ready or not pay(self.cost):
            return False
        self.steps_left = steps(self.seconds)
        self.waiting = max(steps(self.wait), self.steps_left)
        return True
