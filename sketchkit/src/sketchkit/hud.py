"""A heads-up display: the pieces drawn over play, in a game's units, on any sketch.

* :func:`gauge` - a bar filled as far as a value goes towards its most, with the count
  on it: health, ammo, charge, experience.
* :func:`pips` - a row of small squares, coloured one by one: hearts, a foe's health.
* :func:`tally` - a dot and a count beside it (``12`` or ``12/20``): ammo, keys, coins.
* :func:`prompt` - a small bubble saying what a key does (``[E] Open``), or only words.
* :func:`minimap` - a floor's rooms as squares: the ones seen, which is here, which are
  cleared, the ones beside them still unseen, and marks (the boss's, the treasure's).

Text isn't measured (a sketch can't), so widths go by :data:`LETTER`, a letter's
rough width for its height. Colours default to the palette's, and every piece takes
its own. No toolkit.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping

from sketchkit.sketch import XY, Sketch

Cell = tuple[int, int]
LETTER = 0.62
"""About how wide a letter is, as a share of the text's height."""
TEXT = 0.62
"""How tall a piece's text is, as a share of the piece's height."""


def gauge(
    sketch: Sketch,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    value: float,
    most: float,
    fill: str | None = None,
    back: str | None = None,
    words: str | None = None,
) -> None:
    """Draw a bar from (``x``, ``y``), filled as far as ``value`` goes towards ``most``.

    It says ``value/most`` on it, or ``words`` (``""``: nothing).
    """
    colours = sketch.colours
    radius = height / 4
    sketch.box(x, y, width, height, fill=back or colours.faint, radius=radius)
    share = max(0.0, min(1.0, value / most)) if most > 0 else 0.0
    if share > 0:
        sketch.box(x, y, width * share, height, fill=fill or colours.green, radius=radius)
    said = f"{value:g}/{most:g}" if words is None else words
    if said:
        points = sketch.points(height * TEXT)
        sketch.text(x + width / 2, y + height / 2, said, points=points, bold=True)


def pips(
    sketch: Sketch,
    x: float,
    y: float,
    count: int,
    colour_of: Callable[[int], str | None],
    *,
    size: float = 0.14,
    centred: bool = True,
) -> None:
    """Draw ``count`` pips in a row at ``y``, centred on ``x`` (or from it); each its colour.

    ``colour_of(n)`` gives the ``n``-th pip's colour, from the left (``None``: the
    palette's faint, for one used up).
    """
    left = x - count * size / 2 if centred else x
    for n in range(count):
        colour = colour_of(n) or sketch.colours.faint
        sketch.box(left + n * size, y, size * 0.8, size * 0.8, fill=colour)


def tally(
    sketch: Sketch,
    x: float,
    y: float,
    value: int,
    most: int | None = None,
    *,
    height: float = 0.4,
    dot: str | None = None,
    colour: str | None = None,
) -> None:
    """Draw a dot from (``x``, ``y``) and the count beside it, ``height`` tall."""
    colours = sketch.colours
    middle = y + height / 2
    sketch.circle(XY(x + height / 2, middle), height * 0.4, fill=dot or colours.amber)
    words = str(value) if most is None else f"{value}/{most}"
    width = len(words) * LETTER * height * TEXT
    points = sketch.points(height * TEXT)
    sketch.text(x + height * 1.15 + width / 2, middle, words, colour=colour, points=points)


def prompt(
    sketch: Sketch,
    x: float,
    y: float,
    words: str,
    key: str = "",
    *,
    height: float = 0.42,
    dim: bool = False,
) -> None:
    """Draw a bubble centred on (``x``, ``y``): ``key`` in a badge (if any), then ``words``.

    ``dim`` writes the words faintly: something that can't be done yet (``Locked``).
    """
    colours = sketch.colours
    letter = LETTER * height * TEXT
    pad = height * 0.6
    badge = len(key) * letter + height * 0.5 if key else 0.0
    gap = height * 0.25 if key else 0.0
    width = pad + badge + gap + len(words) * letter + pad
    left, top = x - width / 2, y - height / 2
    radius = height / 4
    sketch.box(left, top, width, height, fill=colours.raised, line=colours.border, radius=radius)
    points = sketch.points(height * TEXT)
    across = left + pad
    if key:
        inset = height * 0.14
        sketch.box(
            across, top + inset, badge, height - 2 * inset, fill=colours.amber, radius=radius
        )
        sketch.text(across + badge / 2, y, key, colour=colours.bg, points=points, bold=True)
        across += badge + gap
    colour = colours.muted if dim else colours.text
    sketch.text(across + len(words) * letter / 2, y, words, colour=colour, points=points)


def minimap(
    sketch: Sketch,
    x: float,
    y: float,
    rooms: Collection[Cell],
    *,
    here: Cell,
    seen: Collection[Cell],
    cleared: Collection[Cell] = (),
    marks: Mapping[Cell, str] | None = None,
    cell: float = 0.4,
    gap: float = 0.1,
) -> None:
    """Draw a floor's rooms from (``x``, ``y``), a square of ``cell`` each, ``gap`` apart.

    Only the rooms ``seen`` are drawn, and the rooms beside them as outlines (there's
    a door that way); the room ``here`` stands out, the ``cleared`` ones are filled.
    ``marks`` puts a dot of its colour on a room drawn (the boss's, the treasure's).
    The map's top left is the top left of its rooms' grid.
    """
    if not rooms:
        return
    colours = sketch.colours
    left = min(room[0] for room in rooms)
    top = min(room[1] for room in rooms)
    seen_set = set(seen)
    beside = {room for room in rooms if room not in seen_set and _beside(room, seen_set)}
    step = cell + gap
    for room in sorted(seen_set | beside):
        if room not in rooms:
            continue
        rx, ry = x + (room[0] - left) * step, y + (room[1] - top) * step
        if room == here:
            sketch.box(rx, ry, cell, cell, fill=colours.primary, radius=cell / 6)
        elif room in beside:
            sketch.box(rx, ry, cell, cell, line=colours.muted, radius=cell / 6)
        elif room in cleared:
            sketch.box(rx, ry, cell, cell, fill=colours.muted, radius=cell / 6)
        else:
            sketch.box(
                rx, ry, cell, cell, fill=colours.faint, line=colours.border, radius=cell / 6
            )
        mark = (marks or {}).get(room)
        if mark is not None:
            sketch.circle(XY(rx + cell / 2, ry + cell / 2), cell / 5, fill=mark)


def _beside(room: Cell, rooms: Iterable[Cell]) -> bool:
    """Return whether ``room`` is next to one of ``rooms``, across a side."""
    return any(abs(room[0] - x) + abs(room[1] - y) == 1 for x, y in rooms)
