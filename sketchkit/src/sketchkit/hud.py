r"""A heads-up display: the pieces drawn over play, in a game's units, on any sketch.

* :func:`gauge` - a bar filled as far as a value goes towards its most, with the count
  on it: health, ammo, charge, experience.
* :func:`pips` - a row of small squares, coloured one by one: hearts, a foe's health.
* :func:`tally` - a dot and a count beside it (``12`` or ``12/20``): ammo, keys, coins.
* :func:`prompt` - a small bubble saying what a key does (``[E] Open``), or only words.
* :func:`minimap` - a floor's rooms as squares: the ones seen, which is here, which are
  cleared, the ones beside them still unseen, and marks (the boss's, the treasure's).
* :func:`card` - a panel to pick: a title, a tag (its rarity), and words wrapped to
  fit; laid in a :func:`row` (which :func:`hit` finds a click in), over play
  :func:`shade`\ d behind them: the level-up choice of three.

Text isn't measured (a sketch can't), so widths go by :data:`LETTER`, a letter's
rough width for its height. Colours default to the palette's, and every piece takes
its own. No toolkit.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping

from sketchkit.sketch import XY, Area, Sketch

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
    segments: int = 1,
    part: str | None = None,
) -> None:
    """Draw a bar from (``x``, ``y``), filled as far as ``value`` goes towards ``most``.

    It says ``value/most`` on it, or ``words`` (``""``: nothing). Split into
    ``segments`` (cores, hearts' worth), each holds an equal share of ``most``, a
    small gap apart; one only partly filled is drawn ``part`` (default: ``fill``).
    """
    colours = sketch.colours
    radius = height / 4
    full_fill = fill or colours.green
    count = max(segments, 1)
    gap = radius if count > 1 else 0.0
    each = (width - gap * (count - 1)) / count
    share = max(0.0, min(1.0, value / most)) if most > 0 else 0.0
    for n in range(count):
        left = x + n * (each + gap)
        sketch.box(left, y, each, height, fill=back or colours.faint, radius=radius)
        filled = max(0.0, min(1.0, share * count - n))
        if filled > 0:
            colour = full_fill if filled >= 1 else (part or full_fill)
            sketch.box(left, y, each * filled, height, fill=colour, radius=radius)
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


def pop(
    sketch: Sketch,
    x: float,
    y: float,
    words: str,
    age: float,
    *,
    colour: str | None = None,
    height: float = 0.45,
    rise: float = 0.8,
) -> None:
    """Write ``words`` risen from (``x``, ``y``) by ``age`` (0 to 1) of ``rise``, shrinking.

    For :class:`arcadekit.pops.Pop` (a crit, a damage number): bold, in ``colour``
    (default: amber), ``height`` tall to start and two thirds of that at its end.
    """
    share = max(0.0, min(1.0, age))
    points = sketch.points(height * TEXT * (1 - share / 3))
    shade = colour or sketch.colours.amber
    sketch.text(x, y - rise * share, words, colour=shade, points=points, bold=True)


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


def row(x: float, y: float, width: float, height: float, *, count: int, gap: float) -> list[Area]:
    """Return ``count`` equal areas across ``width`` from (``x``, ``y``), ``gap`` apart."""
    if count <= 0:
        return []
    each = (width - gap * (count - 1)) / count
    return [
        (x + n * (each + gap), y, x + n * (each + gap) + each, y + height) for n in range(count)
    ]


def hit(areas: Iterable[Area], x: float, y: float) -> int | None:
    """Return which of ``areas`` (left, top, right, bottom) holds (``x``, ``y``), if one does."""
    for index, (left, top, right, bottom) in enumerate(areas):
        if left <= x <= right and top <= y <= bottom:
            return index
    return None


def shade(
    sketch: Sketch,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    colour: str | None = None,
    opacity: float = 0.7,
) -> None:
    """Cover an area with ``colour`` (the palette's shadow) at ``opacity``, to set it back."""
    base = (colour or sketch.colours.shadow).lstrip("#")[-6:]
    alpha = round(max(0.0, min(1.0, opacity)) * 255)
    sketch.box(x, y, width, height, fill=f"#{alpha:02X}{base}")


def card(
    sketch: Sketch,
    area: Area,
    title: str,
    words: str = "",
    *,
    tag: str = "",
    accent: str | None = None,
    chosen: bool = False,
    size: float = 0.36,
) -> None:
    """Draw a panel in ``area``: ``title``, then ``tag`` in ``accent``, then ``words`` wrapped.

    A ``chosen`` one is outlined in ``accent`` (the palette's primary) and lifted a
    little. ``size`` is the title's height; the rest is smaller.
    """
    colours = sketch.colours
    left, top, right, bottom = area
    accent = accent or colours.primary
    lift = size * 0.25 if chosen else 0.0
    top, bottom = top - lift, bottom - lift
    width, height = right - left, bottom - top
    radius = size * 0.4
    sketch.box(left, top, width, height, fill=colours.raised, line=colours.border, radius=radius)
    if chosen:
        inset = size * 0.12
        sketch.box(
            left + inset, top + inset, width - 2 * inset, height - 2 * inset,
            line=accent, radius=radius,
        )  # fmt: skip
        sketch.box(left, top, width, height, line=accent, radius=radius)
    middle = left + width / 2
    across = top + size * 1.2
    sketch.text(middle, across, title, points=sketch.points(size * TEXT * 1.2), bold=True)
    small = size * 0.75
    if tag:
        across += size * 1.1
        sketch.text(middle, across, tag, colour=accent, points=sketch.points(small * TEXT))
    across += size * 0.6
    chars = max(int((width - size) / (LETTER * small * TEXT)), 1)
    for line in wrap(words, chars):
        across += small * 1.1
        if across > bottom - small * 0.3:
            break
        sketch.text(middle, across, line, colour=colours.muted, points=sketch.points(small * TEXT))


def wrap(words: str, chars: int) -> list[str]:
    """Return ``words`` in lines of about ``chars`` letters, broken between words."""
    lines: list[str] = []
    line = ""
    for word in words.split():
        if line and len(line) + 1 + len(word) > chars:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}" if line else word
    if line:
        lines.append(line)
    return lines
