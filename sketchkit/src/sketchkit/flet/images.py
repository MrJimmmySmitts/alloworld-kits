"""Sprites made ready for a Flet canvas: cut from their sheet, flipped and scaled (Pillow).

Flet's canvas draws a whole image into a box, smoothing it as it scales, and
can't cut a frame from a sheet. So each sprite is cut, flipped and scaled here to
the whole pixels it takes on screen (keeping pixel art crisp unless asked to
smooth it), as PNG bytes for a ``canvas.Image``. Sheets and the sprites made
from them are kept, so a sprite drawn every frame is made once.
"""

from __future__ import annotations

import io
from functools import lru_cache

from PIL import Image

MOST_KEPT = 2048
"""Sprites kept ready, at the sizes they were drawn (a frame at a new size is another)."""


@lru_cache(maxsize=64)
def sheet(path: str) -> Image.Image | None:
    """Return the sheet at ``path`` in RGBA, read the first time; ``None`` if it can't be."""
    try:
        with Image.open(path) as image:
            return image.convert("RGBA")
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=MOST_KEPT)
def sprite_png(
    path: str,
    box: tuple[int, int, int, int],
    size: tuple[int, int],
    *,
    flip: bool = False,
    smooth: bool = False,
) -> bytes | None:
    """Return the PNG of the ``box`` (x, y, width, height) of the sheet at ``path``.

    It's scaled to ``size`` pixels (crisp, unless ``smooth``) and mirrored if
    ``flip``; ``None`` if the sheet can't be read.
    """
    image = sheet(path)
    if image is None:
        return None
    x, y, width, height = box
    cut = image.crop((x, y, x + width, y + height))
    if flip:
        cut = cut.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    wide, tall = max(size[0], 1), max(size[1], 1)
    if (wide, tall) != (width, height):
        blend = Image.Resampling.BILINEAR if smooth else Image.Resampling.NEAREST
        cut = cut.resize((wide, tall), blend)
    out = io.BytesIO()
    cut.save(out, format="PNG")
    return out.getvalue()
