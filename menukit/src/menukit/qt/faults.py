"""Errors raised outside any screen's call, sent to the flow (PySide6).

Qt doesn't let an error out of its own event handlers: it prints it and carries on, as
Python does for a thread. :func:`install` points both at a window's flow
(:meth:`~menukit.flow.Flow.report`), so every failure is logged and recovered from like
one in a screen. :func:`uninstall` puts the old hooks back.
"""

from __future__ import annotations

import sys
import threading
from types import TracebackType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from menukit.qt.window import FlowWindow

Hooks = tuple[Any, Any]
"""The hooks there were before: ``sys.excepthook`` and ``threading.excepthook``."""


def install(window: FlowWindow) -> Hooks:
    """Send errors no screen raised to ``window``'s flow; return the hooks there were before."""
    before = (sys.excepthook, threading.excepthook)

    def caught(error: BaseException, where: str) -> None:
        if not isinstance(error, Exception):  # Ctrl+C and the like still end the game
            before[0](type(error), error, error.__traceback__)
            return
        try:
            window.view.flow.report(error, where)
            window.view.after_fault()
        except Exception:  # noqa: BLE001 - the last resort: print as Python would
            before[0](type(error), error, error.__traceback__)

    def on_main(
        kind: type[BaseException], error: BaseException, trace: TracebackType | None
    ) -> None:
        del kind, trace
        caught(error, "event")

    def on_thread(args: threading.ExceptHookArgs) -> None:
        if args.exc_value is not None:
            caught(args.exc_value, f"thread {args.thread.name if args.thread else '?'}")

    sys.excepthook = on_main
    threading.excepthook = on_thread
    return before


def uninstall(before: Hooks) -> None:
    """Put back the hooks :func:`install` replaced."""
    sys.excepthook, threading.excepthook = before
