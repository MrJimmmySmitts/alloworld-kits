"""Goo balls in a round jar: soft blobs that wobble, bounce and merge, but never split.

Each :class:`Blob` is a ball of particles held to its own shape by *shape matching*
(Müller, Heidelberger, Teschner and Gross, "Meshless deformations based on shape
matching", 2005). Each step, every blob's best fit of its round rest shape to where its
particles are now (turned, and squashed as far as it may) is found, and each particle
is pulled towards its place in that fit. However far a blob is pulled or flung, it
springs back to one ball.

Its :class:`Goo` says how: how heavy it is, how firmly it springs back, how far it stays
squashed, how gloopy (its wobble damped), how bouncy, and how it grips. Particles of
different blobs collide, and so do particles and the jar's round wall. The game moves
the jar (:attr:`Jar.shove`: the goo feels the jar speeding up, the other way), lets the
player drag a blob (:attr:`Jar.grab`), and says when two blobs merge
(:meth:`Jar.merge`: they draw together into one ball) or one is taken out
(:meth:`Jar.remove`). What may merge is the game's rule.

A blob holds ``units`` of goo (a droplet picked up is one) and its ``kinds``: what the
game calls the goo, one a kind merged in. Units are the jar's; a step is a 120th of a
second. No toolkit, and nothing random.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, fields

SPACING = 0.2
"""How far apart a blob's particles sit at rest."""
CONTACT = 0.34
"""How near particles of different blobs come."""
PER_UNIT = 36
"""Particles in a unit of goo."""
WALL_GAP = 0.05
RESTING = 0.06
"""Units a step: a particle meeting the wall or another blob slower than this doesn't bounce,
so goo lying still stays still."""
"""How close to the wall a particle's middle comes."""
GRAB_REACH = 1.2
"""How near the pointer the particles it drags are."""
GRAB_PULL = 0.12
"""How hard the pointer drags them: of the way to it, a step."""
GRAB_KEEP = 0.8
"""How much of their own speed the dragged particles keep, a step."""
MOST_SQUISH = 0.95
"""The most a blob stays squashed (at 1 it would never round up again)."""
_GOLDEN = math.pi * (3 - math.sqrt(5))  # the turn between seeds of a sunflower


@dataclass
class Goo:
    """A blob's properties."""

    weight: float = 1.0
    """Times the jar's gravity."""
    firmness: float = 0.2
    """Of the way back to its shape, a step (1: rigid)."""
    squish: float = 0.2
    """How far it stays squashed (0: springs back round; towards 1: putty)."""
    gloop: float = 0.06
    """How much of its wobble is damped, a step."""
    bounce: float = 0.4
    """How much speed it keeps off the wall and other blobs."""
    grip: float = 0.1
    """How much sliding speed it loses there."""

    def mixed(self, other: Goo, share: float) -> Goo:
        """Return this mixed with ``other``, ``share`` (0 to 1) of it being ``other``."""
        return Goo(**{
            f.name: getattr(self, f.name) * (1 - share) + getattr(other, f.name) * share
            for f in fields(Goo)
        })  # fmt: skip


@dataclass
class World:
    """The jar's own settings, for every blob."""

    gravity: float = 0.0045
    """Down, a step."""
    slosh: float = 1.0
    """How much of the jar's speeding up the goo feels."""
    drag: float = 0.0
    """The share of each particle's speed lost a step, as if through air: more settles sooner."""


def disc(count: int) -> list[tuple[float, float]]:
    """Return ``count`` places filling a disc evenly (a sunflower's seeds), about (0, 0)."""
    reach = _reach(count)
    return [
        (reach * math.sqrt((k + 0.5) / count) * math.cos(k * _GOLDEN),
         reach * math.sqrt((k + 0.5) / count) * math.sin(k * _GOLDEN))
        for k in range(count)
    ]  # fmt: skip


def _reach(count: int) -> float:
    return SPACING * math.sqrt(count / math.pi) * 1.05


@dataclass
class Blob:
    """A ball of goo in the jar: its kinds, units, goo, and particles.

    ``members`` are its particles (indices into the jar's); ``rest`` is each one's
    place in its round rest shape, about its middle.
    """

    ident: int
    kinds: tuple[str, ...]
    units: int = 1
    goo: Goo = field(default_factory=Goo)
    members: list[int] = field(default_factory=list)
    rest: list[tuple[float, float]] = field(default_factory=list)
    _qq_inverse: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 1.0)

    @property
    def radius(self) -> float:
        """Return its rest shape's radius."""
        return _reach(len(self.members))

    def shape(self, rest: list[tuple[float, float]]) -> None:
        """Set its rest shape: one place a member, about its middle."""
        self.rest = rest
        a = b = d = 0.0
        for qx, qy in rest:
            a += qx * qx
            b += qx * qy
            d += qy * qy
        det = a * d - b * b
        self._qq_inverse = (d / det, -b / det, -b / det, a / det) if det > 1e-12 else (1, 0, 0, 1)


