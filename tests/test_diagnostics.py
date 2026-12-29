"""Diagnostic privacy and consent boundaries; never contact live providers."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock
import tempfile
import urllib.request

import diagnostics as d
from ai_provider_settings import ProviderPreferences
from app_updates import ReleaseCheck
from character_text_edit import _check_process_rows, WowRunningError
from character_generation import GenerationError
from character_generation_openai import _fetch
from wow_detection import WoWInstallation


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "SUPER_PRIVATE" / "_classic_"
        self.addons = self.root / "Interface" / "AddOns"
        self.addons.mkdir(parents=True)
        self.client = WoWInstallation(self.root, self.addons, "classic", "SECRET_NAME",
                                      "hoch", ("SECRET_REASON",), ("SECRET_SOURCE",), True)

    def test_local_scan_no_network_and_no_private_data(self):
        rows = [
            SimpleNamespace(name="JaegerRP", version="2.1.3", interface="16001",
                            state="Installiert", integrity="Dateien lokal geändert oder fehlen: SECRET_FILE"),
            SimpleNamespace(name="RPChatMod", version="SECRET_KEY", interface="SECRET_INTERFACE",
                            state="Nicht lesbar: " + str(self.root), integrity="SECRET_INTEGRITY"),
            SimpleNamespace(name="SECRET_UNKNOWN_ADDON", version="1", interface="16001",
                            state="Installiert", integrity=""),
        ]
        with patch.object(d, "load_paths", return_value=[self.root]), \
                patch.object(d, "discover_wow_installations", return_value=[self.client]) as discovery, \
                patch.object(d, "get_profile", return_value=SimpleNamespace(interface="16001")), \
                patch.object(d, "inspect_installed", return_value=rows), \
                patch.object(d, "assert_wow_closed", side_effect=WowRunningError("SECRET_PID")), \
                patch.object(d, "read_preferences", return_value=ProviderPreferences(openai_model="SECRET_MODEL")), \
                patch.object(d, "credentials", return_value=SimpleNamespace(state=lambda: SimpleNamespace(key="SECRET_KEY", error="SECRET_ERROR"))), \
                patch.object(d, "check_for_update") as app, patch.object(d, "check_installed") as addon, \
                patch.object(d, "test_openai_access") as ai, patch.object(d, "_fetch_with_deadline") as fetch:
            scan = d.scan_local()
            result = d.report_text(scan)
            for fn in (app, addon, ai, fetch):
                fn.assert_not_called()
            self.assertNotIn("deep_scan", discovery.call_args.kwargs)
        self.assertIn("JaegerRP: Installiert | Version 2.1.3", result)
        self.assertIn("Möglicher WoW-Client läuft", result)
        self.assertIn("API-Key: Verfügbar", result)
        self.assertIn("RPChatMod: Nicht lesbar", result)
        for secret in ("SECRET", "SUPER_PRIVATE", str(self.root)):
            self.assertNotIn(secret, result)

    def test_process_status_is_conservative(self):
        with patch.object(d, "assert_wow_closed", side_effect=RuntimeError("SECRET_PID")):
            self.assertEqual(d.process_status(), d.FAILED)
        with patch.object(d, "assert_wow_closed"):
            self.assertEqual(d.process_status(), "Kein WoW-Client erkannt")
        with self.assertRaises(WowRunningError):
            _check_process_rows([["Wow.exe", "12", "Console", "1", "99 K"]])
        _check_process_rows([["wowlua_ls.exe", "12", "Console", "1", "99 K"]])

    def test_manual_selection_stays_local(self):
        with patch.object(d, "load_paths", return_value=[]), \
                patch.object(d, "discover_wow_installations", return_value=[self.client]) as discovery, \
                patch.object(d, "inspect_client", return_value=None), \
                patch.object(d, "_local_status", return_value=None):
            scan = d.scan_local(manual=self.root.parent)
            self.assertEqual(scan.selected, self.client)
            self.assertEqual(discovery.call_args.kwargs["custom_paths"], (self.root.parent,))
            invalid = d.scan_local(manual=self.root.parent / "Other")
            self.assertIsNone(invalid.selected)
            self.assertTrue(invalid.selection_missing)

    def test_release_probes_exclude_raw_remote_data(self):
        r = ReleaseCheck("2.6.1", "2.7.0", "SECRET_NOTES", 123, True)
        with patch.object(d, "check_for_update", return_value=r) as check:
            self.assertEqual(d.probe_app(), "Update verfügbar (Release 2.7.0)")
            check.assert_called_once_with()
        with patch.object(d, "check_for_update", side_effect=RuntimeError("SECRET_TOKEN")):
            self.assertEqual(d.probe_app(), d.FAILED)
        with patch.object(d, "inspect_client", return_value=self.client), \
                patch.object(d, "check_installed", return_value=(SimpleNamespace(status="SECRET_STATUS", available="SECRET_TOKEN"),)) as check:
            self.assertEqual(d.probe_addon(self.root, "JaegerRP"), "Nicht prüfbar (Release unbekannt)")
            check.assert_called_once_with(self.addons, ("JaegerRP",), "stable")
            self.assertEqual(d.probe_addon(self.root, "../SECRET"), d.FAILED)
            self.assertEqual(check.call_count, 1)

    def test_openai_only_metadata_and_provider_match(self):
        with patch.object(d, "read_preferences", return_value=ProviderPreferences(openai_model="custom-model")), \
                patch.object(d, "credentials", return_value=SimpleNamespace(state=lambda: SimpleNamespace(key="SECRET_KEY"))), \
                patch.object(d, "test_openai_access") as test, patch.object(d, "_fetch_with_deadline") as fetch:
            self.assertIn("keine Generierung", d.probe_model("OpenAI"))
            test.assert_called_once_with("SECRET_KEY", "custom-model")
            fetch.assert_not_called()
            self.assertIn("Anbieter geändert", d.probe_model("Ollama"))
            self.assertEqual(test.call_count, 1)
            test.side_effect = RuntimeError("SECRET_KEY")
            self.assertNotIn("SECRET", d.probe_model("OpenAI"))

    def test_ollama_only_get_tags_no_secret_or_model_sent(self):
        p = ProviderPreferences(provider="ollama", ollama_model="my-private-model")
        with patch.object(d, "read_preferences", return_value=p), \
                patch.object(d, "_fetch_with_deadline", return_value=b'{"models":[{"name":"my-private-model:latest"}]}') as fetch, \
                patch.object(d, "credentials") as credentials:
            self.assertIn("lokal gelistet", d.probe_model("Ollama"))
            req, timeout = fetch.call_args.args
            self.assertEqual(req.full_url, f"http://127.0.0.1:{p.ollama_port}/api/tags")
            self.assertEqual(req.get_method(), "GET")
            self.assertIsNone(req.data)
            self.assertEqual(req.headers, {})
            self.assertTrue(fetch.call_args.kwargs["local"])
            credentials.assert_not_called()
            fetch.return_value = b'{"models":[]}'
            self.assertIn("nicht in lokaler Liste", d.probe_model("Ollama"))
            fetch.return_value = b'{"models":[{"name":"SECRET", "name":"OTHER"}]}'
            self.assertNotIn("SECRET", d.probe_model("Ollama"))

    def test_local_transport_tags_strict_get_only(self):
        with patch("character_generation_openai.urllib.request.build_opener") as opener:
            for req in (
                urllib.request.Request("http://127.0.0.1:11434/api/tags", data=b"secret", method="GET"),
                urllib.request.Request("http://127.0.0.1:11434/api/tags", method="POST"),
                urllib.request.Request("http://127.0.0.1:11434/api/tags?secret=1"),
                urllib.request.Request("http://example.test:11434/api/tags"),
            ):
                with self.assertRaises(GenerationError):
                    _fetch(req, 2, local=True)
            opener.assert_not_called()
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b"{}"
            self.assertEqual(_fetch(urllib.request.Request("http://127.0.0.1:11434/api/tags"), 2, local=True), b"{}")
            handlers = opener.call_args.args
            self.assertEqual(handlers[0].proxies, {})
            self.assertEqual(type(handlers[1]).__name__, "_NoRedirect")


if __name__ == "__main__":
    unittest.main()
