"""Whole numbers of a fixed size, which wrap round and say so (no toolkit).

A :class:`Kind` is a size: so many bits, signed or not (:data:`INT8` to :data:`UINT64`).
A :class:`Fixed` is a number of a kind. Its sums, differences, products and quotients
wrap round as a computer's would (``INT8`` 127 + 1 is -128), and each result says
whether it :attr:`~Fixed.overflowed`. Quotients go toward zero, as in C; dividing by
zero is no crash but a result of its own (:attr:`~Fixed.by_zero`, the value unchanged).

:meth:`Kind.read` takes what a player typed: anything at all, safely. A number too big
for the kind wraps (and says so); anything that isn't a number gives ``None``.

    >>> score = INT8.of(120) + 10
    >>> score.value, score.overflowed
    (-126, True)
"""

from __future__ import annotations

from dataclasses import dataclass

MOST_TYPED = 64
"""The longest text :meth:`Kind.read` will read as a number; longer is no number."""


@dataclass(frozen=True)
class Kind:
    """A size of whole number: so many bits, signed (two's complement) or not.

    Attributes:
        name: What it's called, such as ``"int8"``.
        bits: How many bits, 1 to 64.
        signed: Whether it holds numbers below zero.
    """

    name: str
    bits: int
    signed: bool = True

    def __post_init__(self) -> None:
        """Refuse a size no computer has.

        Raises:
            ValueError: For bits outside 1 to 64.
        """
        if not 1 <= self.bits <= 64:
            raise ValueError(f"a kind has 1 to 64 bits, not {self.bits}")

    @property
    def low(self) -> int:
        """The smallest number the kind holds."""
        return -(1 << (self.bits - 1)) if self.signed else 0

    @property
    def high(self) -> int:
        """The largest number the kind holds."""
        return (1 << (self.bits - 1)) - 1 if self.signed else (1 << self.bits) - 1

    def holds(self, number: int) -> bool:
        """Return whether ``number`` fits without wrapping."""
        return self.low <= number <= self.high

    def wrap(self, number: int) -> int:
        """Return ``number`` wrapped round into the kind, as its bits would leave it."""
        span = 1 << self.bits
        return (number - self.low) % span + self.low

    def clamp(self, number: int) -> int:
        """Return ``number`` held to the kind's range instead (saturated)."""
        return max(self.low, min(self.high, number))

    def of(self, number: int) -> Fixed:
        """Return ``number`` as one of this kind: wrapped, and saying if it had to be."""
        return Fixed(self, self.wrap(number), overflowed=not self.holds(number))

    def read(self, typed: object) -> Fixed | None:
        """Return what a player typed as a number of this kind, or ``None`` if it isn't one.

        Spaces round it, a sign and underscores between digits are allowed; nothing else.
        Text longer than :data:`MOST_TYPED` is no number, so nothing typed is slow to read.

        Args:
            typed: Anything; only text can be a number.

        Returns:
            The number, wrapped (and :attr:`~Fixed.overflowed`) if too big, or ``None``.
        """
        if not isinstance(typed, str) or len(typed) > MOST_TYPED:
            return None
        text = typed.strip()
        digits = text.lstrip("+-")
        if len(text) - len(digits) > 1 or not digits.replace("_", "").isascii():
            return None
        try:
            number = int(text, 10)
        except ValueError:
            return None
        return self.of(number)


INT8 = Kind("int8", 8)
UINT8 = Kind("uint8", 8, signed=False)
INT16 = Kind("int16", 16)
UINT16 = Kind("uint16", 16, signed=False)
INT32 = Kind("int32", 32)
UINT32 = Kind("uint32", 32, signed=False)
INT64 = Kind("int64", 64)
UINT64 = Kind("uint64", 64, signed=False)
KINDS = (INT8, UINT8, INT16, UINT16, INT32, UINT32, INT64, UINT64)
"""Every usual kind, smallest first."""


@dataclass(frozen=True)
class Fixed:
    """A whole number of a :class:`Kind`, with what happened to make it.

    Make one with :meth:`Kind.of` or :meth:`Kind.read`. Arithmetic takes another of the
    same kind or a plain ``int`` (wrapped into the kind first) and gives a new one.

    Attributes:
        kind: Its size.
        value: The number, always within the kind.
        overflowed: Whether making it wrapped round.
        by_zero: Whether it came of dividing by zero (and so is the number divided).
    """

    kind: Kind
    value: int
    overflowed: bool = False
    by_zero: bool = False

    def __post_init__(self) -> None:
        """Refuse a value outside the kind (make one with :meth:`Kind.of`).

        Raises:
            ValueError: For a value the kind can't hold.
        """
        if not self.kind.holds(self.value):
            raise ValueError(f"{self.value} isn't an {self.kind.name}; use Kind.of")

    def _other(self, other: Fixed | int) -> int:
        if isinstance(other, Fixed):
            if other.kind != self.kind:
                raise TypeError(f"an {self.kind.name} and an {other.kind.name} don't mix")
            return other.value
        if isinstance(other, int) and not isinstance(other, bool):
            return self.kind.wrap(other)
        raise TypeError(f"an {self.kind.name} takes whole numbers, not {type(other).__name__}")

    def __add__(self, other: Fixed | int) -> Fixed:
        """Return the sum, wrapped."""
        return self.kind.of(self.value + self._other(other))

    def __sub__(self, other: Fixed | int) -> Fixed:
        """Return the difference, wrapped."""
        return self.kind.of(self.value - self._other(other))

    def __mul__(self, other: Fixed | int) -> Fixed:
        """Return the product, wrapped."""
        return self.kind.of(self.value * self._other(other))

    def __floordiv__(self, other: Fixed | int) -> Fixed:
        """Return the quotient toward zero (as C does), wrapped; by zero, see ``by_zero``."""
        divisor = self._other(other)
        if divisor == 0:
            return Fixed(self.kind, self.value, by_zero=True)
        quotient = abs(self.value) // abs(divisor)
        return self.kind.of(quotient if (self.value < 0) == (divisor < 0) else -quotient)

    def __neg__(self) -> Fixed:
        """Return it negated, wrapped (the smallest signed number is its own negative)."""
        return self.kind.of(-self.value)

    def __int__(self) -> int:
        """Return the plain number."""
        return self.value

    def __str__(self) -> str:
        """Return the number in digits."""
        return str(self.value)

    def to(self, kind: Kind) -> Fixed:
        """Return it as another kind, wrapped as a cast would (300 as ``UINT8`` is 44)."""
        return kind.of(self.value)
