"""Sprite sheets and animations, read from the files art tools export (no toolkit).

A :class:`Frame` is a rectangle of pixels on a sheet (a PNG file); an
:class:`Animation` is frames shown in turn, each for its own time. An
:class:`Atlas` names a sheet's frames and animations. It can be read from:

* the JSON that Aseprite and TexturePacker export (:func:`read_atlas_json`), in
  either layout (``frames`` as a list or as a table), with Aseprite's tags as
  animations;
* a sheet of equal cells, such as Piskel exports (:func:`grid`);
* a tile list of ``name x y width height [frames]`` lines, as the 0x72 dungeon
  tileset ships (:func:`read_tile_list`): a name with frames is an animation
  whose frames sit side by side.

Drawing code passes a frame to :meth:`sketchkit.sketch.Sketch.sprite`; a back end
loads the sheet. Animations are timed in seconds of the game's own time (such as
``arcadekit``'s ``game.seconds``), so a replayed game animates the same.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

DEFAULT_SECONDS = 0.1
"""How long a frame shows when its file doesn't say."""
EPSILON = 1e-9
"""Seconds within this of a frame's end count as the next frame (sums of tenths aren't exact)."""


class Frame(NamedTuple):
    """A rectangle of pixels on the sheet at ``sheet`` (a file's path, as text)."""

    sheet: str
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Animation:
    """Frames shown in turn, each for its own seconds; looping, or stopping on the last."""

    frames: tuple[Frame, ...]
    seconds: tuple[float, ...]
    loop: bool = True

    def __post_init__(self) -> None:
        """Check there's a time for each frame, and every time is above 0.

        Raises:
            ValueError: if not.
        """
        if not self.frames or len(self.frames) != len(self.seconds):
            raise ValueError("an animation needs a time for each of its frames")
        if any(time <= 0 for time in self.seconds):
            raise ValueError("each frame must show for some time")

    @classmethod
    def even(
        cls, frames: Sequence[Frame], seconds: float = DEFAULT_SECONDS, *, loop: bool = True
    ) -> Animation:
        """Return ``frames`` each shown for ``seconds``."""
        return cls(tuple(frames), (seconds,) * len(frames), loop)

    @property
    def length(self) -> float:
        """Return the seconds one time through takes."""
        return sum(self.seconds)

    def at(self, seconds: float) -> Frame:
        """Return the frame showing ``seconds`` after the animation began."""
        if seconds < 0:
            return self.frames[0]
        if self.loop:
            seconds %= self.length
        elif seconds >= self.length:
            return self.frames[-1]
        end = 0.0
        for frame, time in zip(self.frames, self.seconds, strict=True):
            end += time
            if seconds < end - EPSILON:
                return frame
        return self.frames[-1]  # (only reached through rounding)

    def done(self, seconds: float) -> bool:
        """Return whether an animation that doesn't loop has reached its end."""
        return not self.loop and seconds >= self.length


@dataclass(frozen=True)
class Atlas:
    """A sheet's frames and animations, by name."""

    frames: Mapping[str, Frame] = field(default_factory=dict)
    animations: Mapping[str, Animation] = field(default_factory=dict)

    def frame(self, name: str) -> Frame:
        """Return the frame called ``name``.

        Raises:
            KeyError: if there's none.
        """
        return self.frames[name]

    def animation(self, name: str) -> Animation:
        """Return the animation called ``name``.

        Raises:
            KeyError: if there's none.
        """
        return self.animations[name]

    def merged(self, other: Atlas) -> Atlas:
        """Return this atlas with ``other``'s frames and animations added (``other`` wins)."""
        return Atlas({**self.frames, **other.frames}, {**self.animations, **other.animations})


def grid(
    sheet: Path | str,
    cell_width: int,
    cell_height: int,
    columns: int,
    rows: int = 1,
    *,
    count: int | None = None,
) -> list[Frame]:
    """Return the frames of a sheet of equal cells, row by row (the first ``count``, if given)."""
    name = Path(sheet).as_posix()
    frames = [
        Frame(name, column * cell_width, row * cell_height, cell_width, cell_height)
        for row in range(rows)
        for column in range(columns)
    ]
    return frames if count is None else frames[:count]


