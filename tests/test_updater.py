import base64
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from checkpause.core import updater as updater_module
from checkpause.core.updater import (
    FALLBACK_MANIFEST_URLS,
    MANIFEST_URLS,
    PRIMARY_MANIFEST_URLS,
    UpdateCheckError,
    UpdateDownloadCancelledError,
    UpdateDownloadError,
    UpdateInfo,
    check_for_update,
    download_update,
    is_newer,
    parse_version,
    platform_key,
)

_REAL_UPDATE_PUBLIC_KEY = updater_module.UPDATE_PUBLIC_KEY
_REAL_RETRY_DELAY = updater_module.DOWNLOAD_RETRY_DELAY


def setUpModule():
    # The legacy tests use unsigned fixtures; signature tests opt back in with
    # their own key.
    updater_module.UPDATE_PUBLIC_KEY = ""
    # Retries must not make the suite wait between attempts.
    updater_module.DOWNLOAD_RETRY_DELAY = 0


def tearDownModule():
    updater_module.UPDATE_PUBLIC_KEY = _REAL_UPDATE_PUBLIC_KEY
    updater_module.DOWNLOAD_RETRY_DELAY = _REAL_RETRY_DELAY


def _is_url_map(value):
    """A {url: response} map is told apart from a manifest by its keys."""
    return isinstance(value, dict) and all(
        isinstance(key, str) and key.startswith("http") for key in value
    )


class FakeOpener:
    """Stands in for urllib so the tests never touch the network.

    `responses` is either a single response applied to every URL, or a
    {url: response} mapping. A response may be a dict (encoded as JSON),
    raw bytes, or an exception instance to raise.
    """

    def __init__(self, responses):
        self._responses = responses
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        response = self._responses
        if _is_url_map(response):
            response = self._responses.get(url)
        if isinstance(response, Exception):
            raise response
        if response is None:
            raise OSError("no response configured")
        if isinstance(response, bytes):
            return response
        return json.dumps(response).encode("utf-8")


class FakeDownloadResponse:
    def __init__(self, payload, url="https://example.com/update.zip", content_length=None):
        self._payload = io.BytesIO(payload)
        length = len(payload) if content_length is None else content_length
        self.headers = {"Content-Length": str(length)}
        self._url = url

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self._payload.close()

    def geturl(self):
        return self._url

    def read(self, size):
        return self._payload.read(size)


def _update_archive(version, installer=b"MZtest installer"):
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr(f"CheckPause_Setup_{version}.exe", installer)
    return payload.getvalue()


class UpdateDownloadTests(unittest.TestCase):
    def test_downloads_and_extracts_the_versioned_installer(self):
        version = "2.0.5"
        payload = _update_archive(version)
        response = FakeDownloadResponse(payload)
        progress = []
        with tempfile.TemporaryDirectory() as temp_dir:
            installer_path = download_update(
                "https://example.com/update.zip",
                version,
                progress=lambda downloaded, total: progress.append((downloaded, total)),
                download_dir=temp_dir,
                opener=lambda *_args, **_kwargs: response,
            )
            with open(installer_path, "rb") as installer:
                self.assertEqual(installer.read(), b"MZtest installer")
        self.assertEqual(progress[-1], (len(payload), len(payload)))

    def test_rejects_non_https_download_urls(self):
        with self.assertRaises(UpdateDownloadError):
            download_update("http://example.com/update.zip", "2.0.5")

    def test_rejects_malformed_download_urls(self):
        with self.assertRaises(UpdateDownloadError):
            download_update("https://[", "2.0.5")

    def test_rejects_redirects_away_from_https(self):
        response = FakeDownloadResponse(
            _update_archive("2.0.5"),
            url="http://example.com/update.zip",
        )
        with tempfile.TemporaryDirectory() as temp_dir, self.assertRaises(UpdateDownloadError):
            download_update(
                "https://example.com/update.zip",
                "2.0.5",
                download_dir=temp_dir,
                opener=lambda *_args, **_kwargs: response,
            )

    def test_rejects_an_archive_without_the_expected_installer(self):
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("other.exe", b"MZnot the app")
        response = FakeDownloadResponse(payload.getvalue())
        with tempfile.TemporaryDirectory() as temp_dir, self.assertRaises(UpdateDownloadError):
            download_update(
                "https://example.com/update.zip",
                "2.0.5",
                download_dir=temp_dir,
                opener=lambda *_args, **_kwargs: response,
            )

    def test_rejects_a_truncated_download(self):
        payload = _update_archive("2.0.5")
        response = FakeDownloadResponse(payload, content_length=len(payload) + 1)
        with tempfile.TemporaryDirectory() as temp_dir, self.assertRaises(UpdateDownloadError):
            download_update(
                "https://example.com/update.zip",
                "2.0.5",
                download_dir=temp_dir,
                opener=lambda *_args, **_kwargs: response,
            )

    def test_cancellation_stops_before_network_access(self):
        with self.assertRaises(UpdateDownloadCancelledError):
            download_update(
                "https://example.com/update.zip",
                "2.0.5",
                should_cancel=lambda: True,
                opener=lambda *_args, **_kwargs: self.fail("network must not be used"),
            )

    def test_cancellation_removes_the_partial_archive(self):
        payload = _update_archive("2.0.5")
        response = FakeDownloadResponse(payload)
        checks = iter((False, False, True))
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                download_update(
                    "https://example.com/update.zip",
                    "2.0.5",
                    should_cancel=lambda: next(checks),
                    download_dir=temp_dir,
                    opener=lambda *_args, **_kwargs: response,
                )
            except UpdateDownloadCancelledError:
                pass
            else:
                self.fail("the update download should be cancelled")
            partial_path = (
                Path(temp_dir) / "CheckPause" / "updates" / "CheckPause_Setup_2.0.5.zip.part"
            )
            self.assertFalse(partial_path.exists())

    def test_rejects_version_strings_that_could_escape_the_update_folder(self):
        with self.assertRaises(UpdateDownloadError):
            download_update("https://example.com/update.zip", "../2.0.5")


