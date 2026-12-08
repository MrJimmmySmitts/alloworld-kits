"""soundkit: sound effects for a small app (no dependencies; Flet's audio optional).

* :mod:`soundkit.synth` - notes made from sine waves (:func:`~soundkit.synth.tone`,
  :func:`~soundkit.synth.sweep`), laid on a timeline (:func:`~soundkit.synth.mix`)
  and saved as a WAV file (:func:`~soundkit.synth.write_wav`).
* :mod:`soundkit.volume` - a volume from 0 to 100 in steps, and a quieter copy of a
  WAV for players that have no volume of their own.
* :mod:`soundkit.output` - what plays a file: the :class:`~soundkit.output.SoundOutput`
  interface and :class:`~soundkit.output.DesktopOutput` (``winsound`` on Windows, a
  command-line player elsewhere).
* :mod:`soundkit.player` - :class:`~soundkit.player.SoundPlayer`: an app's named
  effects, written once to a folder and played at the volume set.
* :mod:`soundkit.flet` (``soundkit[flet]``) - :class:`~soundkit.flet.FletOutput`, the
  phone's output, through Flet's audio.

It came from Number Go Up's ``sound`` module (2026-12-09).
"""
