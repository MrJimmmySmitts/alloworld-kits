"""A game's screens before and around play, drawn through sketchkit (no toolkit).

* :mod:`menukit.screen`: a :class:`~menukit.screen.Screen` and the moves it makes
  (:class:`~menukit.screen.Push`, :class:`~menukit.screen.Swap`,
  :class:`~menukit.screen.Reset`, :class:`~menukit.screen.Back`, :class:`~menukit.screen.Quit`).
* :mod:`menukit.pieces`: what the screens are made of, as pieces of a hudkit page: words, and
  the controls a player presses.
* :mod:`menukit.flow`: the :class:`~menukit.flow.Flow` of screens, one over another, and the
  game's safety net: every call into a screen guarded, its input kept sane.
* :mod:`menukit.faults`: a failure nobody planned (:class:`~menukit.faults.Fault`), and the
  crash log it's kept in.
* :mod:`menukit.recovery`: the screen shown in a failed one's place.
* :mod:`menukit.menu`: a title and a column of buttons (a title screen, a pause menu).
* :mod:`menukit.loading`: a loading screen that takes as long as it's told to.
* :mod:`menukit.options`: settingskit's settings, as rows to change.
* :mod:`menukit.qt`: a flow in a Qt window (``menukit[qt]``), with stray errors sent to it.
"""
