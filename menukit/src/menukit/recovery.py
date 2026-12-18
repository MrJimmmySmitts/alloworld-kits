"""The screen shown in place of one whose code failed for real (no toolkit).

:func:`recovery` makes a :class:`~menukit.menu.Menu` that says something went wrong, with
the fault's one-line summary in small print, and (by default) Carry on, which goes back
to the screen underneath, and Quit. A game gives its own words and buttons: a way back to
its last checkpoint, in its own voice. Its flow (:class:`~menukit.flow.Flow`) shows it.
"""

from __future__ import annotations

from menukit.faults import Fault
from menukit.menu import Item, Menu
from menukit.screen import Back, Quit

MOST_SHOWN = 90
"""The most characters of the fault's summary shown on the screen."""


def recovery(
    fault: Fault,
    *,
    title: str = "Something broke",
    items: tuple[Item, ...] | None = None,
    detail: bool = True,
) -> Menu:
    """Return the screen to show after ``fault``: ``title``, the fault in brief, and ``items``.

    ``items`` default to Carry on (back to the screen underneath) and Quit. With
    ``detail`` off, the fault isn't shown, only the title. Escape quits.
    """
    if items is None:
        items = (Item("Carry on", Back), Item("Quit", Quit))
    summary = fault.summary
    if len(summary) > MOST_SHOWN:
        summary = summary[: MOST_SHOWN - 1] + "…"
    return Menu(title, items, subtitle=summary if detail else "", leave=Quit())
