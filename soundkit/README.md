# soundkit

Sound effects for a small app, with no dependencies (Flet's audio for the phone is an
extra). It came from Number Go Up's sound module.

- `soundkit.synth`: `tone()` (a note with overtones that fades), `sweep()` (a rising
  power-up), `mix()` (sounds laid on a timeline) and `write_wav()` (16-bit mono, written
  whole).
- `soundkit.volume`: `clamp_volume()` (0 to 100 in steps of 5), `volume_gain()` and
  `write_scaled_wav()`, a quieter copy for players with no volume of their own.
- `soundkit.output`: `SoundOutput`, and `DesktopOutput` (`winsound` on Windows, else
  `afplay`, `paplay` or `aplay`). It plays one sound at a time.
- `soundkit.player`: `SoundPlayer`, an app's named effects written once to a folder and
  played at the volume set.
- `soundkit.flet` (`soundkit[flet]`): `FletOutput`, the phone's output.

```python
from soundkit.player import SoundPlayer
from soundkit.synth import mix, tone


def chime() -> list[float]:
    return mix([(0.0, tone(784.0, 0.2)), (0.075, tone(1046.5, 0.5))])


player = SoundPlayer(folder, {"chime": chime}, version=1, silent_env="MYGAME_SILENT")
player.play("chime")
```

Install for development: `python -m pip install -e "soundkit[flet]"`. Tests:
`python -m pytest soundkit/tests`.
