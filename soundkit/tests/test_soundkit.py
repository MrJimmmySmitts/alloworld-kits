"""Tests for soundkit: making effects, the volume, the player, and the desktop's outputs."""

from __future__ import annotations

import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

from soundkit import output as output_module
from soundkit import player as player_module
from soundkit.output import DesktopOutput
from soundkit.player import SoundPlayer
from soundkit.synth import SAMPLE_RATE, mix, sweep, tone, write_wav
from soundkit.volume import clamp_volume, volume_gain

SILENT = "SOUNDKIT_TEST_SILENT"


def chime() -> list[float]:
    return mix([(0.0, tone(784.0, 0.2)), (0.05, tone(1046.5, 0.3, volume=0.5))])


BUILDERS = {"chime": chime, "rise": lambda: sweep(0.3)}


class Recorder:
    """A :class:`~soundkit.output.SoundOutput` that remembers what it was asked to play."""

    def __init__(self) -> None:
        self.played: list[Path] = []
        self.stops = 0

    def play(self, path: Path) -> None:
        self.played.append(path)

    def stop(self) -> None:
        self.stops += 1


def present(path: Path | None) -> Path:
    assert path is not None
    return path


def peak(path: Path) -> int:
    with wave.open(str(path)) as stream:
        frames = stream.readframes(stream.getnframes())
    return max(
        abs(int.from_bytes(frames[i : i + 2], "little", signed=True))
        for i in range(0, len(frames), 2)
    )