@dataclass
class Jar:
    """A round jar of ``radius`` holding goo balls. Its middle is at (``radius``, ``radius``)."""

    radius: float
    world: World = field(default_factory=World)
    per_unit: int = PER_UNIT
    x: list[float] = field(default_factory=list)
    y: list[float] = field(default_factory=list)
    vx: list[float] = field(default_factory=list)
    vy: list[float] = field(default_factory=list)
    owner: list[int] = field(default_factory=list)
    """Each particle's blob."""
    blobs: dict[int, Blob] = field(default_factory=dict)
    shove: tuple[float, float] = (0.0, 0.0)
    """A push on every particle, this step (then it's spent)."""
    grab: tuple[float, float] | None = None
    """Where the pointer drags :attr:`grabbed`, if it does."""
    grabbed: int | None = None
    """The blob being dragged."""
    _next: int = 0

    @property
    def count(self) -> int:
        """Return how many particles there are."""
        return len(self.x)

    def pour(self, kind: str, x: float, y: float, goo: Goo | None = None, units: int = 1) -> Blob:
        """Pour in a new ball of ``kind``, its middle at (``x``, ``y``); return it."""
        blob = Blob(self._next, (kind,), units, goo or Goo())
        self._next += 1
        self.blobs[blob.ident] = blob
        rest = disc(self.per_unit * units)
        for qx, qy in rest:
            blob.members.append(self.count)
            px, py = self._inside(x + qx, y + qy)
            self.x.append(px)
            self.y.append(py)
            self.vx.append(0.0)
            self.vy.append(0.0)
            self.owner.append(blob.ident)
        blob.shape(rest)
        return blob

    def remove(self, ident: int) -> Blob:
        """Take the blob ``ident`` out of the jar; return it.

        Raises:
            KeyError: if there's no such blob.
        """
        blob = self.blobs.pop(ident)
        self._discard(set(blob.members))
        if self.grabbed == ident:
            self.grabbed = self.grab = None
        return blob

    def merge(self, a: int, b: int, *, keep: int | None = None) -> Blob:
        """Merge blob ``b`` into ``a``; return the one ball they make.

        Its goo is the two mixed, by their units, and its kinds both theirs. Its rest
        shape is a disc of all their particles laid out in even rings, the nearest the
        middle in the inner ones, each ring in the order its particles are around it
        now, so the two draw together into one ball without crossing it. With ``keep``,
        it keeps no more than that many particles, the nearest their middle (the rest
        are let go), so a merged ball can stay the size of one: its units still count
        both.

        Raises:
            KeyError: if either isn't there.
            ValueError: if they're the same blob.
        """
        if a == b:
            raise ValueError("a blob can't merge with itself")
        first, second = self.blobs[a], self.blobs[b]
        first.goo = first.goo.mixed(second.goo, second.units / (first.units + second.units))
        first.kinds += second.kinds
        first.units += second.units
        first.members += second.members
        for i in second.members:
            self.owner[i] = a
        if keep is not None and len(first.members) > keep:
            cx = sum(self.x[i] for i in first.members) / len(first.members)
            cy = sum(self.y[i] for i in first.members) / len(first.members)
            near = sorted(first.members, key=lambda i: math.hypot(self.x[i] - cx, self.y[i] - cy))
            first.members = sorted(near[: max(keep, 1)])
            self._discard(set(near[max(keep, 1) :]))
        first.shape(self._gathered(first.members))
        del self.blobs[b]
        if self.grabbed == b:
            self.grabbed = a
        return first

    def blob_at(self, x: float, y: float, reach: float = CONTACT) -> int | None:
        """Return the blob with a particle nearest (``x``, ``y``), within ``reach``."""
        best, found = reach * reach, None
        for i in range(self.count):
            d = (self.x[i] - x) ** 2 + (self.y[i] - y) ** 2
            if d < best:
                best, found = d, self.owner[i]
        return found

    def centre(self, ident: int) -> tuple[float, float]:
        """Return the middle of a blob's particles.

        Raises:
            KeyError: if there's no such blob.
        """
        members = self.blobs[ident].members
        n = len(members)
        return sum(self.x[i] for i in members) / n, sum(self.y[i] for i in members) / n

    def _inside(self, x: float, y: float) -> tuple[float, float]:
        r = self.radius
        dx, dy = x - r, y - r
        d = math.hypot(dx, dy)
        most = r - WALL_GAP
        if d <= most:
            return x, y
        return r + dx / d * most, r + dy / d * most

    # ----- a step -----

    def step(self) -> None:
        """Move the goo on a step."""
        x, y, vx, vy = self.x, self.y, self.vx, self.vy
        world = self.world
        sx, sy = self.shove[0] * world.slosh, self.shove[1] * world.slosh
        for blob in self.blobs.values():
            fall = world.gravity * blob.goo.weight
            for i in blob.members:
                vx[i] += sx
                vy[i] += sy + fall
        self._drag()
        for blob in self.blobs.values():
            self._hold(blob)
        for i in range(self.count):
            x[i] += vx[i]
            y[i] += vy[i]
        self._collide()
        self._wall()
        if world.drag > 0:
            keep = 1 - world.drag
            for i in range(self.count):
                vx[i] *= keep
                vy[i] *= keep
        self.shove = (0.0, 0.0)

    def _hold(self, blob: Blob) -> None:
        """Damp the blob's wobble, and pull its particles towards their places in its shape."""
        x, y, vx, vy = self.x, self.y, self.vx, self.vy
        members, rest, goo = blob.members, blob.rest, blob.goo
        n = len(members)
        cx = sum(x[i] for i in members) / n
        cy = sum(y[i] for i in members) / n
        mvx = sum(vx[i] for i in members) / n
        mvy = sum(vy[i] for i in members) / n
        spin = turn = 0.0
        a00 = a01 = a10 = a11 = 0.0
        for k, i in enumerate(members):
            px, py = x[i] - cx, y[i] - cy
            qx, qy = rest[k]
            a00 += px * qx
            a01 += px * qy
            a10 += py * qx
            a11 += py * qy
            spin += px * (vy[i] - mvy) - py * (vx[i] - mvx)
            turn += px * px + py * py
        omega = spin / turn if turn > 1e-12 else 0.0
        gloop = goo.gloop
        for i in members:  # its wobble damped towards moving as one (sliding and turning)
            rvx, rvy = mvx - omega * (y[i] - cy), mvy + omega * (x[i] - cx)
            vx[i] += (rvx - vx[i]) * gloop
            vy[i] += (rvy - vy[i]) * gloop
        angle = math.atan2(a10 - a01, a00 + a11)
        c, s = math.cos(angle), math.sin(angle)
        t00, t01, t10, t11 = c, -s, s, c
        i00, i01, i10, i11 = blob._qq_inverse
        l00, l01 = a00 * i00 + a01 * i10, a00 * i01 + a01 * i11
        l10, l11 = a10 * i00 + a11 * i10, a10 * i01 + a11 * i11
        det = l00 * l11 - l01 * l10
        if goo.squish > 0 and det > 1e-9:  # squashed as far as it may: the best fit, area kept
            scale = 1 / math.sqrt(det)
            b = min(goo.squish, MOST_SQUISH)
            t00 = b * l00 * scale + (1 - b) * t00
            t01 = b * l01 * scale + (1 - b) * t01
            t10 = b * l10 * scale + (1 - b) * t10
            t11 = b * l11 * scale + (1 - b) * t11
        firm = goo.firmness
        for k, i in enumerate(members):
            qx, qy = rest[k]
            vx[i] += (t00 * qx + t01 * qy + cx - x[i]) * firm
            vy[i] += (t10 * qx + t11 * qy + cy - y[i]) * firm

    def _collide(self) -> None:
        """Part particles of different blobs that overlap, bouncing and gripping."""
        cells: dict[tuple[int, int], list[int]] = defaultdict(list)
        x, y, owner = self.x, self.y, self.owner
        for i in range(self.count):
            cells[int(x[i] / CONTACT), int(y[i] / CONTACT)].append(i)
        for (cx, cy), members in cells.items():
            for ox, oy in ((0, 0), (1, 0), (1, 1), (0, 1), (-1, 1)):
                others = cells.get((cx + ox, cy + oy))
                if not others:
                    continue
                same = ox == 0 and oy == 0
                for a, i in enumerate(members):
                    for j in members[a + 1 :] if same else others:
                        if owner[i] != owner[j]:
                            self._touch(i, j)

    def _touch(self, i: int, j: int) -> None:
        x, y, vx, vy = self.x, self.y, self.vx, self.vy
        dx, dy = x[j] - x[i], y[j] - y[i]
        d2 = dx * dx + dy * dy
        if d2 >= CONTACT * CONTACT or d2 < 1e-12:
            return
        d = math.sqrt(d2)
        nx, ny = dx / d, dy / d
        half = (CONTACT - d) / 2
        x[i] -= nx * half
        y[i] -= ny * half
        x[j] += nx * half
        y[j] += ny * half
        gi, gj = self.blobs[self.owner[i]].goo, self.blobs[self.owner[j]].goo
        rvx, rvy = vx[j] - vx[i], vy[j] - vy[i]
        closing = rvx * nx + rvy * ny
        if closing < 0:
            bounce = (gi.bounce + gj.bounce) / 2 if closing < -RESTING else 0.0
            push = -(1 + bounce) * closing / 2
            vx[i] -= push * nx
            vy[i] -= push * ny
            vx[j] += push * nx
            vy[j] += push * ny
        grip = (gi.grip + gj.grip) / 4
        tx, ty = rvx - closing * nx, rvy - closing * ny
        vx[i] += tx * grip
        vy[i] += ty * grip
        vx[j] -= tx * grip
        vy[j] -= ty * grip

    def _wall(self) -> None:
        """Keep each particle inside the round wall, bouncing (and gripping) off it."""
        x, y, vx, vy = self.x, self.y, self.vx, self.vy
        r = self.radius
        most = r - WALL_GAP
        for blob in self.blobs.values():
            bounce, grip = blob.goo.bounce, blob.goo.grip
            for i in blob.members:
                dx, dy = x[i] - r, y[i] - r
                d = math.hypot(dx, dy)
                if d <= most:
                    continue
                nx, ny = dx / d, dy / d
                x[i] = r + nx * most
                y[i] = r + ny * most
                out = vx[i] * nx + vy[i] * ny
                if out > 0:
                    back = 1 + (bounce if out > RESTING else 0.0)
                    vx[i] -= back * out * nx
                    vy[i] -= back * out * ny
                    along = vx[i] * -ny + vy[i] * nx
                    vx[i] -= along * -ny * grip
                    vy[i] -= along * nx * grip

    def _drag(self) -> None:
        """Pull the grabbed blob's particles near the pointer towards it."""
        if self.grab is None or self.grabbed is None:
            return
        gx, gy = self.grab
        x, y, vx, vy = self.x, self.y, self.vx, self.vy
        for i in self.blobs[self.grabbed].members:
            dx, dy = gx - x[i], gy - y[i]
            d = math.hypot(dx, dy)
            if d < GRAB_REACH:
                pull = GRAB_PULL * (1 - d / GRAB_REACH)
                vx[i] = vx[i] * GRAB_KEEP + dx * pull
                vy[i] = vy[i] * GRAB_KEEP + dy * pull

    def _discard(self, gone: set[int]) -> None:
        """Take the particles ``gone`` out, renumbering the rest and every blob's members."""
        keep = [i for i in range(self.count) if i not in gone]
        moved = {old: new for new, old in enumerate(keep)}
        self.x = [self.x[i] for i in keep]
        self.y = [self.y[i] for i in keep]
        self.vx = [self.vx[i] for i in keep]
        self.vy = [self.vy[i] for i in keep]
        self.owner = [self.owner[i] for i in keep]
        for other in self.blobs.values():
            other.members = [moved[i] for i in other.members if i in moved]

    def _gathered(self, members: list[int]) -> list[tuple[float, float]]:
        """Return a disc for ``members``, laid out in even rings (see :meth:`merge`)."""
        n = len(members)
        cx = sum(self.x[i] for i in members) / n
        cy = sum(self.y[i] for i in members) / n
        reach = _reach(n)

        def out(k: int) -> float:
            return math.hypot(self.x[members[k]] - cx, self.y[members[k]] - cy)

        def around(k: int) -> float:
            return math.atan2(self.y[members[k]] - cy, self.x[members[k]] - cx)

        rings: dict[int, list[tuple[int, float]]] = defaultdict(list)
        for rank, k in enumerate(sorted(range(n), key=out)):
            r = reach * math.sqrt((rank + 0.5) / n)
            rings[int(r / SPACING)].append((k, r))
        rest = [(0.0, 0.0)] * n
        for ring in rings.values():
            ring.sort(key=lambda entry: around(entry[0]))
            start = around(ring[0][0])
            for m, (k, r) in enumerate(ring):
                angle = start + math.tau * m / len(ring)
                rest[k] = (r * math.cos(angle), r * math.sin(angle))
        return rest
