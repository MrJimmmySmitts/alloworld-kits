"""Looking ahead through a game that's played a turn at a time: :func:`search` (no toolkit).

It's a best-first search, for finding out beforehand what can be won (a list of good levels,
say): it's far too slow to play against anyone in a game's own steps.
"""

from __future__ import annotations

import heapq
from collections.abc import Callable, Hashable, Iterable, Sequence
from itertools import count
from typing import TypeVar

S = TypeVar("S")
M = TypeVar("M")


def search(
    start: S,
    after: Callable[[S], Iterable[tuple[Sequence[M], S]]],
    worth: Callable[[S], float],
    won: Callable[[S], bool],
    *,
    key: Callable[[S], Hashable] = lambda state: state,  # type: ignore[assignment,return-value]  # (a state that isn't hashable needs one)
    most: int = 15000,
) -> list[M] | None:
    """Return the moves from ``start`` to one that's ``won`` (``None``: none found).

    ``after`` yields the moves that can be made from a state and what they lead to, and
    ``worth`` is how far from won one looks: the lowest is looked at first, and of those level,
    the latest found. States with the same ``key`` are the same, and it gives up after ``most``.
    So ``None`` isn't a proof that it can't be won.
    """
    if won(start):
        return []
    order = count()
    nodes: list[tuple[int, Sequence[M]]] = [(-1, ())]
    heap = [(worth(start), next(order), start, 0)]
    seen = {key(start)}
    looked = 0
    while heap and looked < most:
        _worth, _order, state, node = heapq.heappop(heap)
        looked += 1
        for moves, found in after(state):
            known = key(found)
            if known in seen:
                continue
            seen.add(known)
            nodes.append((node, moves))
            if won(found):
                return _path(nodes)
            heapq.heappush(heap, (worth(found), -next(order), found, len(nodes) - 1))
    return None


def _path(nodes: list[tuple[int, Sequence[M]]]) -> list[M]:
    """Return every move on the way to the last of ``nodes``."""
    made: list[Sequence[M]] = []
    at = len(nodes) - 1
    while at >= 0:
        at, moves = nodes[at]
        made.append(moves)
    return [move for moves in reversed(made) for move in moves]
