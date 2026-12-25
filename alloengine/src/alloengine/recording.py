"""Record how a game plays and looks, to prove a change in its code changed neither.

A game keeps its scenes in ``tools/scenes.py``, as ``SCENES``: each a function, by name, that
plays from fixed seeds, yielding once a step what's going on, as text; or a :class:`Look`, for
what's drawn. From the game's folder::

    python -m alloengine.recording          # before the change
    python -m alloengine.recording check    # after it

The first plays every scene and keeps a fingerprint of each second of it in ``.record/`` (not to
be committed). The second plays them again and says which differ, from what second, and whether
in the play or only in the drawing. A recording is only good on the computer it was made on.
"""

from __future__ import annotations

import hashlib
import os
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from importlib import import_module
from itertools import zip_longest
from pathlib import Path

from arcadekit.core import STEPS_A_SECOND

SCENES = Path("tools", "scenes.py")  # in the game's folder
KEPT = Path(".record", "scenes.txt")
MOST_AT_ONCE = 8  # processes, on a computer with more to spare


@dataclass(frozen=True)
class Look:
    """What's drawn just now."""

    drawn: str


Scene = Callable[[], Iterator[str | Look]]
"""A game played."""


def fingerprints(scene: Scene, home: Path | None = None) -> str:
    """Play ``scene``; return a line: each second's play and look, each going by all before it.

    ``home``, the game's folder, is left out of what's drawn (a picture's file is under it), so
    a copy of the game in another folder looks the same.
    """
    here = repr(str(home))[1:-1] if home else ""
    play, look = hashlib.sha256(), hashlib.sha256()
    found: list[str] = []
    done = 0
    for now in scene():
        if isinstance(now, Look):
            look.update((now.drawn.replace(here, "") if here else now.drawn).encode())
            continue
        play.update(now.encode())
        done += 1
        if done % STEPS_A_SECOND == 0:
            found.append(f"{play.hexdigest()[:10]}/{look.hexdigest()[:10]}")
    return " ".join([*found, f"{play.hexdigest()[:10]}/{look.hexdigest()[:10]}"])


def scenes_of(home: Path) -> Mapping[str, Scene]:
    """Return the scenes of the game in ``home``: its ``tools/scenes.py``'s ``SCENES``."""
    folder = str((home / SCENES).parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    found: Mapping[str, Scene] = import_module(SCENES.stem).SCENES
    return found


def _one(home: Path, name: str) -> str:
    return fingerprints(scenes_of(home)[name], home)  # (each process loads its own scenes)


def recorded(home: Path) -> dict[str, str]:
    """Play every scene of the game in ``home``, several at once; return each's line."""
    names = list(scenes_of(home))
    at_once = max(min((os.cpu_count() or 2) - 2, MOST_AT_ONCE), 1)
    with ProcessPoolExecutor(at_once) as pool:
        return dict(zip(names, pool.map(partial(_one, home), names), strict=True))


def difference(was: str, now: str) -> str:
    """Return what first differs between two lines, in words (``""``: nothing)."""
    for second, (old, new) in enumerate(zip_longest(was.split(), now.split(), fillvalue="/")):
        if old != new:
            what = "plays" if old.split("/")[0] != new.split("/")[0] else "looks"
            return f"{what} differently in second {second + 1}"
    return ""


def compared(was: Mapping[str, str], now: Mapping[str, str]) -> list[str]:
    """Return a line for each scene that differs, is new or is gone."""
    found = [f"{name}: gone" for name in was if name not in now]
    for name, line in now.items():
        what = difference(was[name], line) if name in was else "new"
        if what:
            found.append(f"{name}: {what}")
    return found


def main(arguments: Sequence[str], home: Path) -> int:
    """Record every scene of the game in ``home``, or with ``check`` compare them with that.

    Returns 0 if all's well, 1 if any scene differs, and 2 if there's nothing to go by.
    """
    checking = list(arguments) == ["check"]
    if arguments and not checking:
        _say("Usage: python -m alloengine.recording [check]")
        return 2
    if not (home / SCENES).exists():
        _say(f"There's no {SCENES.as_posix()} here: run it from the game's folder.")
        return 2
    kept = home / KEPT
    if checking and not kept.exists():
        _say("Nothing's recorded yet: record it before the change.")
        return 2
    began = time.perf_counter()
    now = recorded(home)
    took = f"{time.perf_counter() - began:.0f} s"
    if not checking:
        kept.parent.mkdir(exist_ok=True)
        kept.write_text("".join(f"{name}\t{line}\n" for name, line in now.items()), "utf-8")
        _say(f"Recorded {len(now)} scenes in {took}.")
        return 0
    lines = kept.read_text("utf-8").splitlines()
    differ = compared(dict(line.split("\t", 1) for line in lines), now)
    _say("\n".join(differ or [f"All {len(now)} scenes play and look the same ({took})."]))
    return 1 if differ else 0


def _say(words: str) -> None:
    sys.stdout.write(f"{words}\n")


if __name__ == "__main__":
    from alloengine.recording import main as run  # (as the scenes know it: one Look, not two)

    raise SystemExit(run(sys.argv[1:], Path.cwd()))
