"""arcadeshell: run an ``arcadekit`` game on screen, the same way in every app.

A game's rules come from ``arcadekit`` and its drawing from ``sketchkit``; this
puts it on screen and plays it.

* :mod:`arcadeshell.spec` - a :class:`~arcadeshell.spec.GameSpec`: one game as
  any screen shows it (how to make and draw it, its keys and touch controls,
  what to tell the player, its variants and its score).
* :mod:`arcadeshell.play` - :class:`~arcadeshell.play.Play`: one game being
  played, with no toolkit: its clock, pausing, notes, and the player's clicks,
  taps, keys, drags and pinches.
* :mod:`arcadeshell.records` - the record to beat, and times as ``1:05``.
* :mod:`arcadeshell.host` - :class:`~arcadeshell.host.GameHost`: what an app
  gives a game screen (its player, remembered variants, records, and what's
  said when a game ends).
* :mod:`arcadeshell.app` - :class:`~arcadeshell.app.App`: a game as an app of its
  own (its title, save, level and records), for the frames below to show.
* :mod:`arcadeshell.qt` - the desktop's game view, score bar and page, and a game's
  own window (:mod:`arcadeshell.qt.app`) (PySide6).
* :mod:`arcadeshell.flet` - the phone's play area and game screen, and a game's own
  phone app (:mod:`arcadeshell.flet.app`) (Flet).

The core needs no toolkit; ``arcadeshell[qt]`` and ``arcadeshell[flet]`` add a
back end.
"""
