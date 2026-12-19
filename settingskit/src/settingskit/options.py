"""The kinds of setting a game offers, with no toolkit.

Each has a ``key`` (its name in the save), a ``label`` (what the player reads) and a
``default``. It checks a value read from a save (:meth:`Option.check`), moves a value one
way or the other (:meth:`Option.step`, as a left or right arrow does), and says it in words
(:meth:`Option.shown`). A :class:`KeyBind` holds the key for something the game does.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from savekit.check import DamagedError

Value = bool | int | str
"""What a setting holds: a switch's ``bool``, a number of steps or a choice's name."""


class Option(Protocol):
    """A setting the player can change."""

    @property
    def key(self) -> str:
        """Return its name in the save."""

    @property
    def label(self) -> str:
        """Return what the player reads beside it."""

    @property
    def default(self) -> Value:
        """Return its value before the player changes it."""

    def check(self, value: object) -> Value:
        """Return ``value`` if this setting can hold it.

        Raises:
            DamagedError: if it can't.
        """

    def step(self, value: Value, by: int) -> Value:
        """Return the value ``by`` steps on from ``value`` (back, if negative)."""

    def shown(self, value: Value) -> str:
        """Return ``value`` in words."""


@dataclass(frozen=True)
class Toggle:
    """A switch: on or off."""

    key: str
    label: str
    default: bool = False
    on: str = "On"
    off: str = "Off"

    def check(self, value: object) -> bool:
        """Return ``value`` if it's ``True`` or ``False``.

        Raises:
            DamagedError: if it isn't.
        """
        if not isinstance(value, bool):
            raise DamagedError(f"{self.key} isn't on or off")
        return value

    def step(self, value: Value, by: int) -> bool:
        """Return ``value`` flipped, once for each step."""
        return bool(value) ^ bool(by % 2)

    def shown(self, value: Value) -> str:
        """Return the word for on or off."""
        return self.on if value else self.off


@dataclass(frozen=True)
class Choice:
    """One of a few names, such as a theme; a step goes round them."""

    key: str
    label: str
    choices: tuple[str, ...]
    default: str = ""

    def __post_init__(self) -> None:
        """Default to the first choice, and refuse a default that isn't one."""
        if not self.choices:
            raise ValueError(f"{self.key} has no choices")
        if not self.default:
            object.__setattr__(self, "default", self.choices[0])
        if self.default not in self.choices:
            raise ValueError(f"{self.key}'s default {self.default!r} isn't a choice")

    def check(self, value: object) -> str:
        """Return ``value`` if it's one of the choices.

        Raises:
            DamagedError: if it isn't.
        """
        if not isinstance(value, str) or value not in self.choices:
            raise DamagedError(f"{self.key} has no choice {value!r}")
        return value

    def step(self, value: Value, by: int) -> str:
        """Return the choice ``by`` places on, going round."""
        here = self.choices.index(str(value)) if value in self.choices else 0
        return self.choices[(here + by) % len(self.choices)]

    def shown(self, value: Value) -> str:
        """Return the choice's name."""
        return str(value)


@dataclass(frozen=True)
class Steps:
    """A whole number from ``low`` to ``high`` in steps of ``every``, such as a volume."""

    key: str
    label: str
    low: int
    high: int
    every: int = 1
    default: int = 0
    unit: str = ""

    def __post_init__(self) -> None:
        """Refuse a range that's empty, or a default outside it."""
        if self.high < self.low or self.every < 1:
            raise ValueError(f"{self.key} has no steps")
        if not self.low <= self.default <= self.high:
            raise ValueError(f"{self.key}'s default is outside {self.low} to {self.high}")

    def check(self, value: object) -> int:
        """Return ``value`` if it's a whole number in range.

        Raises:
            DamagedError: if it isn't (``True`` and ``False`` aren't numbers here).
        """
        if isinstance(value, bool) or not isinstance(value, int):
            raise DamagedError(f"{self.key} isn't a whole number")
        if not self.low <= value <= self.high:
            raise DamagedError(f"{self.key} isn't from {self.low} to {self.high}")
        return value

    def step(self, value: Value, by: int) -> int:
        """Return ``value`` moved ``by`` steps, kept in range."""
        moved = int(value) + by * self.every
        return min(max(moved, self.low), self.high)

    def shown(self, value: Value) -> str:
        """Return the number and its unit, such as ``70%``."""
        return f"{value}{self.unit}"


LONGEST_KEY_NAME = 24


@dataclass(frozen=True)
class KeyBind:
    """A key bound to something the game does, named as the keyboard labels it (``"E"``).

    It isn't stepped (a left or right arrow leaves it): a screen sets it from the next key
    pressed (menukit's options screen does).
    """

    key: str
    label: str
    default: str

    def check(self, value: object) -> str:
        """Return ``value`` if it's a key's name.

        Raises:
            DamagedError: if it isn't a short, printable name.
        """
        if not isinstance(value, str) or not 0 < len(value) <= LONGEST_KEY_NAME:
            raise DamagedError(f"{self.key} isn't a key's name")
        if not value.isprintable() or value.strip() != value:
            raise DamagedError(f"{self.key} isn't a key's name")
        return value

    def step(self, value: Value, by: int) -> str:
        """Return ``value`` as it is: a key is set by pressing one, not stepped."""
        del by
        return str(value)

    def shown(self, value: Value) -> str:
        """Return the key's name."""
        return str(value)
