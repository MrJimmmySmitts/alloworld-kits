"""The phone's game screens (Flet): :mod:`~arcadeshell.flet.board` and ``screen``.

The play area draws with ``sketchkit``'s Flet back end, sending only what
changed; the screen around it is built from parts, one concern each
(:mod:`arcadeshell.flet.parts`). An app gives it a
:class:`~arcadeshell.flet.host.FletHost`.
"""
