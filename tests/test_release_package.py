"""Offline regression tests; never call GitHub or create an actual release."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from app_build_info import APP_VERSION
from release_package import check_dispatch, create_draft, validate_version, verify_package

COMMIT = "a" * 40
REPO = "owner/RPTextStudio"
TAG = f"v{APP_VERSION}"
NAME = f"RPTextStudio-Setup-{APP_VERSION}.exe"


class ReleasePackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.package = Path(tmp.name)
        self.installer = self.package / NAME
        self.metadata = self.package / "build_info.json"
        self.checksum = self.package / "SHA256SUMS.txt"
        self.installer.write_bytes(b"synthetic executable")
        self.metadata.write_text(json.dumps({"version": APP_VERSION, "commit": COMMIT}), encoding="utf-8")
        self.checksum.write_text(f"{hashlib.sha256(self.installer.read_bytes()).hexdigest()}  {NAME}\n", encoding="ascii")
        env = patch.dict(os.environ, {"GITHUB_EVENT_NAME": "workflow_dispatch",
                                     "GITHUB_REF": "refs/heads/main",
                                     "DRAFT_RELEASE_REQUESTED": "true",
                                     "GITHUB_SHA": COMMIT,
                                     "GITHUB_REPOSITORY": REPO})
        env.start()
        self.addCleanup(env.stop)

    def verify(self):
        return verify_package(self.package, APP_VERSION, COMMIT)

    def mock_responses(self, tags="", releases="", head=COMMIT):
        return [subprocess.CompletedProcess([], 0, stdout=head + "\n"),
                subprocess.CompletedProcess([], 0, stdout=tags),
                subprocess.CompletedProcess([], 0, stdout=releases),
                subprocess.CompletedProcess([], 0)]

    def test_valid_package(self):
        self.assertEqual(self.verify(), (self.installer, self.metadata, self.checksum))
        self.assertEqual(validate_version(APP_VERSION), TAG)

    def test_crlf_checksum_from_windows(self):
        self.checksum.write_bytes(self.checksum.read_bytes().replace(b"\n", b"\r\n"))
        self.verify()

    def test_wrong_version_and_invalid_input(self):
        for version in ("", "0.0.0", "v" + APP_VERSION, APP_VERSION + "\n", "1.2.3;echo", "01.2.3"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                validate_version(version)

    def test_commit_mismatch(self):
        with self.assertRaises(ValueError):
            verify_package(self.package, APP_VERSION, "b" * 40)

    def test_invalid_commit(self):
        with self.assertRaises(ValueError):
            verify_package(self.package, APP_VERSION, "a" * 39)

    def test_metadata_version_mismatch(self):
        self.metadata.write_text(json.dumps({"version": "0.0.0", "commit": COMMIT}))
        with self.assertRaises(ValueError):
            self.verify()

    def test_tampered_installer(self):
        self.installer.write_bytes(b"modified")
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_checksum_filename(self):
        self.checksum.write_text(self.checksum.read_text().replace(NAME, "other.exe"))
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_and_extra_file(self):
        self.metadata.unlink()
        with self.assertRaises(ValueError):
            self.verify()
        self.metadata.write_text(json.dumps({"version": APP_VERSION, "commit": COMMIT}))
        (self.package / "extra.exe").write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            self.verify()

    def test_empty_file(self):
        self.installer.write_bytes(b"")
        with self.assertRaises(ValueError):
            self.verify()

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / NAME
            self.installer.rename(target)
            try:
                self.installer.symlink_to(target)
            except OSError:
                self.skipTest("Symlinks not available on this runner")
            with self.assertRaises(ValueError):
                self.verify()

    def test_only_explicit_main_dispatch(self):
        for key, value in (("GITHUB_EVENT_NAME", "pull_request"), ("GITHUB_EVENT_NAME", "push"),
                           ("GITHUB_REF", "refs/heads/feature"), ("GITHUB_REF", "refs/tags/" + TAG),
                           ("DRAFT_RELEASE_REQUESTED", "false")):
            with self.subTest(key=key, value=value), patch.dict(os.environ, {key: value}), \
                    patch("release_package.subprocess.run") as run:
                with self.assertRaises(ValueError):
                    create_draft(self.package, APP_VERSION)
                run.assert_not_called()

    def test_checkout_mismatch_prevents_write(self):
        with patch("release_package.subprocess.run", side_effect=self.mock_responses(head="b" * 40)) as run:
            with self.assertRaises(ValueError):
                check_dispatch(APP_VERSION)
            self.assertEqual(run.call_count, 1)

    def test_existing_tag_or_release_prevents_write(self):
        for tags, releases in (("refs/tags/" + TAG + "\n", ""), ("", TAG + "\n")):
            with self.subTest(tags=tags, releases=releases), \
                    patch("release_package.subprocess.run", side_effect=self.mock_responses(tags, releases)) as run:
                with self.assertRaises(ValueError):
                    create_draft(self.package, APP_VERSION)
                self.assertEqual(run.call_count, 3)

    def test_api_failure_prevents_write(self):
        responses = self.mock_responses()
        for index in (1, 2):
            failed = responses[:]
            failed[index] = subprocess.CalledProcessError(1, ["gh", "api"])
            with self.subTest(index=index), patch("release_package.subprocess.run", side_effect=failed) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    create_draft(self.package, APP_VERSION)
                self.assertEqual(run.call_count, index + 1)

    def test_tampered_package_prevents_any_github_call(self):
        self.installer.write_bytes(b"tampered")
        with patch("release_package.subprocess.run", side_effect=self.mock_responses()) as run:
            with self.assertRaises(ValueError):
                create_draft(self.package, APP_VERSION)
            self.assertEqual(run.call_count, 1)

    def test_draft_only_exact_target_and_three_assets(self):
        with patch("release_package.subprocess.run", side_effect=self.mock_responses(
                tags=f"refs/tags/{TAG}-other\n", releases=f"{TAG}-other\n")) as run:
            create_draft(self.package, APP_VERSION)
            self.assertEqual(run.call_count, 4)
            args = run.call_args.args[0]
            self.assertEqual(args[:4], ["gh", "release", "create", TAG])
            self.assertEqual(set(args[4:7]), {str(self.installer), str(self.metadata), str(self.checksum)})
            self.assertIn("--draft", args)
            self.assertEqual(args[args.index("--target") + 1], COMMIT)
            self.assertNotIn("--clobber", args)
            self.assertNotIn("--prerelease", args)


if __name__ == "__main__":
    unittest.main()
