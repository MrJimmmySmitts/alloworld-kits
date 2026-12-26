"""How a tower defence looks until a game has its own art: a :class:`DefenceLook` (no toolkit).

Plain shapes, each told apart by more than its colour: a tower has its initial on it and a pip
for each tier, and an arrowhead over it while another strengthens it; a foe, the hits left in
it, a thick rim if it shrugs some harm off and a hollow one if it's hidden. A game draws its
own by inheriting from it, and saying only what looks different.
"""

from __future__ import annotations

import itertools
import math
from typing import TYPE_CHECKING, Any

from arcadekit.flashes import Flash
from arcadekit.vector import Vec
from defensekit.aiding import helped
from defensekit.battle import Flies
from defensekit.foes import Foe
from defensekit.missiles import Missile
from defensekit.stats import Stats
from defensekit.towers import Kind, Tower
from defensekit.traps import Trap
from sketchkit.palette import Palette, mix
from sketchkit.sketch import Sketch

if TYPE_CHECKING:
    from defensekit.playing import DefenceGame

FOE = 0.36
PIP = 0.08
KEEP = 0.8
"""How big what's defended is drawn."""


class DefenceLook:
    """How everything on the field is drawn."""

    # ----- its colours -----

    def grass(self, colours: Palette) -> str:
        """Return the field's colour."""
        return mix(colours.surface, colours.green, 0.07)

    def road(self, colours: Palette) -> str:
        """Return the road's."""
        return mix(colours.track, colours.amber, 0.16)

    def of_kind(self, game: DefenceGame[Any], kind: Kind[Any], colours: Palette) -> str:
        """Return the colour of a ``kind`` of tower."""
        hues = (colours.red, colours.green, colours.purple, colours.amber, colours.primary)
        return hues[list(game.setup.kinds).index(kind) % len(hues)]

    # ----- all of it -----

    def draw(self, sketch: Sketch, game: DefenceGame[Any]) -> None:
        """Draw the field, and everyone on it."""
        battle = game.battle
        self.ground(sketch, game)
        for trap in battle.traps:
            self.trap(sketch, game, trap)
        for foe in sorted(battle.horde.foes, key=lambda foe: foe.distance):
            self.foe(sketch, game, foe)
        self.keep(sketch, game)
        if game.picked is not None:  # (under every tower, so none is crossed out)
            self.links(sketch, game, game.picked.stats, game.picked.position)
        if game.ghost is not None and game.placing is not None:
            self.links(sketch, game, game.placing.base, game.ghost)
        for tower in battle.towers:
            if tower is game.picked:
                reach = tower.stats.reach
                sketch.circle(tower.position, reach, line=sketch.colours.primary)
            self.tower(sketch, game, tower)
        for thing in battle.flying:
            self.flying(sketch, game, thing)
        for flash in battle.flashes:
            self.flash(sketch, game, flash)
        if game.ghost is not None and game.placing is not None:
            fits = battle.blocked(game.placing, game.ghost) is None
            self.ghost(sketch, game, game.placing, game.ghost, fits=fits)

    # ----- each thing -----

    def ground(self, sketch: Sketch, game: DefenceGame[Any]) -> None:
        """Draw the field and the road across it."""
        colours, field = sketch.colours, game.battle.field
        box = game.frame.field.sides
        sketch.box(*box, fill=self.grass(colours), line=colours.border, radius=0.3)
        for width, colour in (
            (field.road + 0.16, mix(colours.border, colours.amber, 0.2)),
            (field.road, self.road(colours)),
        ):
            # (a line's ends are round, so the first starts half its width in, off a square end
            #  that stops at the field's edge)
            begins, way = field.track.points[0], field.track.heading(0.0)
            inside, side = begins + way * (width / 2), way.perpendicular() * (width / 2)
            square = [begins + side, inside + side, inside - side, begins - side]
            sketch.shape(square, fill=colour)
            for a, b in itertools.pairwise((inside, *field.track.points[1:])):
                sketch.line(a, b, colour=colour, width=sketch.pixels(width))
            for corner in field.track.points[1:-1]:
                sketch.circle(corner, width / 2, fill=colour)

    def keep(self, sketch: Sketch, game: DefenceGame[Any]) -> None:
        """Draw what's defended, at the road's end, with the lives left."""
        colours, end = sketch.colours, game.battle.track.end
        sketch.circle(end, KEEP, fill=colours.raised, line=colours.primary)
        sketch.text(end.x, end.y, str(game.lives), points=sketch.points(0.55), bold=True)

    def tower(self, sketch: Sketch, game: DefenceGame[Any], tower: Tower[Any]) -> None:
        """Draw a tower that stands."""
        self.shape(sketch, tower.kind, tower.position, tower.facing,
                   self.of_kind(game, tower.kind, sketch.colours))  # fmt: skip
        for n in range(tower.tiers):
            across = (n - (tower.tiers - 1) / 2) * PIP * 2.6
            spot = tower.position + Vec(across, tower.radius + 0.1)
            sketch.circle(spot, PIP, fill=sketch.colours.primary)
        if tower.aided:
            top = tower.position + Vec(0.0, -tower.radius - 0.22)
            for side in (-0.16, 0.16):
                sketch.line(top, top + Vec(side, 0.14), colour=sketch.colours.text,
                            width=sketch.pixels(0.08))  # fmt: skip

    def links(self, sketch: Sketch, game: DefenceGame[Any], stats: Stats, spot: Vec) -> None:
        """Draw a line to each tower that one with ``stats`` at ``spot`` strengthens, or would."""
        for tower in helped(stats, spot, game.battle.towers):
            sketch.line(spot, tower.position, colour=sketch.colours.primary,
                        width=sketch.pixels(0.07))  # fmt: skip

    def shape(self, sketch: Sketch, kind: Kind[Any], spot: Vec, facing: Vec, colour: str) -> None:
        """Draw a tower of ``kind`` at ``spot``, facing ``facing``."""
        colours, size = sketch.colours, kind.radius * 0.8
        if kind.aims:
            end = spot + facing * (kind.radius * 1.15)
            sketch.line(spot, end, colour=colour, width=sketch.pixels(0.2))
        sketch.circle(spot, size, fill=mix(colour, colours.surface, 0.55), line=colour)
        points = sketch.points(size * 1.1)
        sketch.text(spot.x, spot.y, kind.name[:1], points=points, bold=True)

    def ghost(
        self, sketch: Sketch, game: DefenceGame[Any], kind: Kind[Any], spot: Vec, *, fits: bool
    ) -> None:
        """Draw the tower being placed where it would go, and how far it would reach."""
        colours = sketch.colours
        sketch.circle(spot, kind.base.reach, line=colours.green if fits else colours.red)
        if not fits:
            sketch.circle(spot, kind.radius, line=colours.red)
        colour = mix(self.of_kind(game, kind, colours), self.grass(colours), 0.5)
        self.shape(sketch, kind, spot, Vec(0.0, 1.0), colour)

    def foe(self, sketch: Sketch, game: DefenceGame[Any], foe: Foe) -> None:
        """Draw a foe on the road."""
        colours, rank, spot = sketch.colours, foe.rank, foe.position
        left = game.battle.horde.strength(foe)
        size = FOE * min(1.0 + math.log10(max(left, 1)) * 0.35, 2.2)
        ranks = list(game.setup.ladder.ranks)
        hue = mix(colours.amber, colours.red, ranks.index(rank.key) / max(len(ranks) - 1, 1))
        fill = self.road(colours) if rank.hidden else mix(hue, colours.surface, 0.25)
        slowed = mix(colours.green, colours.purple, 0.5) if foe.slowed else hue
        sketch.circle(spot, size, fill=fill, line=slowed)
        if rank.shrugs:
            sketch.circle(spot, size + 0.07, line=colours.text)
        sketch.text(spot.x, spot.y, str(left), points=sketch.points(size * 0.95), bold=True)
        if foe.stunned:
            self.stars(sketch, game, spot, size)

    def stars(self, sketch: Sketch, game: DefenceGame[Any], spot: Vec, size: float) -> None:
        """Draw the stars going round one that's stunned, ``size`` across at ``spot``."""
        for n in range(3):
            angle = game.ticks * 0.08 + n * math.tau / 3
            star = spot + Vec(math.cos(angle), math.sin(angle)) * (size + 0.12)
            sketch.circle(star, 0.06, fill=sketch.colours.amber)

    def trap(self, sketch: Sketch, game: DefenceGame[Any], trap: Trap) -> None:
        """Draw a trap on the road, with fewer spikes the fewer foes it has left."""
        del game
        colours, spikes = sketch.colours, min(trap.foes, 6)
        sketch.circle(trap.position, 0.3, fill=mix(colours.green, self.grass(colours), 0.4),
                      line=colours.green)  # fmt: skip
        for n in range(spikes):
            angle = n * math.tau / spikes
            way = Vec(math.cos(angle), math.sin(angle))
            sketch.line(trap.position + way * 0.12, trap.position + way * 0.38,
                        colour=colours.green, width=sketch.pixels(0.06))  # fmt: skip

    def flying(self, sketch: Sketch, game: DefenceGame[Any], thing: Flies) -> None:
        """Draw something in the air (a game's own kinds of thing are its own to draw)."""
        del game
        if isinstance(thing, Missile):
            colours, size = sketch.colours, 0.2 if thing.burst else 0.15
            sketch.circle(thing.position, size, fill=colours.amber, line=colours.red)

    def flash(self, sketch: Sketch, game: DefenceGame[Any], flash: Flash) -> None:
        """Draw a flash: a line through its points, or a ring that spreads from its one."""
        del game
        colours = sketch.colours
        if len(flash.points) > 1:
            for a, b in itertools.pairwise(flash.points):
                sketch.line(a, b, colour=colours.purple, width=sketch.pixels(0.16))
                sketch.line(a, b, colour=colours.text, width=sketch.pixels(0.05))
        else:
            sketch.circle(flash.points[0], flash.size * flash.age, line=colours.primary)