class SynthTests(unittest.TestCase):
    def test_a_tone_lasts_as_long_as_asked_and_fades(self) -> None:
        note = tone(440.0, 0.5)
        self.assertEqual(len(note), SAMPLE_RATE // 2)
        self.assertLess(max(map(abs, note[-1000:])), max(map(abs, note[:1000])))

    def test_mix_adds_overlapping_parts_at_their_starts(self) -> None:
        mixed = mix([(0.0, [1.0, 1.0]), (1 / SAMPLE_RATE, [2.0, 2.0])])
        self.assertEqual(mixed, [1.0, 3.0, 2.0])

    def test_a_sweep_grows_louder(self) -> None:
        rising = sweep(0.4)
        self.assertLess(max(map(abs, rising[:500])), max(map(abs, rising[-500:])))

    def test_a_written_wav_is_16_bit_mono_at_the_sample_rate(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chime.wav"
            write_wav(path, chime())
            with wave.open(str(path)) as stream:
                self.assertEqual(
                    (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()),
                    (1, 2, SAMPLE_RATE),
                )
            self.assertAlmostEqual(peak(path), int(0.6 * 32767), delta=2)


class VolumeTests(unittest.TestCase):
    def test_volume_is_clamped_to_steps(self) -> None:
        for given, expected in [
            (100, 100), (0, 0), (52, 50), (53, 55), (-10, 0), (250, 100),
            ("40", 40), (None, 100), ("loud", 100), (float("nan"), 100),
        ]:  # fmt: skip
            with self.subTest(given=given):
                self.assertEqual(clamp_volume(given), expected)

    def test_the_gain_is_squared(self) -> None:
        self.assertEqual(volume_gain(100), 1.0)
        self.assertEqual(volume_gain(0), 0.0)
        self.assertAlmostEqual(volume_gain(50), 0.25)


class PlayerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name) / "sounds"
        self.output = Recorder()
        self.player = SoundPlayer(
            self.folder, BUILDERS, version=3, silent_env=SILENT, output=self.output
        )
        loud = mock.patch.dict(os.environ)
        loud.start()
        self.addCleanup(loud.stop)
        os.environ.pop(SILENT, None)

    def test_each_effect_is_written_once_with_its_version(self) -> None:
        path = self.folder / "chime-v3.wav"
        self.assertTrue(path.exists())
        before = path.stat().st_mtime_ns
        SoundPlayer(self.folder, BUILDERS, version=3, output=self.output)
        self.assertEqual(path.stat().st_mtime_ns, before, "not written again")

    def test_plays_the_full_volume_file(self) -> None:
        self.player.play("chime")
        self.assertEqual(self.output.played, [self.folder / "chime-v3.wav"])

    def test_quieter_volumes_play_quieter_copies_and_tidy_old_ones(self) -> None:
        full = present(self.player.path_for("chime"))
        self.player.volume = 50
        half = present(self.player.path_for("chime"))
        self.assertEqual(half.name, "chime-v3-vol050.wav")
        self.assertAlmostEqual(peak(half) / peak(full), 0.25, places=2)
        self.player.volume = 30
        quieter = present(self.player.path_for("chime"))
        self.assertFalse(half.exists(), "the old copy was removed")
        self.assertEqual(self.player.path_for("chime"), quieter, "reused, not rewritten")
        self.assertIn(quieter, self.player.files())
        self.assertIsNone(self.player.path_for("no such effect"))

    def test_nothing_plays_when_off_muted_silenced_or_unknown(self) -> None:
        self.player.enabled = False
        self.player.play("chime")
        self.player.enabled = True
        self.player.volume = 0
        self.player.play("chime")
        self.player.volume = 100
        self.player.play("no such effect")
        with mock.patch.dict(os.environ, {SILENT: "1"}):
            self.player.play("chime")
        self.assertEqual(self.output.played, [])

    def test_without_a_silencing_variable_it_always_plays(self) -> None:
        player = SoundPlayer(self.folder, BUILDERS, version=3, output=self.output)
        with mock.patch.dict(os.environ, {SILENT: "1"}):
            player.play("rise")
        self.assertEqual(self.output.played, [self.folder / "rise-v3.wav"])

    def test_a_copy_that_cant_be_written_plays_the_original(self) -> None:
        self.player.volume = 50
        with mock.patch.object(
            player_module, "write_scaled_wav", side_effect=OSError("disk full")
        ):
            self.player.play("chime")
            self.assertEqual(self.player.files(), [], "nothing loadable at this volume")
        self.assertEqual(self.output.played, [self.folder / "chime-v3.wav"])

    def test_changing_the_output_stops_the_old_one(self) -> None:
        other = Recorder()
        self.player.output = other
        self.assertEqual(self.output.stops, 1)
        self.assertIs(self.player.output, other)
        self.player.stop()
        self.assertEqual(other.stops, 1)

    def test_an_unwritable_folder_means_no_sounds_not_an_error(self) -> None:
        blocked = Path(self._dir.name) / "a file"
        blocked.write_text("not a folder", encoding="utf-8")
        player = SoundPlayer(blocked / "sounds", BUILDERS, output=self.output)
        player.play("chime")
        self.assertEqual(self.output.played, [])


class DesktopOutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = Path("effect.wav")

    def test_windows_uses_winsound(self) -> None:
        winsound = mock.Mock(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)
        with (
            mock.patch.object(output_module.sys, "platform", "win32"),
            mock.patch.object(output_module, "winsound", winsound, create=True),
        ):
            output = DesktopOutput()
            output.play(self.path)
            output.stop()
        self.assertEqual(
            [call.args for call in winsound.PlaySound.call_args_list],
            [(None, 0), (str(self.path), 7), (None, 0)],
        )

    def test_elsewhere_a_command_line_player_runs_and_is_stopped(self) -> None:
        process = mock.Mock()
        process.poll.return_value = None  # still playing
        with (
            mock.patch.object(output_module.sys, "platform", "linux"),
            mock.patch.object(output_module.shutil, "which", side_effect=[None, "/usr/bin/aplay"]),
            mock.patch.object(output_module.subprocess, "Popen", return_value=process) as popen,
        ):
            output = DesktopOutput()
            output.play(self.path)
            output.stop()
        self.assertEqual(popen.call_args.args[0], ["/usr/bin/aplay", str(self.path)])
        process.terminate.assert_called_once()

    def test_macos_prefers_afplay_and_a_finished_sound_isnt_stopped(self) -> None:
        process = mock.Mock()
        process.poll.return_value = 0  # already finished
        with (
            mock.patch.object(output_module.sys, "platform", "darwin"),
            mock.patch.object(
                output_module.shutil, "which", return_value="/usr/bin/afplay"
            ) as which,
            mock.patch.object(output_module.subprocess, "Popen", return_value=process),
        ):
            output = DesktopOutput()
            output.play(self.path)
            output.stop()
        which.assert_called_with("afplay")
        process.terminate.assert_not_called()

    def test_no_player_at_all_is_quiet(self) -> None:
        with (
            mock.patch.object(output_module.sys, "platform", "linux"),
            mock.patch.object(output_module.shutil, "which", return_value=None),
            mock.patch.object(output_module.subprocess, "Popen") as popen,
        ):
            DesktopOutput().play(self.path)
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
