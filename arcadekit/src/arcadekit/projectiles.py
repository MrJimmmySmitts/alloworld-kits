"""Shots for players and enemies alike: fired, flying, landing (no toolkit).

* A :class:`Weapon` fires :class:`Shot` s: its :class:`Launcher` says how (speed,
  damage, knock, range, how many and how spread, the wait between) and what each
  costs. The cost is paid by whatever the game says (``pay``): an :class:`Ammo`
  pool, the shooter's own health, or nothing.
* :func:`advance` moves every shot a step, drops the ones that hit a wall or ran
  their range, lands the rest on fighters of other teams (:func:`arcadekit.combat.hurt`)
  and returns each hit, so the game can add what its shots do (slow, poison, mark).
  A shot can pierce (pass through that many), penetrate armour, crit (rolled
  from the game's random at each landing) and set what it hits burning.

A shot is checked against the walls where it ends each step, so it can't pass a wall
thicker than it moves in a step: at 120 steps a second, a wall a unit thick stops
any shot slower than 120 units a second.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from arcadekit.combat import Fighter, Pay, critical, free, hurt
from arcadekit.core import per_step, steps
from arcadekit.entities import Entity
from arcadekit.vector import Vec


@dataclass
class Shot(Entity):
    """A shot in flight: where it is, its way (length 1), and what it does on landing."""

    position: Vec
    way: Vec
    speed: float  # units a step
    damage: int
    push: float  # how hard it knocks, units a step
    team: str = ""  # whose it is: it never lands on its own team
    radius: float = 0.1
    steps_left: int = 0  # until it falls (0: it flies until it hits something)
    pierce: int = 0  # how many it passes through before it stops
    kind: str = ""  # what it is, for the game (``"glob"``)
    guard: float = 0.0  # seconds what it hits is guarded after
    stun: float = 0.0  # seconds what it hits is stunned
    struck: set[int] = field(default_factory=set)  # the fighters it has landed on, by id()
    penetration: int = 0  # of their armour, ignored
    crit_chance: float = 0.0  # 0 to 1, at each landing
    burn: float = 0.0  # seconds what it hits burns
    bounces: int = 0  # walls it bounces off before one stops it
    bounced: int = 0  # walls it has bounced off so far

    @property
    def spent(self) -> bool:
        """Return whether it has landed on as many as it can."""
        return len(self.struck) > self.pierce

    def knock(self) -> Vec:
        """Return the push it gives what it hits."""
        return self.way * self.push

    def fly(self, solid: Callable[[Vec], bool]) -> bool:
        """Go on a step, off a wall if it bounces; return whether it's still flying.

        It isn't once it meets a wall it can't bounce off (``solid`` says where they are), or at
        the end of its range. What it lands on is the caller's: :func:`advance` lands it on
        fighters, and a game whose foes are something else, on those.
        """
        ahead = self.position + self.way * self.speed
        if solid(ahead):
            if self.bounces <= 0:
                return False
            self.way = _off_the_wall(self.position, ahead, solid)
            self.bounces -= 1
            self.bounced += 1
            ahead = self.position
        self.position = ahead
        if self.steps_left:
            self.steps_left -= 1
            return self.steps_left > 0
        return True

    def home(self, target: Vec, turn: float) -> None:
        """Turn towards ``target`` by at most ``turn`` degrees (a step's worth, for homing).

        Called each step before it flies, it curves after what it's homing on as fast
        as ``turn`` lets it: slowly enough, and a quick sidestep leaves it behind.
        """
        wanted = target - self.position
        if wanted.length == 0 or turn <= 0:
            return
        wanted = wanted.normalised()
        between = math.atan2(self.way.cross(wanted), self.way.dot(wanted))
        most = math.radians(turn)
        if abs(between) <= most:
            self.way = wanted
            return
        angle = most if between > 0 else -most
        cos, sin = math.cos(angle), math.sin(angle)
        x, y = self.way.x, self.way.y
        self.way = Vec(x * cos - y * sin, x * sin + y * cos).normalised()


@dataclass(frozen=True)
class Launcher:
    """How a weapon fires: each shot's flight and hit, how many at once, the wait and the cost.

    Speeds are in units a second, ``range`` in units (0: no end), ``wait`` and the
    hit's ``guard``, ``stun`` and ``burn`` in seconds. ``count`` shots go out at once,
    spread evenly across ``spread`` degrees. ``pierce`` is how many each passes
    through, ``penetration`` the armour it ignores, ``crit_chance`` (0 to 1) its
    chance of a crit at each landing.
    """

    speed: float
    damage: int = 1
    push: float = 0.0
    wait: float = 0.3
    cost: int = 0
    range: float = 0.0
    radius: float = 0.1
    pierce: int = 0
    count: int = 1
    spread: float = 0.0
    kind: str = ""
    guard: float = 0.0
    stun: float = 0.0
    penetration: int = 0
    crit_chance: float = 0.0
    burn: float = 0.0

    def shots(self, origin: Vec, way: Vec, team: str) -> list[Shot]:
        """Return the shots fired from ``origin`` towards ``way`` (any length but zero)."""
        ahead = way.normalised()
        lifetime = steps(self.range / self.speed) if self.range > 0 else 0
        fired = []
        for n in range(self.count):
            share = n / (self.count - 1) - 0.5 if self.count > 1 else 0.0
            heading = _turned(ahead, math.radians(self.spread) * share)
            fired.append(
                Shot(
                    origin,
                    heading,
                    per_step(self.speed),
                    self.damage,
                    per_step(self.push),
                    team,
                    self.radius,
                    lifetime,
                    self.pierce,
                    self.kind,
                    self.guard,
                    self.stun,
                    penetration=self.penetration,
                    crit_chance=self.crit_chance,
                    burn=self.burn,
                )
            )
        return fired


@dataclass
class Weapon:
    """A launcher in hand, and the steps until it can fire again."""

    launcher: Launcher
    waiting: int = 0

    @property
    def ready(self) -> bool:
        """Return whether it can fire now (cost aside)."""
        return self.waiting == 0

    def tick(self) -> None:
        """Count the wait down a step."""
        self.waiting = max(self.waiting - 1, 0)

    def fire(self, origin: Vec, way: Vec, *, team: str = "", pay: Pay = free) -> list[Shot]:
        """Fire from ``origin`` towards ``way`` if it's ready and ``pay`` pays the cost.

        Returns the shots (none if it's waiting, the cost can't be paid, or ``way`` is
        zero); then it waits.
        """
        if not self.ready or way.length == 0 or not pay(self.launcher.cost):
            return []
        self.waiting = steps(self.launcher.wait)
        return self.launcher.shots(origin, way, team)


@dataclass
class Ammo:
    """A count of shots (or anything spent and found), up to ``most``."""

    count: int
    most: int

    def take(self, cost: int) -> bool:
        """Spend ``cost`` if there's enough; return whether there was (a weapon's ``pay``)."""
        if cost > self.count:
            return False
        self.count -= cost
        return True

    def refill(self, amount: int) -> int:
        """Add up to ``amount``, no more than ``most``; return what was added."""
        added = max(min(amount, self.most - self.count), 0)
        self.count += added
        return added


@dataclass(frozen=True)
class Landed:
    """A shot that landed: on whom, whether it was a crit, and what it took off them."""

    shot: Shot
    fighter: Fighter
    crit: bool = False
    lost: int = 0
    blocked: bool = False  # a shield took it


def _off_the_wall(here: Vec, ahead: Vec, solid: Callable[[Vec], bool]) -> Vec:
    """Return the way a shot at ``here`` goes on after the wall at ``ahead`` turns it.

    The part of its way that took it into the wall turns round: across, if moving
    across alone is blocked; up or down, if that alone is; both, into a corner.
    """
    way = ahead - here
    across = solid(Vec(ahead.x, here.y))
    along = solid(Vec(here.x, ahead.y))
    if across == along:
        return Vec(-way.x, -way.y).normalised()
    return (Vec(-way.x, way.y) if across else Vec(way.x, -way.y)).normalised()


def advance(
    shots: Sequence[Shot],
    solid: Callable[[Vec], bool],
    fighters: Iterable[Fighter],
    rng: random.Random | None = None,
) -> tuple[list[Shot], list[Landed]]:
    """Move every shot a step; return those still flying, and each hit made.

    A shot stops at a wall (``solid`` says where they are), unless it has a bounce
    left: then it turns off the wall where it is, as a ball off a cushion, and
    :attr:`Shot.bounced` counts it. It stops at the end of its range too, or once it
    has landed on more fighters than it pierces. It lands on any living
    fighter of another team that it touches, once; a guarded one stops it too. Crits
    are rolled from ``rng``, the game's own random (none without it).
    """
    targets = list(fighters)
    flying: list[Shot] = []
    landed: list[Landed] = []
    for shot in shots:
        if not shot.fly(solid):
            continue
        for fighter in targets:
            if shot.spent:
                break
            if not _touches(shot, fighter):
                continue
            shot.struck.add(id(fighter))
            damage, crit = critical(shot.damage, shot.crit_chance, rng)
            had, shielded = fighter.health, fighter.shielded
            if hurt(
                fighter, damage, shot.knock(), guard=shot.guard, stun=shot.stun,
                penetration=shot.penetration, burn=shot.burn,
            ):  # fmt: skip
                landed.append(Landed(shot, fighter, crit, had - fighter.health, shielded))
        if not shot.spent:
            flying.append(shot)
    return flying, landed


def _touches(shot: Shot, fighter: Fighter) -> bool:
    if not fighter.alive or id(fighter) in shot.struck:
        return False
    if shot.team and fighter.team == shot.team:
        return False
    reach = shot.radius + fighter.body.radius
    return (fighter.body.position - shot.position).length < reach


def _turned(way: Vec, angle: float) -> Vec:
    """Return ``way`` turned by ``angle`` radians."""
    cos, sin = math.cos(angle), math.sin(angle)
    return Vec(way.x * cos - way.y * sin, way.x * sin + way.y * cos)
