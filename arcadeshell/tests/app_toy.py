"""The toy game as an app of its own, for the app frame's tests: a keeper and an :class:`App`."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shell_toy import THEME, App, spec

from arcadekit.core import ArcadeGame
from arcadeshell.app import App as AppSpec
from arcadeshell.spec import GameSpec
from sketchkit.palette import Palette

LIGHT = Palette("light", *(["#FAFAFA"] * 12 + ["#0000FF"] * 7))
DARK = THEME


@dataclass
class ToyKeeper(App):
    """The toy's host over a save at ``path``: counts finished games as experience."""

    path: Path = Path("save.json")
    tell: Any = None
    changed: Any = None
    xp: int = 0

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        said = super().finished(spec, game, variant)
        self.xp += 1
        self.changed()
        return said

    def say(self, message: str) -> None:
        self.tell(message)


def make(path: Path, colours: Palette, tell: Any, changed: Any) -> ToyKeeper:
    """Make the toy's keeper, saying hello at once (as a damaged save would)."""
    keeper = ToyKeeper(colours=colours, path=path, tell=tell, changed=changed, best=5)
    tell("hello")
    return keeper


@dataclass
class Saves:
    """Where the toy's save goes; a test sets the folder."""

    folder: Path = field(default_factory=Path.cwd)

    def path(self) -> Path:
        return self.folder / "save.json"


SAVES = Saves()

TOY_APP: AppSpec[ToyKeeper] = AppSpec(
    title="Toy Box",
    name="toybox",
    spec=spec(),
    light=LIGHT,
    dark=DARK,
    make_host=make,
    save_path=SAVES.path,
    level_text=lambda keeper: f"Level {keeper.level} · {keeper.xp} XP",
    record_lines=lambda keeper: (f"Best {keeper.best}", f"Games {len(keeper.kept)}"),
    records_label="Trophies",
    records_tip="What you've won",
    size=(1200, 900),  # above the page's least width
    back_tip="Put the toy away (Esc)",
)
