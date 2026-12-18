"""A game's settings, each checked, kept in a save of their own (needs savekit).

* :mod:`settingskit.options`: the kinds of setting: :class:`~settingskit.options.Toggle`
  (on or off), :class:`~settingskit.options.Choice` (one of a few names) and
  :class:`~settingskit.options.Steps` (a whole number in steps, such as a volume).
* :mod:`settingskit.sheet`: a game's :class:`~settingskit.sheet.Sheet` of them, and the
  :class:`~settingskit.sheet.Settings` a player has chosen.
* :mod:`settingskit.store`: the settings in a file, read with care.
"""
