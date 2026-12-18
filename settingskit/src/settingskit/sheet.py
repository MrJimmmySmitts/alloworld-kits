"""A game's settings: the :class:`Sheet` of what it offers, and the :class:`Settings` chosen.

A sheet is fixed in the game's code. Settings read from a save are checked against it
(:meth:`Sheet.from_dict`): a setting the sheet no longer has is let go, one it gained since
takes its default, and a value it can't hold makes the whole save damaged
(:class:`~savekit.check.DamagedError`), so the game starts from the defaults.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from savekit.check import DamagedError
from settingskit.options import Option, Value

MOST_OPTIONS = 64
"""The most settings a save may hold (more is damage, not a game's)."""


@dataclass(frozen=True)
class Sheet:
    """The settings a game offers, in the order they're shown."""

    name: str
    options: tuple[Option, ...]
    version: int = 1

    def __post_init__(self) -> None:
        """Refuse two settings with one key, or too many to save."""
        keys = [option.key for option in self.options]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{self.name} has two settings with one key")
        if len(keys) > MOST_OPTIONS:
            raise ValueError(f"{self.name} has more than {MOST_OPTIONS} settings")

    def __iter__(self) -> Iterator[Option]:
        """Go through the settings in order."""
        return iter(self.options)

    def option(self, key: str) -> Option:
        """Return the setting called ``key`` (``KeyError`` if there's none)."""
        for option in self.options:
            if option.key == key:
                return option
        raise KeyError(key)

    def defaults(self) -> Settings:
        """Return every setting at its default."""
        return Settings(self, {option.key: option.default for option in self.options})

    def from_dict(self, data: object) -> Settings:
        """Return the settings ``data`` holds, checked against the sheet.

        Raises:
            DamagedError: if it isn't this sheet's, or a value is wrong.
        """
        if not isinstance(data, dict) or data.get("sheet") != self.name:
            raise DamagedError(f"not {self.name}'s settings")
        if data.get("version") != self.version:
            raise DamagedError(f"not version {self.version} of {self.name}'s settings")
        values = data.get("values", {})
        if not isinstance(values, dict) or len(values) > MOST_OPTIONS:
            raise DamagedError("the values aren't a short table")
        settings = self.defaults()
        for option in self.options:
            if option.key in values:
                settings.values[option.key] = option.check(values[option.key])
        return settings


@dataclass
class Settings:
    """The settings chosen from a :class:`Sheet`; ``changed`` hears each key that changes."""

    sheet: Sheet
    values: dict[str, Value]
    changed: Callable[[str], None] = field(default=lambda _key: None, compare=False)

    def __getitem__(self, key: str) -> Value:
        """Return the value of the setting called ``key``."""
        return self.values[key]

    def set(self, key: str, value: object) -> None:
        """Set ``key`` to ``value``, once checked.

        Raises:
            DamagedError: if the setting can't hold it.
            KeyError: if there's no such setting.
        """
        checked = self.sheet.option(key).check(value)
        if self.values.get(key) != checked:
            self.values[key] = checked
            self.changed(key)

    def step(self, key: str, by: int) -> None:
        """Move ``key`` ``by`` steps (as an arrow key does)."""
        self.set(key, self.sheet.option(key).step(self.values[key], by))

    def shown(self, key: str) -> str:
        """Return ``key``'s value in words."""
        return self.sheet.option(key).shown(self.values[key])

    def reset(self) -> None:
        """Put every setting back to its default."""
        for option in self.sheet:
            self.set(option.key, option.default)

    def to_dict(self) -> dict[str, Any]:
        """Return the settings as JSON can hold them."""
        return {"sheet": self.sheet.name, "version": self.sheet.version,
                "values": dict(self.values)}  # fmt: skip
