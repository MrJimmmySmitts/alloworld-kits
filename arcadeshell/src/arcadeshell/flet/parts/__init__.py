"""A phone game screen's parts (Flet), one concern each; :mod:`arcadeshell.flet.screen` joins them.

``state`` declares what the screen holds, which the others build on: ``clock``
(the frame loop and redrawing), ``records`` (the record to beat, the variant
picked, a finished game and its prizes), ``touches`` (the play area's taps,
holds, drags and pinches) and ``controls`` (the arrows, the slide strip and the
buttons under the play area). A part that uses another says so at its top, so
mypy checks they fit.
"""
