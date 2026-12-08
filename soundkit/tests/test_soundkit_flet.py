"""Tests for soundkit's Flet output: loading each file once, the gain, playing and stopping."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock


@unittest.skipUnless(
    importlib.util.find_spec("flet") and importlib.util.find_spec("flet_audio"),
    "needs soundkit[flet]",
)
class FletOutputTests(unittest.TestCase):
    def setUp(self) -> None:
        from soundkit import flet as flet_output

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.chime = Path(folder.name) / "chime.wav"
        self.chime.write_bytes(b"RIFF chime")
        self.page = mock.Mock()
        made: list[mock.Mock] = []

        def audio(src: bytes) -> mock.Mock:
            made.append(mock.Mock(src=src, volume=1.0))
            return made[-1]

        with mock.patch.object(flet_output.fta, "Audio", side_effect=audio):
            self.output = flet_output.FletOutput(
                self.page, [self.chime, Path(folder.name) / "missing.wav"]
            )
        self.made = made

    def test_each_file_that_exists_is_loaded_up_front(self) -> None:
        self.assertEqual([audio.src for audio in self.made], [b"RIFF chime"])

    def test_play_starts_the_audio_at_the_gain_and_stop_pauses_it(self) -> None:
        self.output.set_gain(1.5)  # clamped to 1: unchanged, so no update
        self.output.play(self.chime)
        audio = self.made[0]
        audio.update.assert_not_called()
        self.page.run_task.assert_called_with(audio.play)
        self.output.set_gain(0.25)
        self.output.play(self.chime)
        self.assertEqual(audio.volume, 0.25)
        audio.update.assert_called_once()
        self.page.run_task.assert_any_call(audio.pause)

    def test_an_unknown_file_plays_nothing(self) -> None:
        self.output.play(Path("elsewhere.wav"))
        self.page.run_task.assert_not_called()


if __name__ == "__main__":
    unittest.main()
