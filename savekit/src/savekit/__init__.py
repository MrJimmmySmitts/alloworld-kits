"""savekit: a small app's save on the device, kept safe (no dependencies).

* :mod:`savekit.place` - where an app's save is kept on each platform
  (:func:`~savekit.place.save_dir`): a folder an environment variable names,
  the phone's app storage, or the usual per-user data folder.
* :mod:`savekit.jsonfile` - a save as one JSON file: written whole (never half
  of one), read no bigger than it should be, and, if it's damaged, put aside
  rather than deleted (:func:`~savekit.jsonfile.load`).
* :mod:`savekit.check` - checking what's read before it's used: whole numbers
  in range, short tables, choices from a list. Anything else is a
  :class:`~savekit.check.DamagedError` saying what's wrong.
"""
