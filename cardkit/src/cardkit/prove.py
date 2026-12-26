"""Find deals of a solitaire that can be won, and list them.

``python -m cardkit.prove mygame.games:YUKON src/mygame/data/yukon.txt`` solves deals 1, 2, 3...
of the :class:`~cardkit.solitaire.Solitaire` that module holds, and lists those it wins, each only
once its solution has been played through the game's own rules. ``--check`` instead solves a spread
of the deals already listed, and fails if any can't be won.

It uses every core but two, and stops at the time it's given, keeping what it has.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections import deque
from collections.abc import Iterator, Sequence
from concurrent.futures import Executor, Future, ProcessPoolExecutor
from importlib import import_module
from itertools import count
from pathlib import Path

from cardkit.proven import Proven, written
from cardkit.solitaire import Round, Solitaire
from cardkit.solving import MOST, solve

SPREAD = 50  # deals a check solves


def named(where: str) -> Solitaire:
    """Return the solitaire at ``where``, written ``module:NAME``.

    Raises:
        ValueError: if there's none there.
    """
    module, _, name = where.partition(":")
    found = getattr(import_module(module), name, None) if name else None
    if not isinstance(found, Solitaire):
        raise ValueError(  # noqa: TRY004 - it's what was typed that's wrong
            f"no solitaire at {where!r}: give it as module:NAME"
        )
    return found


def proves(game: Solitaire, number: int, most: int = MOST) -> bool:
    """Return whether deal ``number`` of ``game`` was won, by moves its own rules allow."""
    moves = solve(game, game.deal(number), most)
    if moves is None:
        return False
    play = Round(game, game.deal(number))
    return all(play.do(move) for move in moves) and game.won(play.now)


def _tried(where: str, number: int, most: int) -> bool:
    return proves(named(where), number, most)


def _winners(pool: Executor, where: str, most: int, *, at_once: int) -> Iterator[tuple[int, bool]]:
    """Yield each deal's number in turn, and whether it's been won."""
    waiting: deque[tuple[int, Future[bool]]] = deque()
    for number in count(1):
        waiting.append((number, pool.submit(_tried, where, number, most)))
        if len(waiting) >= at_once:
            first, won = waiting.popleft()
            yield first, won.result()


def find(
    pool: Executor, where: str, wanted: int, seconds: float, *, most: int = MOST, at_once: int = 32
) -> list[int]:
    """Return the first ``wanted`` deals it can win (fewer, if it's out of time)."""
    began, found = time.monotonic(), []
    for number, won in _winners(pool, where, most, at_once=at_once):
        if won:
            found.append(number)
        if len(found) >= wanted or time.monotonic() - began > seconds:
            break
    return found


def failures(pool: Executor, where: str, listed: Sequence[int], *, most: int) -> list[int]:
    """Return which of a spread of the ``listed`` deals it can't win."""
    some = listed[:: max(len(listed) // SPREAD, 1)]
    tried = pool.map(_tried, [where] * len(some), some, [most] * len(some))
    return [number for number, won in zip(some, tried, strict=True) if not won]


def main(arguments: Sequence[str] | None = None) -> int:
    """Find the deals, or check them; return 1 if there are none, or any can't be won."""
    parser = argparse.ArgumentParser(prog="python -m cardkit.prove", description=__doc__)
    parser.add_argument("game", help="module:NAME of a Solitaire")
    parser.add_argument("file", type=Path)
    parser.add_argument("--count", type=int, default=2000, help="how many to find")
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--most", type=int, default=MOST, help="how far to look for each")
    parser.add_argument("--check", action="store_true", help="solve a spread of those listed")
    chosen = parser.parse_args(arguments)
    named(chosen.game)  # (one that isn't there is found out before anything's started)
    workers = max((os.cpu_count() or 4) - 2, 1)
    with ProcessPoolExecutor(workers) as pool:
        if chosen.check:
            listed = Proven.read(chosen.file.read_text("utf-8")).numbers
            bad = failures(pool, chosen.game, listed, most=chosen.most)
            sys.stdout.write(f"can't be won: {bad}\n" if bad else "every deal tried was won\n")
            return 1 if bad else 0
        found = find(pool, chosen.game, chosen.count, chosen.seconds, most=chosen.most,
                     at_once=2 * workers)  # fmt: skip
        pool.shutdown(cancel_futures=True)
    sys.stdout.write(f"{len(found)} deals won, of {chosen.count} wanted\n")
    if not found:
        return 1
    chosen.file.write_text(written(found), "utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
