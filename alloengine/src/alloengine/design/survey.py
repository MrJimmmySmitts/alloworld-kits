"""What a game is made of, read from its package: :func:`survey` (no toolkit).

It imports every module of the game, so it's for your own games. One that needs something not
installed (a phone's toolkit, say) is left out, and named in :attr:`Survey.unread`.
"""

from __future__ import annotations

import ast
import inspect
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from pkgutil import iter_modules
from types import ModuleType
from typing import Any

from alloengine.roles import Action, Behaviour, Effect, Element, Entity, Page, Piece, Rule
from arcadeshell.spec import GameSpec
from sketchkit.palette import Palette

ROLES: tuple[type[Element], ...] = (Entity, Behaviour, Action, Effect, Rule, Piece)
KITS = (
    "alloengine", "arcadekit", "sketchkit", "hudkit", "arcadeshell", "recordkit", "savekit",
    "menukit", "settingskit", "soundkit", "defensekit", "ballkit", "trekkit", "cardkit",
    "glitchkit", "sealbox",
)  # fmt: skip


@dataclass(frozen=True)
class Kind:
    """A class of the game's own that plays a role."""

    path: str  # its module and name: a game's class may be named as the engine's is
    name: str
    parent_path: str
    parent: str  # what it inherits from
    says: str  # its docstring's first paragraph ("": none)


@dataclass
class Cast:
    """Everything in the game that plays one role."""

    role: str
    kinds: list[Kind] = field(default_factory=list)
    ready: dict[str, list[str]] = field(default_factory=dict)  # made once: names, by class
    borrowed: list[str] = field(default_factory=list)  # the engine's, used as they are


@dataclass
class Survey:
    """What a game says of itself."""

    package: str
    name: str
    spec: GameSpec[Any] | None
    casts: tuple[Cast, ...]
    kits: tuple[str, ...]
    palettes: dict[str, Palette]  # by name: "light", "dark"
    unread: tuple[str, ...]  # modules that couldn't be imported


def survey(package: str) -> Survey:
    """Return what the installed game ``package`` is made of.

    Raises:
        ModuleNotFoundError: if there's no such package.
    """
    top = import_module(package)
    unread: list[str] = []
    modules = [top, *_modules(top, package, unread)]
    casts = {role: Cast(role.__name__) for role in ROLES}
    specs: list[GameSpec[Any]] = []
    palettes: dict[str, Palette] = {}
    for module in modules:
        for value in list(vars(module).values()):
            if isinstance(value, GameSpec):
                specs.append(value)
            elif isinstance(value, Palette):
                palettes.setdefault(value.name, value)
            elif isinstance(value, type):
                _note_class(value, package, casts)
            else:
                _note_ready(_held(value), casts)
    for cast in casts.values():
        parents = {kind.parent for kind in cast.kinds}
        cast.borrowed = sorted(name for name in cast.borrowed if name not in parents)
    spec = specs[0] if specs else None
    return Survey(
        package=package,
        name=spec.name if spec else package.replace("_", " ").title(),
        spec=spec,
        casts=tuple(casts.values()),
        kits=_kits(top),
        palettes=palettes,
        unread=tuple(unread),
    )


def _modules(top: ModuleType, package: str, unread: list[str]) -> Iterator[ModuleType]:
    for found in iter_modules(getattr(top, "__path__", ()), f"{top.__name__}."):
        if found.name.endswith(".__main__"):
            continue
        try:
            module = import_module(found.name)
        except ImportError as error:
            if (error.name or "").partition(".")[0] == package:
                raise  # the game's own mistake, not something left uninstalled
            unread.append(found.name)
            continue
        yield module
        yield from _modules(module, package, unread)


def _role(kind: type) -> type[Element] | None:
    return next((role for role in kind.__mro__ if role in ROLES), None)


def _ours(kind: type, package: str) -> bool:
    return kind.__module__.partition(".")[0] == package


def _note_class(kind: type, package: str, casts: dict[type[Element], Cast]) -> None:
    role = _role(kind)
    if role is None or kind in (*ROLES, Page) or kind.__name__.startswith("_"):
        return
    cast = casts[role]
    if not _ours(kind, package):
        if kind.__name__ not in cast.borrowed:
            cast.borrowed.append(kind.__name__)
        return
    parent = next(
        base for base in kind.__mro__[1:] if _role(base) and not base.__name__.startswith("_")
    )
    noted = Kind(_path(kind), kind.__name__, _path(parent), parent.__name__, _summary(kind))
    if noted not in cast.kinds:
        cast.kinds.append(noted)


def _path(kind: type) -> str:
    return f"{kind.__module__}.{kind.__qualname__}"


def _summary(kind: type) -> str:
    said = kind.__dict__.get("__doc__") or ""
    if said.startswith(f"{kind.__name__}("):  # what a dataclass says with no docstring
        return ""
    first = inspect.cleandoc(said).partition("\n\n")[0].replace("\n", " ")
    first = re.sub(r":\w+:`~?(?:[\w.]*\.)?(\w+)`", r"\1", first)
    return first.replace("``", "`").rstrip(":")


def _held(value: object) -> Iterable[object]:
    if isinstance(value, dict):
        return tuple(value.values())
    return value if isinstance(value, (tuple, list)) else (value,)


def _note_ready(values: Iterable[object], casts: dict[type[Element], Cast]) -> None:
    for value in values:
        if isinstance(value, Page):
            _note_ready(value.pieces, casts)
        elif isinstance(value, Element) and (role := _role(type(value))) is not None:
            name = getattr(value, "name", None) or getattr(value, "key", None)
            names = casts[role].ready.setdefault(type(value).__name__, [])
            if isinstance(name, str) and name not in names:
                names.append(name)


def _kits(top: ModuleType) -> tuple[str, ...]:
    used: set[str] = set()
    for folder in getattr(top, "__path__", ()):
        for path in Path(folder).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text("utf-8"))):
                if isinstance(node, ast.Import):
                    used.update(alias.name.partition(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    used.add(node.module.partition(".")[0])
    return tuple(kit for kit in KITS if kit in used)
