"""Breaks a game stages on purpose, so nothing in it truly breaks (no toolkit).

* :mod:`glitchkit.numbers`: whole numbers of a fixed size (:class:`~glitchkit.numbers.Kind`,
  :class:`~glitchkit.numbers.Fixed`) that wrap round as a computer's do, and say when they
  overflowed; and a player's typed number read safely into one.
* :mod:`glitchkit.spam`: a :class:`~glitchkit.spam.SpamMeter` that hears presses on the
  game's clock and overloads when they come fast enough, for long enough.

Python's own whole numbers never overflow, so these act it out, exactly and cheaply.
"""
