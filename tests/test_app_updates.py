"""Network-free app-release policy and display metadata tests."""
import unittest
from unittest.mock import Mock, patch

import app_updates as updates
from github_request_manager import RequestGuardError


def release(version="2.10.0", **changes):
    name = f"RPTextStudio-Setup-{version}.exe"
    data = {
        "tag_name": f"v{version}", "draft": False, "prerelease": False,
        "published_at": "2026-12-27T10:00:00Z",
        "html_url": "https://not-trusted.invalid",
        "body": "<b>release notes</b>",
        "assets": [{"name": name, "state": "uploaded", "size": 50_000_000,
                    "browser_download_url": f"{updates.RELEASES_URL}/download/v{version}/{name}"}],
    }
    data.update(changes)
    return data


class AppUpdateTests(unittest.TestCase):
    def check(self, data, installed="2.6.1"):
        fetch = Mock(return_value=data)
        result = updates.check_for_update(installed, fetch=fetch)
        fetch.assert_called_once_with(updates.LATEST_RELEASE_PATH)
        return result

    def test_numeric_newer_and_canonical_release_link(self):
        result = self.check(release())
        self.assertTrue(result.newer)
        self.assertEqual(result.installed_version, "2.6.1")
        self.assertEqual(result.latest_version, "2.10.0")
        self.assertEqual(result.release_url, updates.RELEASES_URL + "/tag/v2.10.0")
        self.assertEqual(result.installer_size, 50_000_000)
        self.assertEqual(result.notes, "<b>release notes</b>")

    def test_signature_asset_presence_is_only_metadata(self):
        data = release()
        self.assertFalse(self.check(data).signed_assets_present)
        for name, size in ((updates.MANIFEST_NAME, 500), (updates.SIGNATURE_NAME, updates.SIGNATURE_SIZE)):
            data["assets"].append({"name": name, "size": size, "state": "uploaded",
                "browser_download_url": f"{updates.RELEASES_URL}/download/v2.10.0/{name}"})
        result = self.check(data)
        self.assertTrue(result.signed_assets_present)
        for bad in ({"size": 65}, {"state": "new"}, {"browser_download_url": "https://evil.invalid/sig"}):
            with self.subTest(bad=bad), patch.dict(data["assets"][-1], bad):
                self.assertFalse(self.check(data).signed_assets_present)
        data["assets"].append(data["assets"][-1].copy())
        self.assertFalse(self.check(data).signed_assets_present)

    def test_equal_or_older_is_not_an_update(self):
        for version in ("2.6.1", "2.5.99", "1.99.99"):
            with self.subTest(version=version):
                self.assertFalse(self.check(release(version)).newer)

    def test_draft_prerelease_and_unconfirmed_publication_rejected(self):
        for changes in ({"draft": True}, {"prerelease": True}, {"draft": None},
                        {"draft": 0}, {"prerelease": None}, {"published_at": None},
                        {"published_at": "not a date"}, {"published_at": "2026-12-27"}):
            with self.subTest(changes=changes):
                with self.assertRaises(updates.UpdateCheckError):
                    self.check(release(**changes))

    def test_invalid_tags_and_versions_are_rejected(self):
        for tag in ("2.7.0", "v2.7", "v2.7.0-beta", "v02.7.0", "v2.7.0/../../",
                    "v9999999999.1.1", "v2.7.0\n", None):
            with self.subTest(tag=tag):
                with self.assertRaises(updates.UpdateCheckError):
                    self.check(release(tag_name=tag))
        with self.assertRaises(updates.UpdateCheckError):
            self.check(release(), installed="dev")

    def test_asset_metadata_informational_and_never_uses_untrusted_url(self):
        for alteration in ({"browser_download_url": "https://malicious.invalid/setup.exe"},
                           {"browser_download_url": "http://github.com/download"},
                           {"size": True}, {"size": -1}, {"size": 2**40 + 1},
                           {"state": "new"}, {"name": "unrelated.exe"}):
            data = release()
            data["assets"][0].update(alteration)
            with self.subTest(alteration=alteration):
                result = self.check(data)
                self.assertTrue(result.newer)
                self.assertIsNone(result.installer_size)
        data = release()
        data["assets"].append(data["assets"][0].copy())
        self.assertIsNone(self.check(data).installer_size)
        self.assertIsNone(self.check(release(assets=None)).installer_size)

    def test_missing_and_oversized_release_notes(self):
        self.assertEqual(self.check(release(body=None)).notes, "")
        result = self.check(release(body="x" * (updates.MAX_NOTES + 100)))
        self.assertIn("gekürzt", result.notes)
        self.assertLess(len(result.notes), updates.MAX_NOTES + 100)

    def test_invalid_response_not_treated_as_current(self):
        for response in (None, [], {}, "unexpected"):
            with self.subTest(response=response):
                with self.assertRaises(updates.UpdateCheckError):
                    self.check(response)

    def test_request_errors_sanitized_and_not_current(self):
        for source, expected in (("GitHub-API-Limit erreicht", "Limit"),
                                 ("Repository nicht öffentlich verfügbar", "Release"),
                                 ("GitHub-Zugriff fehlgeschlagen: private/path/token", "Verbindung")):
            fetch = Mock(side_effect=RequestGuardError(source))
            with self.assertRaises(updates.UpdateCheckError) as error:
                updates.check_for_update(fetch=fetch)
            self.assertIn(expected, str(error.exception))
            self.assertNotIn("private/path/token", str(error.exception))

    def test_automatic_check_only_frozen_windows(self):
        for platform, frozen, expected in (("win32", True, True), ("win32", False, False),
                                            ("linux", True, False)):
            with patch.object(updates.sys, "platform", platform), \
                 patch.object(updates.sys, "frozen", frozen, create=True):
                self.assertEqual(updates.startup_check_supported(), expected)


if __name__ == "__main__":
    unittest.main()
