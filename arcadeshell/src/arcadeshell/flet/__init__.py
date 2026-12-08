"""The phone's game screens (Flet): :mod:`~arcadeshell.flet.board`, ``screen`` and ``app``.

:mod:`~arcadeshell.flet.app` makes a game an app of its own on the phone.

The play area draws with ``sketchkit``'s Flet back end, sending only what
changed; the screen around it is built from parts, one concern each
(:mod:`arcadeshell.flet.parts`). An app gives it a
:class:`~arcadeshell.flet.host.FletHost`.
"""
