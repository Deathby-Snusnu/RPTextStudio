"""Network-free staging, redirect, limit, cancellation and revalidation checks."""
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import urllib.request

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import app_update_download as dl
from app_updates import LATEST_RELEASE_PATH, RELEASES_URL
from github_request_manager import RequestGuardError
from update_trust import (InstallerManifest, MANIFEST_NAME, SIGNATURE_NAME,
                          UpdateCancelled, UpdateTrustError, manifest_bytes)

VERSION = "2.6.2"
COMMIT = "a" * 40
NAME = f"RPTextStudio-Setup-{VERSION}.exe"
EXE = b"MZ-original-release-bytes"


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        key = Ed25519PrivateKey.generate()
        self.keys = (key.public_key().public_bytes_raw().hex(),)
        raw = manifest_bytes(InstallerManifest(VERSION, COMMIT, len(EXE), hashlib.sha256(EXE).hexdigest()))
        self.files = {MANIFEST_NAME: raw, SIGNATURE_NAME: key.sign(raw), NAME: EXE}
        self.release = {"tag_name": "v" + VERSION, "draft": False, "prerelease": False,
                        "published_at": "2026-12-27T18:00:00Z", "body": "Release notes", "assets": [
                            {"name": name, "state": "uploaded", "size": len(data),
                             "browser_download_url": f"{RELEASES_URL}/download/v{VERSION}/{name}"}
                            for name, data in self.files.items()]}
        self.fetch = Mock(side_effect=lambda path: self.release if path == LATEST_RELEASE_PATH else {"sha": COMMIT})
        self.download = Mock(side_effect=self.write)
        self.mkdtemp = patch.object(dl.tempfile, "mkdtemp", side_effect=lambda **kw: self._directory())
        self.mkdtemp.start()
        self.addCleanup(self.mkdtemp.stop)
        self.paths = []

    def _directory(self):
        path = self.root / f"stage-{len(self.paths)}"
        self.paths.append(path)
        path.mkdir()
        return str(path)

    def write(self, asset, destination, **kwargs):
        destination.write_bytes(self.files[asset.name])

    def stage(self, **kw):
        args = {"installed_version": "2.6.1", "keys_hex": self.keys,
                "fetch": self.fetch, "download": self.download}
        args.update(kw)
        return dl.stage_update(VERSION, **args)

    def assert_clean(self):
        self.assertFalse(any(path.exists() for path in self.paths))

    def test_signed_staging_and_revalidation(self):
        stage = self.stage()
        self.assertEqual(self.fetch.call_args_list[1].args[0], f"/repos/Deathby-Snusnu/RPTextStudio/commits/v{VERSION}")
        self.assertEqual([call.args[0].name for call in self.download.call_args_list],
                         [MANIFEST_NAME, SIGNATURE_NAME, NAME])
        self.assertEqual(stage.installer.read_bytes(), EXE)
        self.assertEqual(dl.verify_staged(stage, installed_version="2.6.1", keys_hex=self.keys).commit, COMMIT)
        stage.installer.write_bytes(EXE[:-1] + b"!")
        with self.assertRaises(UpdateTrustError):
            dl.verify_staged(stage, installed_version="2.6.1", keys_hex=self.keys)

    def test_no_key_no_network_or_staging(self):
        with self.assertRaises(UpdateTrustError):
            self.stage(keys_hex=())
        self.fetch.assert_not_called()
        self.download.assert_not_called()
        self.assertEqual(self.paths, [])

    def test_unsigned_release_never_downloads(self):
        self.release["assets"] = [a for a in self.release["assets"] if a["name"] != SIGNATURE_NAME]
        with self.assertRaises(UpdateTrustError):
            self.stage()
        self.download.assert_not_called()
        self.assert_clean()

    def test_invalid_signature_stops_before_exe_and_cleans(self):
        self.files[SIGNATURE_NAME] = b"x" * 64
        with self.assertRaises(UpdateTrustError):
            self.stage()
        self.assertEqual(self.download.call_count, 2)
        self.assert_clean()

    def test_invalid_installer_hash_cleans(self):
        self.files[NAME] = EXE[:-1] + b"!"
        with self.assertRaises(UpdateTrustError):
            self.stage()
        self.assertEqual(self.download.call_count, 3)
        self.assert_clean()

    def test_wrong_commit_stops_before_exe(self):
        self.fetch.side_effect = lambda path: self.release if path == LATEST_RELEASE_PATH else {"sha": "b" * 40}
        with self.assertRaises(UpdateTrustError):
            self.stage()
        self.assertEqual(self.download.call_count, 2)
        self.assert_clean()

    def test_installer_metadata_size_disagreement(self):
        self.release["assets"][2]["size"] += 1
        with self.assertRaises(UpdateTrustError):
            self.stage()
        self.assertEqual(self.download.call_count, 2)
        self.assert_clean()

    def test_changed_release_prerelease_and_downgrade(self):
        for mutation in ({"tag_name": "v2.6.3"}, {"prerelease": True}, {"draft": True}):
            with self.subTest(mutation=mutation), patch.dict(self.release, mutation):
                with self.assertRaises(UpdateTrustError):
                    self.stage()
        with self.assertRaises(UpdateTrustError):
            self.stage(installed_version=VERSION)
        self.download.assert_not_called()
        self.assert_clean()

    def test_bad_asset_urls_sizes_and_duplicates_rejected_before_download(self):
        for mutation in ({"browser_download_url": "https://evil.invalid/setup.exe"},
                         {"browser_download_url": "http://github.com/download"},
                         {"state": "new"}, {"size": True}, {"size": 0}, {"size": 2**40}):
            with self.subTest(mutation=mutation), patch.dict(self.release["assets"][2], mutation):
                with self.assertRaises(UpdateTrustError):
                    self.stage()
        self.release["assets"].append(self.release["assets"][2].copy())
        with self.assertRaises(UpdateTrustError):
            self.stage()
        self.download.assert_not_called()
        self.assert_clean()

    def test_cancellation_and_network_error_cleanup(self):
        with self.assertRaises(UpdateCancelled):
            self.stage(cancel=lambda: True)
        self.fetch.assert_not_called()
        self.fetch.side_effect = RequestGuardError("secret http response")
        with self.assertRaises(UpdateTrustError) as error:
            self.stage()
        self.assertNotIn("secret", str(error.exception))
        self.assert_clean()

    def test_cancel_after_manifest_and_partial_download_cleanup(self):
        def cancel():
            return self.download.call_count >= 2
        with self.assertRaises(UpdateCancelled):
            self.stage(cancel=cancel)
        self.assertEqual(self.download.call_count, 2)
        self.assert_clean()
        self.download.reset_mock()
        def partial(asset, destination, **kwargs):
            if asset.name == NAME:
                destination.write_bytes(b"MZ")
                raise UpdateTrustError("interrupted")
            self.write(asset, destination, **kwargs)
        self.download.side_effect = partial
        with self.assertRaises(UpdateTrustError):
            self.stage()
        self.assert_clean()

    def test_extra_file_fails_revalidation(self):
        stage = self.stage()
        (stage.directory / "unexpected.dll").write_bytes(b"unexpected")
        with self.assertRaises(UpdateTrustError):
            dl.verify_staged(stage, installed_version="2.6.1", keys_hex=self.keys)

    def test_fresh_no_auth_api_options(self):
        with patch.object(dl, "get_json", return_value={}) as get:
            dl._fresh(LATEST_RELEASE_PATH)
            get.assert_called_once_with(LATEST_RELEASE_PATH, fresh=True, anonymous=True)


