"""The menus round a game that fills its window: the title and the pause menu (no toolkit).

A game says its name, how it's played, and what there is to play; :class:`Titles` makes the rest,
over the game's :class:`~alloengine.keeper.Keeper`: Continue for a game left partway, asking
before that's replaced, how to play, the records, the theme and the full screen::

    TITLES = Titles("Yukon", help=(Topic("The cards", ("Tap one, or drag it.",)),))
    APP = TITLES.round(alone(SPEC, LIGHT, DARK, progression=Progression(also=SETTINGS)))
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from alloengine.keeper import Keeper
from arcadeshell.app import PLAY, RESUME, TO_MENU, App, Frame
from menukit.flow import Flow
from menukit.live import LiveMenu
from menukit.look import Look
from menukit.menu import Item, Menu
from menukit.reading import Reading
from menukit.screen import Back, Move, Push, Quit
from savekit.fields import Flag

LIGHT = Flag("light")
FULL = Flag("full")
SETTINGS = (LIGHT, FULL)
"""What the menus keep: a game's progression has them in its ``also``."""
HOW_TO = "How to play"
SHADE = "D0"  # how strong the pause menu's backdrop is: the game shaded, still in sight


@dataclass(frozen=True)
class Topic:
    """Part of how to play: its name, and what there is to know, a line each."""

    name: str
    lines: tuple[str, ...]


def _nothing(keeper: Keeper) -> str:
    del keeper
    return ""


def _one(titles: Titles, keeper: Keeper) -> tuple[Item, ...]:
    return (Item(f"New {titles.noun}", lambda: titles.start(keeper)),)


@dataclass(frozen=True)
class Titles:
    """A game's menus."""

    name: str
    help: Sequence[Topic] = ()
    says: Callable[[Keeper], str] = _nothing
    """What's under the name."""
    plays: Callable[[Titles, Keeper], tuple[Item, ...]] = _one
    """The buttons that start a game, after Continue (each by :meth:`start`)."""
    noun: str = "game"
    look: Look | None = None
    leaves: Callable[[Keeper], str] = _nothing
    """What Continue would go back to, asked while there's one."""

    def round(self, app: App[Keeper]) -> App[Keeper]:
        """Return ``app`` filling its window, with these menus round it."""
        return replace(app, menu=self.title, pause_menu=self.pause, full_window=True)

    def start(self, keeper: Keeper, variant: str | None = None) -> Move:
        """Start a game (at ``variant``), asking first if there's one left partway."""

        def begin() -> Move:
            if variant is not None:
                keeper.remember_variant(keeper.spec, variant)
            return Quit(PLAY)

        if keeper.left is None:
            return begin()
        return Push(Menu(
            f"Leave your {self.noun}?",
            (Item(f"Start a new {self.noun}", begin), Item("Go back", Back)),
            subtitle=f"You left one partway. A new {self.noun} takes its place.",
        ))  # fmt: skip

    # ----- the menus -----

    def title(self, keeper: Keeper, frame: Frame) -> Flow:
        """Return the title menu."""
        if not frame.touch:
            frame.full_screen(self._kept(keeper, FULL))
            if self._kept(keeper, LIGHT):  # (else as it opened: dark, but for ``--light``)
                frame.light(True)

        def items() -> tuple[Item, ...]:
            left = (Item("Continue", lambda: _carry_on(keeper)),) if keeper.left else ()
            return (
                *left,
                *self.plays(self, keeper),
                *self._reading(keeper),
                Item("Records", lambda: Push(Reading("Records", ("", *keeper.lines())))),
                *self._settings(keeper, frame),
                *(() if frame.touch else (Item("Quit", Quit),)),
            )

        def words() -> str:
            return self.leaves(keeper) if keeper.left else self.says(keeper)

        return Flow(LiveMenu(self.name, items, words, leave=Quit()), look=self.look)

    def pause(self, keeper: Keeper, frame: Frame) -> Flow:
        """Return the menu over a game that's stopped."""
        kept = f"Your {self.noun} is kept: Continue it from the menu."

        def items() -> tuple[Item, ...]:
            return (
                Item("Resume", lambda: Quit(RESUME)),
                *self._reading(keeper),
                *self._settings(keeper, frame),
                Item("Back to the menu", lambda: Quit(TO_MENU)),
            )

        menu = LiveMenu(
            "Paused", items, lambda: kept if keeper.left else "", leave=Quit(RESUME),
            behind=lambda: f"#{SHADE}{keeper.colours.bg[1:]}",
        )  # fmt: skip
        return Flow(menu, look=self.look)

    def _reading(self, keeper: Keeper) -> tuple[Item, ...]:
        if not self.help:
            return ()
        topics = Menu(HOW_TO, (
            *(Item(each.name, _reads(each)) for each in self.help), Item("Back", Back),
        ))  # fmt: skip
        del keeper
        return (Item(HOW_TO, lambda: Push(topics)),)

    def _settings(self, keeper: Keeper, frame: Frame) -> tuple[Item, ...]:
        if frame.touch or not set(SETTINGS) <= set(keeper.progression.also):
            return ()

        def turn(flag: Flag, now: bool, does: Callable[[bool], None]) -> None:
            keeper.save[flag] = not now
            keeper.save.store()
            does(not now)

        def items() -> tuple[Item, ...]:
            light = self._kept(keeper, LIGHT)
            full = self._kept(keeper, FULL)
            return (
                Item(f"Theme: {'light' if light else 'dark'}",
                     lambda: turn(LIGHT, light, frame.light)),
                Item(f"Full screen: {'on' if full else 'off'}",
                     lambda: turn(FULL, full, frame.full_screen)),
                Item("Back", Back),
            )  # fmt: skip

        return (Item("Settings", lambda: Push(LiveMenu("Settings", items))),)

    @staticmethod
    def _kept(keeper: Keeper, flag: Flag) -> bool:
        return flag in keeper.progression.also and keeper.save[flag]


def _reads(topic: Topic) -> Callable[[], Move]:
    return lambda: Push(Reading(topic.name, topic.lines))


def _carry_on(keeper: Any) -> Move:
    keeper.carry_on()
    return Quit(PLAY)
