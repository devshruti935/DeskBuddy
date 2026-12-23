"""Fetch only official DeskBuddy releases, and verify the downloaded payload."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

RELEASE_ORIGIN = "https://deskbuddy-seven.vercel.app"
MANIFEST_URL = RELEASE_ORIGIN + "/update.json"
INSTALLER_URL = RELEASE_ORIGIN + "/DeskBuddySetup.exe"
MAX_MANIFEST = 16384
MAX_INSTALLER = 256 * 1024 * 1024
CHUNK_SIZE = 256 * 1024


class UpdateError(Exception):
    pass


class UpdateCancelled(UpdateError):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "Unexpected update server redirect", headers, fp)


def _request(url):
    return build_opener(_NoRedirect()).open(Request(url, headers={
        "User-Agent": "DeskBuddy-Updater", "Cache-Control": "no-cache", "Accept-Encoding": "identity"}), timeout=15)


def version_key(version):
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}(?:\.[0-9]{1,4})?", version):
        raise UpdateError("Invalid release version.")
    parts = tuple(map(int, version.split(".")))
    return parts + (0,) * (3 - len(parts))


@dataclass(frozen=True)
class Release:
    version: str
    size: int
    sha256: str


def parse_manifest(data):
    try:
        record = json.loads(data)
        if not isinstance(record, dict) or record.get("schema") != 1 or record.get("installer") != "DeskBuddySetup.exe":
            raise UpdateError("Unsupported update manifest.")
        version, size, digest = record["version"], record["size"], record["sha256"]
        version_key(version)
        if type(size) is not int or not 0 < size <= MAX_INSTALLER:
            raise UpdateError("Invalid installer size.")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise UpdateError("Invalid installer checksum.")
        return Release(version, size, digest)
    except (KeyError, TypeError, ValueError, UnicodeError) as error:
        raise UpdateError("Invalid update manifest.") from error


def check_release(current_version, opener=_request):
    # Bust intermediary caches so a manual check sees the latest deployment.
    with opener(MANIFEST_URL + "?t=" + str(int(time.time()))) as response:
        data = response.read(MAX_MANIFEST + 1)
    if len(data) > MAX_MANIFEST:
        raise UpdateError("Update manifest is too large.")
    release = parse_manifest(data)
    return release if version_key(release.version) > version_key(current_version) else None


def download_release(release, directory: Path, progress, cancelled, opener=_request):
    """Download to a new file, deleting incomplete or mismatched payloads."""
    version_key(release.version)
    directory.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 300
    path = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, prefix="DeskBuddySetup-" + release.version + "-", suffix=".exe", delete=False) as target:
            path = Path(target.name)
            digest = hashlib.sha256()
            received = 0
            with opener(INSTALLER_URL + "?v=" + release.version) as response:
                while True:
                    if cancelled():
                        raise UpdateCancelled("Download cancelled.")
                    if time.monotonic() > deadline:
                        raise UpdateError("The download timed out.")
                    chunk = response.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > release.size:
                        raise UpdateError("The installer is larger than expected.")
                    digest.update(chunk)
                    target.write(chunk)
                    progress(received, release.size)
            if cancelled():
                raise UpdateCancelled("Download cancelled.")
            if received != release.size or digest.hexdigest() != release.sha256:
                raise UpdateError("The download did not match the official installer checksum. Try again later.")
        return path
    except BaseException:
        if path is not None:
            path.unlink(missing_ok=True)
        raise