class Response(io.BytesIO):
    def __init__(self, value, url, length=None):
        super().__init__(value)
        self.url = url
        self.headers = {} if length is None else {"Content-Length": str(length)}
    def geturl(self):
        return self.url
    def getcode(self):
        return 200


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.destination = Path(self.temp.name) / NAME
        self.url = f"{RELEASES_URL}/download/v{VERSION}/{NAME}"
        self.asset = dl.ReleaseAsset(NAME, self.url, len(EXE))

    def download_with(self, content, url=None, length=None, **kw):
        opener = Mock()
        opener.open.return_value = Response(content, url or self.url, length)
        with patch.object(dl.urllib.request, "build_opener", return_value=opener):
            dl._download(self.asset, self.destination, **kw)
        return opener

    def test_stream_and_no_credentials(self):
        progress = Mock()
        opener = self.download_with(EXE, "https://release-assets.githubusercontent.com/asset?sig=temporary", len(EXE), progress=progress)
        self.assertEqual(self.destination.read_bytes(), EXE)
        request = opener.open.call_args.args[0]
        self.assertNotIn("Authorization", request.headers)
        self.assertNotIn("Cookie", request.headers)
        progress.assert_called_with(NAME, len(EXE), len(EXE))

    def test_reject_oversize_truncated_and_bad_headers(self):
        for content, length in ((EXE[:-1], None), (EXE + b"!", None), (EXE, len(EXE)+1)):
            with self.subTest(content=content, length=length):
                self.destination.unlink(missing_ok=True)
                with self.assertRaises(UpdateTrustError):
                    self.download_with(content, length=length)

    def test_reject_wrong_final_url_and_initial_address(self):
        with self.assertRaises(UpdateTrustError):
            self.download_with(EXE, url="https://example.invalid/something")
        with patch.object(dl.urllib.request, "build_opener") as opener:
            with self.assertRaises(UpdateTrustError):
                dl._download(dl.ReleaseAsset(NAME, "https://example.invalid/setup.exe", len(EXE)), self.destination)
            opener.assert_not_called()

    def test_redirect_whitelist(self):
        handler = dl._AssetRedirect(self.url)
        request = urllib.request.Request(self.url)
        allowed = "https://release-assets.githubusercontent.com/ok?sig=x"
        self.assertEqual(handler.redirect_request(request, None, 302, "Found", {}, allowed).full_url, allowed)
        for url in ("http://release-assets.githubusercontent.com/file",
                    "https://release-assets.githubusercontent.com.evil.invalid/file",
                    "https://release-assets.githubusercontent.com@evil.invalid/file",
                    "https://evil@release-assets.githubusercontent.com/file",
                    "https://release-assets.githubusercontent.com:8080/file",
                    "https://github.com/Other/Repo/releases/download/v1/setup.exe"):
            with self.subTest(url=url):
                with self.assertRaises(UpdateTrustError):
                    handler.redirect_request(request, None, 302, "Found", {}, url)


if __name__ == "__main__":
    unittest.main()
