import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from desktop_buddy.update_client import (MAX_MANIFEST, Release, UpdateCancelled, UpdateError,
    INSTALLER_URL, MANIFEST_URL, check_release, download_release, parse_manifest, version_key)


def manifest(version="1.6", payload=b"MZ test installer"):
    return json.dumps({"schema": 1, "version": version, "installer": "DeskBuddySetup.exe",
                       "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}).encode()


class UpdateClientTests(TestCase):
    def test_version_comparison_and_current_release(self):
        self.assertGreater(version_key("1.10"), version_key("1.9"))
        self.assertEqual(version_key("1.5.0"), version_key("1.5"))
        self.assertIsNone(check_release("1.5", lambda _: io.BytesIO(manifest("1.5"))))
        self.assertIsNone(check_release("2.0", lambda _: io.BytesIO(manifest("1.5"))))
        seen = []
        def opener(url):
            seen.append(url)
            return io.BytesIO(manifest("1.6"))
        self.assertEqual(check_release("1.5", opener).version, "1.6")
        self.assertTrue(seen[0].startswith(MANIFEST_URL + "?t="))

    def test_reject_invalid_manifest_and_untrusted_installer(self):
        for invalid in (b"bad json", b"[]", b"{}", manifest("1.6-evil")):
            with self.subTest(invalid=invalid), self.assertRaises(UpdateError):
                parse_manifest(invalid)
        for key, value in (("installer", "https://elsewhere.example/file.exe"), ("size", -1), ("sha256", "bad")):
            record = json.loads(manifest()); record[key] = value
            with self.subTest(key=key), self.assertRaises(UpdateError):
                parse_manifest(json.dumps(record))
        with self.assertRaises(UpdateError):
            check_release("1.5", lambda _: io.BytesIO(b"x" * (MAX_MANIFEST + 1)))

    def test_verified_download_and_progress(self):
        payload = b"MZ test installer"
        release = parse_manifest(manifest(payload=payload))
        progress = []
        with TemporaryDirectory() as folder:
            seen = []
            def opener(url):
                seen.append(url)
                return io.BytesIO(payload)
            result = download_release(release, Path(folder), lambda a,b: progress.append((a,b)), lambda: False, opener)
            self.assertEqual(result.read_bytes(), payload)
            self.assertEqual(seen, [INSTALLER_URL + "?v=1.6"])
            self.assertEqual(progress[-1], (len(payload), len(payload)))

    def test_corrupt_and_cancelled_downloads_leave_no_file(self):
        payload = b"MZ test installer"
        release = parse_manifest(manifest(payload=payload))
        with TemporaryDirectory() as folder:
            directory = Path(folder)
            for corrupted in (b"X" * len(payload), payload[:-1], payload + b"extra"):
                with self.subTest(corrupted=corrupted), self.assertRaises(UpdateError):
                    download_release(release, directory, lambda *_: None, lambda: False, lambda _: io.BytesIO(corrupted))
                self.assertEqual(list(directory.iterdir()), [])
            with self.assertRaises(UpdateCancelled):
                download_release(release, directory, lambda *_: None, lambda: True, lambda _: io.BytesIO(payload))
            self.assertEqual(list(directory.iterdir()), [])
