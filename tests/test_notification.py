from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from desktop_buddy import notification


class NotificationTests(TestCase):
    def test_focus_and_reminder_select_distinct_clips(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for filename in notification.CLIPS.values():
                (root / filename).write_bytes(b"test")
            with patch.object(notification, "SOUND_DIRECTORY", root), \
                 patch.object(notification, "_play_mp3", return_value=True) as play, \
                 patch.object(notification, "_play_system_alert") as fallback:
                notification.play_alert("focus")
                notification.play_alert("reminder")
                self.assertEqual(play.call_args_list[0].args, (root / notification.CLIPS["focus"], "focus"))
                self.assertEqual(play.call_args_list[1].args, (root / notification.CLIPS["reminder"], "reminder"))
                fallback.assert_not_called()

    def test_missing_file_falls_back(self):
        with TemporaryDirectory() as directory, \
             patch.object(notification, "SOUND_DIRECTORY", Path(directory)), \
             patch.object(notification, "_play_mp3") as play, \
             patch.object(notification, "_play_system_alert") as fallback:
            notification.play_alert("focus")
            play.assert_not_called()
            fallback.assert_called_once()

    def test_converted_wav_is_preferred(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            focus = (root / notification.CLIPS["focus"]).with_suffix(".wav")
            focus.write_bytes(b"test")
            with patch.object(notification, "SOUND_DIRECTORY", root), \
                 patch.object(notification, "_play_wav", return_value=True) as wav, \
                 patch.object(notification, "_play_mp3") as mp3:
                notification.play_alert("focus")
                wav.assert_called_once_with(focus)
                mp3.assert_not_called()
