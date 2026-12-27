"""Network-free regressions for the shared GitHub request guard."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import github_request_manager as guard

class DummyResponse:
    def __init__(self, payload=b'{"ok":true}', headers=None):
        self.payload = payload
        self.headers = headers or {"ETag": '"abc"', "X-RateLimit-Limit":"60",
                                   "X-RateLimit-Remaining":"55"}
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, size): return self.payload

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "cache.json"
        self._old = (guard._MEMORY, guard._NEXT_CALL, guard._BLOCK_UNTIL)
        guard._MEMORY, guard._NEXT_CALL, guard._BLOCK_UNTIL = {}, 0, 0
        self.addCleanup(self.restore)

    def restore(self):
        guard._MEMORY, guard._NEXT_CALL, guard._BLOCK_UNTIL = self._old

    def test_cached_second_call(self):
        with patch.object(guard, "_store_path", return_value=self.path), \
             patch.object(guard.urllib.request, "urlopen", return_value=DummyResponse()) as get:
            self.assertTrue(guard.get_json("/repos/Deathby-Snusnu/MagierRP")["ok"])
            self.assertTrue(guard.get_json("/repos/Deathby-Snusnu/MagierRP")["ok"])
            self.assertEqual(get.call_count, 1)
            self.assertTrue(self.path.exists())

    def test_fresh_anonymous_requests_bypass_cache_and_never_authenticate(self):
        from unittest.mock import Mock
        import os
        from urllib.error import HTTPError
        opener = Mock()
        opener.open.side_effect = [DummyResponse(b'{"version":1}'), DummyResponse(b'{"version":2}'),
            HTTPError("https://api.github.com", 304, "not modified", {}, None)]
        path = "/repos/Deathby-Snusnu/RPTextStudio/releases/latest"
        with patch.object(guard, "_store_path", return_value=self.path), \
             patch.object(guard.urllib.request, "build_opener", return_value=opener), \
             patch.dict(os.environ, {"GH_TOKEN": "test-not-a-real-token"}), \
             patch.object(guard.time, "sleep"):
            self.assertEqual(guard.get_json(path, anonymous=True)["version"], 1)
            self.assertEqual(guard.get_json(path, anonymous=True, fresh=True)["version"], 2)
            request = opener.open.call_args.args[0]
            self.assertIsNone(request.get_header("Authorization"))
            self.assertIsNone(request.get_header("If-none-match"))
            self.assertEqual(request.get_header("Cache-control"), "no-cache")
            with self.assertRaises(guard.RequestGuardError):
                guard.get_json(path, anonymous=True, fresh=True)
            self.assertEqual(opener.open.call_count, 3)

    def test_fresh_request_cannot_bypass_rate_limit(self):
        with patch.object(guard, "_store_path", return_value=self.path), \
             patch.object(guard.urllib.request, "build_opener") as opener:
            with patch.object(guard.time, "time", return_value=100):
                guard._BLOCK_UNTIL = 160
                with self.assertRaises(guard.RequestGuardError):
                    guard.get_json("/repos/Deathby-Snusnu/RPTextStudio/releases/latest",
                                   fresh=True, anonymous=True)
            opener.assert_not_called()

    def test_anonymous_redirect_refused(self):
        import urllib.request
        redirect = guard._NoRedirect()
        req = urllib.request.Request("https://api.github.com/repos/Deathby-Snusnu/RPTextStudio")
        self.assertIsNone(redirect.redirect_request(req, None, 302, "Found", {}, "https://evil.invalid"))

    def test_preexisting_backoff_does_not_call_network(self):
        with patch.object(guard, "_store_path", return_value=self.path), \
             patch.object(guard.urllib.request, "urlopen") as get:
            with patch.object(guard.time, "time", return_value=100):
                guard._BLOCK_UNTIL = 160
                with self.assertRaises(guard.RequestGuardError):
                    guard.get_json("/repos/Deathby-Snusnu/MagierRP")
            get.assert_not_called()

    def test_reject_external_path(self):
        with self.assertRaises(guard.RequestGuardError):
            guard.get_json("/repos/SomeOtherOwner/Repo")

if __name__ == "__main__":
    unittest.main()
