"""What of a bigger world is on screen: a :class:`Window` that follows someone (no toolkit).

It moves only when they come within its margins of a side, and then just enough to keep them
there: a little slack, so it doesn't jolt on every turn, and always room to see what's coming.
"""

from __future__ import annotations

from arcadekit.paths import Cell


class Window:
    """A window ``columns`` by ``rows``, its top left cell :attr:`corner`."""

    def __init__(self, columns: int, rows: int, margins: tuple[int, int]) -> None:
        """Make one that keeps whoever it follows ``margins`` cells (across, down) from its sides.

        Raises:
            ValueError: if its margins leave nowhere to be.
        """
        self.columns, self.rows = columns, rows
        self.across, self.down = margins
        if not (0 <= 2 * self.across < columns and 0 <= 2 * self.down < rows):
            raise ValueError(f"margins of {margins} leave nowhere in {columns} by {rows}")
        self.corner: Cell = (0, 0)

    def centre(self, cell: Cell) -> None:
        """Put ``cell`` in its middle."""
        self.corner = cell[0] - self.columns // 2, cell[1] - self.rows // 2

    def follow(self, cell: Cell) -> None:
        """Move just enough to keep ``cell`` its margins from the sides."""
        self.corner = (
            _slid(self.corner[0], cell[0], self.columns, self.across),
            _slid(self.corner[1], cell[1], self.rows, self.down),
        )

    def shows(self, cell: Cell) -> bool:
        """Return whether ``cell`` is in it."""
        x, y = cell[0] - self.corner[0], cell[1] - self.corner[1]
        return 0 <= x < self.columns and 0 <= y < self.rows


def _slid(edge: int, at: int, length: int, margin: int) -> int:
    return min(max(edge, at - (length - 1 - margin)), at - margin)
