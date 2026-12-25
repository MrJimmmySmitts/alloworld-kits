"""A game's records as a field of its save: :class:`Records` (no toolkit)."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from recordkit.book import RecordBook
from recordkit.entry import Entry
from recordkit.ranking import Ranking
from savekit import check
from savekit.fields import Counts, Field


@dataclass(frozen=True)
class Records(Field[RecordBook]):
    """A :class:`~recordkit.book.RecordBook` with a board for any of the keys ``allowed``.

    ``older`` is where a save from before there were records kept each board's best score: they
    become its first records.
    """

    allowed: Collection[str]
    older: str = ""

    def fresh(self) -> RecordBook:
        """Return an empty book."""
        return RecordBook()

    def read(self, data: Mapping[str, Any]) -> RecordBook:
        """Return the book ``data`` holds, or the best scores it kept instead, checked."""
        if self.key in data or not self.older:
            return super().read(data)
        book = RecordBook()
        for key, score in Counts(self.older, self.allowed).read(data).items():
            book.note(key, Entry(score, 0.0), Ranking.HIGHEST)
        return book

    def checked(self, value: object) -> RecordBook:
        """Return a book with only the boards ``allowed``."""
        book = RecordBook.from_dict(value)
        for key in book.boards:
            check.choice(key, self.key, self.allowed)
        return book

    def written(self, value: RecordBook) -> object:
        """Return the book as JSON can hold it."""
        return value.to_dict()
