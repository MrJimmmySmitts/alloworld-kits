"""Deals known to be winnable: :class:`Proven` (no toolkit).

A deal is its number (:func:`cardkit.dealing.shuffled`), so a list of thousands is a small text
file a game ships, and looking one up is as quick on a phone. ``python -m cardkit.prove`` finds
them and writes the file.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from importlib import resources

ACROSS = 15  # numbers to a line


@dataclass(frozen=True)
class Proven:
    """The numbers of deals that have been won."""

    numbers: tuple[int, ...]

    def __post_init__(self) -> None:
        """Refuse an empty list.

        Raises:
            ValueError: if there are none.
        """
        if not self.numbers:
            raise ValueError("no deals")

    @classmethod
    def read(cls, words: str) -> Proven:
        """Return the deals listed in ``words``, numbers with spaces between."""
        return cls(tuple(int(number) for number in words.split()))

    @classmethod
    def shipped(cls, package: str, name: str) -> Proven:
        """Return those in the file ``name`` that ``package`` ships."""
        return cls(_listed(package, name))

    def pick(self, seed: int) -> int:
        """Return the deal ``seed`` picks: the same one each time."""
        return self.numbers[seed % len(self.numbers)]


@cache
def _listed(package: str, name: str) -> tuple[int, ...]:
    """Return the numbers in a file ``package`` ships, read only once."""
    return Proven.read(resources.files(package).joinpath(name).read_text("utf-8")).numbers


def written(numbers: Sequence[int]) -> str:
    """Return ``numbers`` as a file holds them."""
    lines = (numbers[at : at + ACROSS] for at in range(0, len(numbers), ACROSS))
    return "".join(" ".join(map(str, line)) + "\n" for line in lines)