def read_atlas_json(path: Path) -> Atlas:
    """Read the JSON Aseprite or TexturePacker exports beside its sheet.

    The sheet is ``meta.image``, beside the JSON file. Each frame is named by its
    file name less ``.png`` (and less ``.aseprite``); each of Aseprite's tags
    (``meta.frameTags``) is an animation of the frames from ``from`` to ``to``, in
    order (``pingpong`` goes there and back), timed by each frame's ``duration``.

    Raises:
        ValueError: if the file isn't such JSON.
    """
    try:
        data = json.loads(path.read_text("utf-8"))
        meta = data["meta"]
        sheet = (path.parent / str(meta["image"])).as_posix()
        entries = _entries(data["frames"])
        names, frames, seconds = [], {}, []
        for name, entry in entries:
            box = entry["frame"]
            plain = _plain_name(name)
            names.append(plain)
            x, y, width, height = (int(box[key]) for key in ("x", "y", "w", "h"))
            frames[plain] = Frame(sheet, x, y, width, height)
            seconds.append(float(entry.get("duration", DEFAULT_SECONDS * 1000)) / 1000)
        animations = {
            str(tag["name"]): _tagged(tag, [frames[n] for n in names], seconds)
            for tag in meta.get("frameTags", [])
        }
    except (KeyError, TypeError, IndexError, json.JSONDecodeError) as error:
        raise ValueError(f"{path.name} isn't a sprite sheet's JSON ({error})") from error
    return Atlas(frames, animations)


def _entries(frames: Any) -> list[tuple[str, Mapping[str, Any]]]:
    if isinstance(frames, dict):
        return [(str(name), entry) for name, entry in frames.items()]
    return [(str(entry["filename"]), entry) for entry in frames]


def _plain_name(name: str) -> str:
    for ending in (".png", ".aseprite"):
        name = name.removesuffix(ending)
    return name


def _tagged(tag: Mapping[str, Any], frames: list[Frame], seconds: list[float]) -> Animation:
    first, last = int(tag["from"]), int(tag["to"])
    order = list(range(first, last + 1))
    direction = str(tag.get("direction", "forward"))
    if direction == "reverse":
        order.reverse()
    elif direction == "pingpong":
        order += order[-2:0:-1]
    return Animation(tuple(frames[i] for i in order), tuple(seconds[i] for i in order))


def read_tile_list(text: str, sheet: Path | str, seconds: float = DEFAULT_SECONDS) -> Atlas:
    """Read a tile list: ``name x y width height [frames]`` a line, for the sheet at ``sheet``.

    A line without frames is one frame. A line with frames is an animation of that
    many frames side by side from (x, y), each also a frame named ``name_f0``,
    ``name_f1``...; a name ending ``_anim`` is also known without it. Blank lines
    are skipped.

    Raises:
        ValueError: for a line that isn't a name and four or five whole numbers.
    """
    image = Path(sheet).as_posix()
    frames: dict[str, Frame] = {}
    animations: dict[str, Animation] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        parts = line.split()
        if not parts:
            continue
        if len(parts) not in (5, 6) or not all(part.isdigit() for part in parts[1:]):
            raise ValueError(f"line {number} isn't a name and its place: {line!r}")
        name, (x, y, width, height, *rest) = parts[0], map(int, parts[1:])
        if not rest:
            frames[name] = Frame(image, x, y, width, height)
            continue
        cells = [Frame(image, x + i * width, y, width, height) for i in range(rest[0])]
        for i, cell in enumerate(cells):
            frames[f"{name}_f{i}"] = cell
        frames.setdefault(name, cells[0])
        animation = Animation.even(cells, seconds)
        animations[name] = animation
        if name.endswith("_anim"):
            animations.setdefault(name.removesuffix("_anim"), animation)
    return Atlas(frames, animations)