class FakeRangeResponse:
    """A 206 reply carrying the bytes after ``start``, as R2 does."""

    def __init__(self, payload, start, url="https://example.com/update.zip"):
        self._body = io.BytesIO(payload[start:])
        self.headers = {
            "Content-Length": str(len(payload) - start),
            "Content-Range": f"bytes {start}-{len(payload) - 1}/{len(payload)}",
        }
        self.status = 206
        self._url = url

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self._body.close()

    def geturl(self):
        return self._url

    def read(self, size):
        return self._body.read(size)


class DroppedResponse:
    """Sends half the archive, then drops the connection like a lost Wi-Fi link."""

    def __init__(self, payload, drop_after):
        self._payload = payload
        self._drop_after = drop_after
        self.headers = {"Content-Length": str(len(payload))}
        self._reads = 0

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        pass

    def geturl(self):
        return "https://example.com/update.zip"

    def read(self, _size):
        self._reads += 1
        if self._reads == 1:
            return self._payload[: self._drop_after]
        raise OSError("connection reset")


def _range_start(request_object):
    value = request_object.headers.get("Range")
    if not value:
        return 0
    return int(value.removeprefix("bytes=").split("-")[0])


class DownloadRetryTests(unittest.TestCase):
    def test_resumes_after_a_dropped_connection(self):
        version = "2.0.5"
        payload = _update_archive(version)
        half = len(payload) // 2
        requested_ranges = []

        def opener(request_object, timeout=None):
            start = _range_start(request_object)
            requested_ranges.append(start)
            if start:
                return FakeRangeResponse(payload, start)
            return DroppedResponse(payload, half)

        progress = []
        with tempfile.TemporaryDirectory() as temp_dir:
            installer_path = download_update(
                "https://example.com/update.zip",
                version,
                progress=lambda downloaded, total: progress.append((downloaded, total)),
                download_dir=temp_dir,
                opener=opener,
                expected_sha256=hashlib.sha256(payload).hexdigest(),
            )
            with open(installer_path, "rb") as installer:
                self.assertEqual(installer.read(), b"MZtest installer")

        # The retry asked for the bytes after the half already written.
        self.assertEqual(requested_ranges, [0, half])
        self.assertEqual(progress[-1], (len(payload), len(payload)))
        self.assertIn((half, len(payload)), progress)

    def test_restarts_when_the_server_ignores_the_range_request(self):
        version = "2.0.5"
        payload = _update_archive(version)
        requested_ranges = []

        def opener(request_object, timeout=None):
            start = _range_start(request_object)
            requested_ranges.append(start)
            if start:
                # A 200 reply ignores Range and sends the whole archive again.
                return FakeDownloadResponse(payload)
            return DroppedResponse(payload, len(payload) // 2)

        with tempfile.TemporaryDirectory() as temp_dir:
            installer_path = download_update(
                "https://example.com/update.zip",
                version,
                download_dir=temp_dir,
                opener=opener,
            )
            with open(installer_path, "rb") as installer:
                self.assertEqual(installer.read(), b"MZtest installer")

        self.assertEqual(requested_ranges, [0, len(payload) // 2])

    def test_gives_up_after_the_last_attempt(self):
        version = "2.0.5"
        payload = _update_archive(version)
        attempts = []

        def opener(_request_object, timeout=None):
            attempts.append(timeout)
            return DroppedResponse(payload, 0)

        with tempfile.TemporaryDirectory() as temp_dir, self.assertRaises(UpdateDownloadError):
            download_update(
                "https://example.com/update.zip",
                version,
                download_dir=temp_dir,
                opener=opener,
            )

        self.assertEqual(len(attempts), updater_module.DOWNLOAD_ATTEMPTS)


class VersionTests(unittest.TestCase):
    def test_parse_version_splits_on_dots(self):
        self.assertEqual(parse_version("1.5.1"), (1, 5, 1))

    def test_parse_version_tolerates_junk(self):
        self.assertEqual(parse_version("1.5"), (1, 5))
        self.assertEqual(parse_version(""), (0,))

    def test_is_newer(self):
        self.assertTrue(is_newer("1.5.1", "1.5.0"))
        self.assertTrue(is_newer("1.6", "1.5.9"))
        self.assertTrue(is_newer("1.5.0.1", "1.5.0"))

    def test_is_not_newer(self):
        self.assertFalse(is_newer("1.5.0", "1.5.0"))
        self.assertFalse(is_newer("1.4.9", "1.5.0"))


class CheckForUpdateTests(unittest.TestCase):
    def test_reports_a_newer_release(self):
        opener = FakeOpener(
            {
                "latest": "1.5.1",
                "url": "https://example.com/CheckPause_Setup_1.5.1.exe",
                "notes": "fixes a crash",
            }
        )
        info = check_for_update(current="1.5.0", opener=opener)
        self.assertEqual(
            info,
            UpdateInfo(
                version="1.5.1",
                url="https://example.com/CheckPause_Setup_1.5.1.exe",
                notes="fixes a crash",
            ),
        )

    def test_reports_release_notes_in_both_languages(self):
        opener = FakeOpener(
            {
                "latest": "1.5.1",
                "url": "https://example.com/CheckPause_Setup_1.5.1.exe",
                "notes": "修复崩溃",
                "notes_en": "Fixes a crash",
            }
        )
        info = check_for_update(current="1.5.0", opener=opener)
        self.assertEqual(info.notes_for("zh-CN"), "修复崩溃")
        self.assertEqual(info.notes_for("en-US"), "Fixes a crash")

    def test_english_falls_back_to_chinese_notes_when_missing(self):
        opener = FakeOpener(
            {
                "latest": "1.5.1",
                "url": "https://example.com/CheckPause_Setup_1.5.1.exe",
                "notes": "修复崩溃",
            }
        )
        info = check_for_update(current="1.5.0", opener=opener)
        self.assertEqual(info.notes_for("en-US"), "修复崩溃")

    def test_stays_quiet_when_already_current(self):
        opener = FakeOpener({"latest": "1.5.0", "url": "https://example.com/setup.exe"})
        self.assertIsNone(check_for_update(current="1.5.0", opener=opener))

    def test_ignores_a_manifest_without_a_download_url(self):
        opener = FakeOpener({"latest": "1.5.1"})
        self.assertIsNone(check_for_update(current="1.5.0", opener=opener))

    def test_survives_one_mirror_being_blocked(self):
        opener = FakeOpener(
            {
                MANIFEST_URLS[0]: OSError("blocked"),
                MANIFEST_URLS[1]: {
                    "latest": "1.5.1",
                    "url": "https://example.com/setup.exe",
                },
            }
        )
        self.assertIsNotNone(check_for_update(current="1.5.0", opener=opener))
        # Mirrors are fetched concurrently, so only the set is deterministic.
        self.assertEqual(sorted(opener.calls), sorted(MANIFEST_URLS))

    def test_prefers_the_newer_manifest_when_a_mirror_is_stale(self):
        # The bug behind v1.6.1: jsDelivr served a cached manifest two versions
        # behind, and "the first mirror that answers wins" hid the release.
        opener = FakeOpener(
            {
                MANIFEST_URLS[0]: {
                    "latest": "1.5.3",
                    "url": "https://example.com/setup-1.5.3.exe",
                    "notes": "stale copy",
                },
                MANIFEST_URLS[1]: {
                    "latest": "1.6.0",
                    "url": "https://example.com/setup-1.6.0.exe",
                    "notes": "authoritative",
                },
            }
        )
        info = check_for_update(current="1.5.3", opener=opener)
        self.assertEqual(info.version, "1.6.0")
        self.assertEqual(info.url, "https://example.com/setup-1.6.0.exe")
        self.assertEqual(info.notes, "authoritative")

    def test_keeps_the_newest_version_when_the_first_mirror_is_ahead(self):
        opener = FakeOpener(
            {
                MANIFEST_URLS[0]: {
                    "latest": "1.7.0",
                    "url": "https://example.com/setup-1.7.0.exe",
                },
                MANIFEST_URLS[1]: {
                    "latest": "1.6.0",
                    "url": "https://example.com/setup-1.6.0.exe",
                },
            }
        )
        self.assertEqual(check_for_update(current="1.5.4", opener=opener).version, "1.7.0")

    def test_stays_quiet_when_every_mirror_is_behind(self):
        opener = FakeOpener(
            {
                MANIFEST_URLS[0]: {
                    "latest": "1.5.3",
                    "url": "https://example.com/setup-1.5.3.exe",
                },
                MANIFEST_URLS[1]: {
                    "latest": "1.6.0",
                    "url": "https://example.com/setup-1.6.0.exe",
                },
            }
        )
        self.assertIsNone(check_for_update(current="1.6.0", opener=opener))

    def test_survives_broken_json(self):
        opener = FakeOpener(b"{not json")
        self.assertIsNone(check_for_update(current="1.5.0", opener=opener))

    def test_survives_a_manifest_that_is_not_an_object(self):
        opener = FakeOpener(b"[1, 2, 3]")
        self.assertIsNone(check_for_update(current="1.5.0", opener=opener))

    def test_survives_being_offline(self):
        opener = FakeOpener(OSError("offline"))
        self.assertIsNone(check_for_update(current="1.5.0", opener=opener))

    def test_strict_mode_raises_when_offline(self):
        opener = FakeOpener(OSError("offline"))
        with self.assertRaises(UpdateCheckError):
            check_for_update(current="1.5.0", opener=opener, strict=True)

    def test_strict_mode_still_reports_being_current(self):
        opener = FakeOpener({"latest": "1.5.0", "url": "https://example.com/setup.exe"})
        self.assertIsNone(check_for_update(current="1.5.0", opener=opener, strict=True))


class QuickCheckTests(unittest.TestCase):
    """A manual check trusts the project's own server and must not wait on GitHub."""

    def test_the_primary_mirror_comes_first(self):
        self.assertEqual(MANIFEST_URLS[0], PRIMARY_MANIFEST_URLS[0])
        self.assertEqual(
            list(MANIFEST_URLS),
            list(PRIMARY_MANIFEST_URLS) + list(FALLBACK_MANIFEST_URLS),
        )

    def test_quick_answers_from_the_primary_and_skips_the_fallbacks(self):
        opener = FakeOpener(
            {
                PRIMARY_MANIFEST_URLS[0]: {
                    "latest": "1.6.0",
                    "url": "https://example.com/setup-1.6.0.exe",
                },
                FALLBACK_MANIFEST_URLS[0]: {
                    "latest": "1.7.0",
                    "url": "https://example.com/setup-1.7.0.exe",
                },
                FALLBACK_MANIFEST_URLS[1]: OSError("blocked"),
            }
        )
        info = check_for_update(current="1.5.0", opener=opener, quick=True)
        self.assertEqual(info.version, "1.6.0")
        # The slow fallbacks were never even asked.
        self.assertEqual(opener.calls, [PRIMARY_MANIFEST_URLS[0]])

    def test_quick_falls_back_when_the_primary_is_down(self):
        opener = FakeOpener(
            {
                PRIMARY_MANIFEST_URLS[0]: OSError("down"),
                FALLBACK_MANIFEST_URLS[0]: OSError("blocked"),
                FALLBACK_MANIFEST_URLS[1]: {
                    "latest": "1.6.0",
                    "url": "https://example.com/setup-1.6.0.exe",
                },
            }
        )
        info = check_for_update(current="1.5.0", opener=opener, quick=True)
        self.assertEqual(info.version, "1.6.0")
        self.assertEqual(sorted(opener.calls), sorted(MANIFEST_URLS))

    def test_quick_trusts_the_primary_up_to_date_answer(self):
        # This is the whole point of quick mode: "you are current" is answered
        # by the uncached primary instead of waiting for the fallbacks. The
        # thorough check still catches a primary whose copy went stale.
        opener = FakeOpener(
            {
                PRIMARY_MANIFEST_URLS[0]: {
                    "latest": "1.5.0",
                    "url": "https://example.com/setup-1.5.0.exe",
                },
                FALLBACK_MANIFEST_URLS[0]: {
                    "latest": "1.6.0",
                    "url": "https://example.com/setup-1.6.0.exe",
                },
                FALLBACK_MANIFEST_URLS[1]: OSError("blocked"),
            }
        )
        self.assertIsNone(check_for_update(current="1.5.0", opener=opener, quick=True))
        self.assertEqual(check_for_update(current="1.5.0", opener=opener).version, "1.6.0")

    def test_quick_still_raises_in_strict_mode_when_nothing_answers(self):
        opener = FakeOpener(OSError("offline"))
        with self.assertRaises(UpdateCheckError):
            check_for_update(current="1.5.0", opener=opener, strict=True, quick=True)


class PlatformKeyTests(unittest.TestCase):
    def test_windows_maps_to_x86_64_and_arm64(self):
        self.assertEqual(platform_key("win32", "AMD64"), "windows-x86_64")
        self.assertEqual(platform_key("win32", "ARM64"), "windows-arm64")

    def test_macos_maps_to_x86_64_and_arm64(self):
        self.assertEqual(platform_key("darwin", "x86_64"), "macos-x86_64")
        self.assertEqual(platform_key("darwin", "arm64"), "macos-arm64")


class PlatformDownloadTests(unittest.TestCase):
    """One manifest must be able to serve Windows and macOS at once."""

    def _manifest(self):
        return {
            "latest": "1.7.3",
            "url": "https://example.com/CheckPause_Setup_1.7.3.exe",
            "urls": {
                "windows-x86_64": "https://example.com/CheckPause_Setup_1.7.3.exe",
                "macos-arm64": "https://example.com/CheckPause-1.7.3-arm64.dmg",
                "macos-x86_64": "https://example.com/CheckPause-1.7.3-x64.dmg",
            },
        }

    def test_macos_gets_the_disk_image(self):
        opener = FakeOpener(self._manifest())
        info = check_for_update(current="1.7.2", opener=opener, key="macos-arm64")
        self.assertEqual(info.url, "https://example.com/CheckPause-1.7.3-arm64.dmg")

    def test_windows_gets_the_installer(self):
        opener = FakeOpener(self._manifest())
        info = check_for_update(current="1.7.2", opener=opener, key="windows-x86_64")
        self.assertEqual(info.url, "https://example.com/CheckPause_Setup_1.7.3.exe")

    def test_macos_stays_quiet_for_a_legacy_url_only_manifest(self):
        # The old manifest's single url is a Windows .exe; offering it to a
        # macOS client would send the user to an unusable file.
        opener = FakeOpener({"latest": "1.7.3", "url": "https://example.com/setup.exe"})
        self.assertIsNone(check_for_update(current="1.7.2", opener=opener, key="macos-arm64"))

    def test_windows_still_reads_a_legacy_url_only_manifest(self):
        opener = FakeOpener({"latest": "1.7.3", "url": "https://example.com/setup.exe"})
        info = check_for_update(current="1.7.2", opener=opener, key="windows-x86_64")
        self.assertEqual(info.url, "https://example.com/setup.exe")

    def test_macos_stays_quiet_when_its_key_is_absent(self):
        opener = FakeOpener(
            {
                "latest": "1.7.3",
                "url": "https://example.com/setup.exe",
                "urls": {"windows-x86_64": "https://example.com/setup.exe"},
            }
        )
        self.assertIsNone(check_for_update(current="1.7.2", opener=opener, key="macos-arm64"))

    def test_windows_falls_back_to_url_when_the_map_omits_it(self):
        opener = FakeOpener(
            {
                "latest": "1.7.3",
                "url": "https://example.com/setup.exe",
                "urls": {"macos-arm64": "https://example.com/setup.dmg"},
            }
        )
        info = check_for_update(current="1.7.2", opener=opener, key="windows-x86_64")
        self.assertEqual(info.url, "https://example.com/setup.exe")


class SignedManifestTests(unittest.TestCase):
    def setUp(self):
        self.private = Ed25519PrivateKey.generate()
        public = self.private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        updater_module.UPDATE_PUBLIC_KEY = base64.b64encode(public).decode("ascii")
        self.addCleanup(setattr, updater_module, "UPDATE_PUBLIC_KEY", "")
        self.payload = _update_archive("2.0.0")
        self.digest = hashlib.sha256(self.payload).hexdigest()

    def _manifest(self):
        return {
            "latest": "2.0.0",
            "urls": {"windows-x86_64": "https://example.com/update.zip"},
            "sha256": {"windows-x86_64": self.digest},
            "notes": "signed",
        }

    def _signed(self, manifest):
        body = {key: value for key, value in manifest.items() if key != "sig"}
        message = json.dumps(
            body, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return dict(
            manifest,
            sig=base64.b64encode(self.private.sign(message)).decode("ascii"),
        )

    def test_a_signed_manifest_is_accepted_with_its_hash(self):
        opener = FakeOpener(self._signed(self._manifest()))
        info = check_for_update(current="1.0.0", opener=opener, key="windows-x86_64")
        self.assertIsNotNone(info)
        self.assertEqual(info.sha256, self.digest)

    def test_a_tampered_manifest_is_rejected(self):
        manifest = self._signed(self._manifest())
        manifest["notes"] = "tampered"
        self.assertIsNone(
            check_for_update(
                current="1.0.0",
                opener=FakeOpener(manifest),
                key="windows-x86_64",
            )
        )

    def test_a_manifest_without_a_signature_is_rejected(self):
        self.assertIsNone(
            check_for_update(
                current="1.0.0",
                opener=FakeOpener(self._manifest()),
                key="windows-x86_64",
            )
        )

    def test_a_signed_windows_manifest_needs_an_archive_hash(self):
        manifest = self._manifest()
        manifest.pop("sha256")
        self.assertIsNone(
            check_for_update(
                current="1.0.0",
                opener=FakeOpener(self._signed(manifest)),
                key="windows-x86_64",
            )
        )

    def test_the_committed_manifest_verifies_with_the_shipped_key(self):
        updater_module.UPDATE_PUBLIC_KEY = _REAL_UPDATE_PUBLIC_KEY
        try:
            manifest = json.loads(
                Path(__file__)
                .resolve()
                .parents[1]
                .joinpath("version.json")
                .read_text(encoding="utf-8")
            )
            self.assertIsNotNone(updater_module._verify_manifest(manifest))
        finally:
            updater_module.UPDATE_PUBLIC_KEY = ""


class DownloadHashTests(unittest.TestCase):
    def test_a_matching_hash_is_accepted(self):
        version = "2.0.5"
        payload = _update_archive(version)
        digest = hashlib.sha256(payload).hexdigest()
        response = FakeDownloadResponse(payload)
        with tempfile.TemporaryDirectory() as temp_dir:
            installer_path = download_update(
                "https://example.com/update.zip",
                version,
                download_dir=temp_dir,
                opener=lambda *_args, **_kwargs: response,
                expected_sha256=digest,
            )
            self.assertTrue(Path(installer_path).exists())

    def test_a_mismatched_hash_is_rejected(self):
        version = "2.0.5"
        response = FakeDownloadResponse(_update_archive(version))
        with tempfile.TemporaryDirectory() as temp_dir, self.assertRaises(UpdateDownloadError):
            download_update(
                "https://example.com/update.zip",
                version,
                download_dir=temp_dir,
                opener=lambda *_args, **_kwargs: response,
                expected_sha256="0" * 64,
            )

    def test_a_malformed_expected_hash_is_rejected(self):
        with self.assertRaises(UpdateDownloadError):
            download_update(
                "https://example.com/update.zip",
                "2.0.5",
                expected_sha256="not-a-hash",
            )


if __name__ == "__main__":
    unittest.main()
