"""Things in a room to use: chests, levers, pressure plates, and what they're linked to.

Each is a :class:`Device` at a spot, of a kind, on or off. How it's used is its
kind's:

* a **chest** opens once, giving up what's in it (:attr:`Device.contents`);
* a **lever** flips on and off each time it's used;
* a **plate** is on while something stands on it (:meth:`Devices.weigh`), off once
  it's left.

A device may be locked (nothing happens till it's unlocked). It may be linked to
targets by name (``links``: a door, a gate, a trap), and a target is powered when
the devices linked to it are on: all of them, or any one (:meth:`Devices.powered`),
so two levers can open one gate. What a target does when powered is the game's.

A room's devices can come from its map: :func:`device_of` makes one from a placed
thing's kind, name, spot and properties (Tiled's, say): ``links`` (names split by
commas), ``contents`` (``"slime=8, keys=1"``), ``locked``, ``on``, ``reach``. No
toolkit, and nothing random, so a game replays exactly.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from arcadekit.entities import Entity
from arcadekit.vector import Vec

CHEST, LEVER, PLATE = "chest", "lever", "plate"
"""The kinds of device this knows how to use (a game may add its own)."""
REACH = 0.8
"""How near (units, middle to middle) something must be to use a device, unless it says."""


class Need(Enum):
    """How many of the devices linked to a target must be on to power it."""

    ALL = "all"
    ANY = "any"


@dataclass
class Device(Entity):
    """A thing to use: its name, kind and spot, whether it's on, and what it's linked to."""

    name: str
    kind: str
    position: Vec
    on: bool = False
    locked: bool = False
    reach: float = REACH
    links: tuple[str, ...] = ()
    contents: Mapping[str, int] = field(default_factory=dict)

    def within(self, spot: Vec, radius: float = 0.0) -> bool:
        """Return whether something ``radius`` round ``spot`` can reach it."""
        return self.in_reach(spot, self.reach + radius)

    @property
    def spent(self) -> bool:
        """Return whether using it again does nothing: an opened chest."""
        return self.kind == CHEST and self.on


@dataclass(frozen=True)
class Used:
    """A device just used: whether it's now on, and what it gave up (a chest's contents)."""

    device: Device
    on: bool
    given: Mapping[str, int] = field(default_factory=dict)


@dataclass
class Devices:
    """A room's devices, by name."""

    devices: dict[str, Device] = field(default_factory=dict)

    @classmethod
    def of(cls, devices: Iterable[Device]) -> Devices:
        """Return the devices given, by name.

        Raises:
            ValueError: if two share a name.
        """
        found: dict[str, Device] = {}
        for device in devices:
            if device.name in found:
                raise ValueError(f"two devices named {device.name!r}")
            found[device.name] = device
        return cls(found)

    def __iter__(self) -> Iterator[Device]:
        """Go through the devices."""
        return iter(self.devices.values())

    def __getitem__(self, name: str) -> Device:
        """Return the device ``name``."""
        return self.devices[name]

    def near(self, spot: Vec, radius: float = 0.0, kinds: Iterable[str] = ()) -> list[Device]:
        """Return the devices within reach of something ``radius`` round ``spot``, nearest first.

        Only those of ``kinds``, if given; never a spent one.
        """
        wanted = set(kinds)
        found = [
            device
            for device in self.devices.values()
            if (not wanted or device.kind in wanted)
            and not device.spent
            and device.within(spot, radius)
        ]
        return sorted(found, key=lambda device: (device.position - spot).length)

    def use(self, name: str) -> Used | None:
        """Use the device ``name`` by its kind's rule; return what happened (``None``: nothing).

        Nothing happens to a locked device, a spent chest, or a plate (it's weighed).
        """
        device = self.devices[name]
        if device.locked or device.spent:
            return None
        if device.kind == CHEST:
            device.on = True
            return Used(device, True, dict(device.contents))
        if device.kind == PLATE:
            return None
        device.on = not device.on
        return Used(device, device.on)

    def weigh(self, spots: Iterable[tuple[Vec, float]]) -> list[Used]:
        """Set each plate on while something (a spot and its radius) is on it; return changes."""
        standing = list(spots)
        changed = []
        for device in self.devices.values():
            if device.kind != PLATE or device.locked:
                continue
            pressed = any(device.within(spot, radius) for spot, radius in standing)
            if pressed != device.on:
                device.on = pressed
                changed.append(Used(device, pressed))
        return changed

    def unlock(self, names: Iterable[str] | None = None) -> None:
        """Unlock the devices ``names`` (``None``: all of them)."""
        wanted = None if names is None else set(names)
        for device in self.devices.values():
            if wanted is None or device.name in wanted:
                device.locked = False

    def linked(self, target: str) -> list[Device]:
        """Return the devices linked to ``target``."""
        return [device for device in self.devices.values() if target in device.links]

    def powered(self, target: str, need: Need = Need.ALL) -> bool:
        """Return whether the devices linked to ``target`` power it (none linked: it's powered)."""
        linked = self.linked(target)
        if not linked:
            return True
        ons = (device.on for device in linked)
        return all(ons) if need is Need.ALL else any(ons)


def device_of(
    kind: str, name: str, position: Vec, properties: Mapping[str, Any] | None = None
) -> Device:
    """Return a device from a thing placed on a map: its kind, name, spot and properties.

    Raises:
        ValueError: if a property can't be read (``contents`` not ``"item=count, ..."``).
    """
    props = properties or {}
    links = tuple(part.strip() for part in str(props.get("links", "")).split(",") if part.strip())
    return Device(
        name=name or f"{kind}@{position.x:g},{position.y:g}",
        kind=kind,
        position=position,
        on=_flag(props.get("on", False)),
        locked=_flag(props.get("locked", False)),
        reach=float(props.get("reach", REACH)),
        links=links,
        contents=_contents(str(props.get("contents", ""))),
    )


def _flag(value: object) -> bool:
    """Return a property as a yes or no (Tiled's bools, or ``"true"``)."""
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1"}
    return bool(value)


def _contents(words: str) -> dict[str, int]:
    """Return ``"slime=8, keys=1"`` as ``{"slime": 8, "keys": 1}``."""
    found: dict[str, int] = {}
    for part in words.split(","):
        if not part.strip():
            continue
        item, sign, count = part.partition("=")
        if not sign or not item.strip():
            raise ValueError(f"contents: {part.strip()!r} isn't item=count")
        try:
            found[item.strip()] = int(count)
        except ValueError as error:
            raise ValueError(f"contents: {part.strip()!r} isn't item=count") from error
    return found
