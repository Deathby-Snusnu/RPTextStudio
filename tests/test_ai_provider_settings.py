"""No live API keys or production credential entries in tests."""
import ctypes as C
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from ai_credentials import (CredentialError, CredentialService, WindowsCredentialStore,
                            GENERIC, LOCAL_MACHINE, NOT_FOUND, _CREDENTIAL, _PCREDENTIAL)
from ai_provider_settings import (ProviderPreferences, SettingsError, preferences, read_preferences,
                                  save_preferences, test_openai_access as check_openai_access,
                                  list_openai_models, test_openai_generation as check_openai_generation)
from character_generation import GenerationError

KEY = "sk-test-credentials-NOT-REAL"


class FakeWinCred:
    def __init__(self):
        self.items = {}
        self.error = 0
        self.freed = 0
        self.fail_write = False
        self.fail_read = False
        self.fail_delete = False
        self.last_blob = None
        self.memory = None

    def CredWriteW(self, ptr, flags):
        cred = C.cast(ptr, _PCREDENTIAL).contents
        assert cred.Type == GENERIC and cred.Persist == LOCAL_MACHINE and flags == 0
        if self.fail_write:
            self.error = 5
            return 0
        data = C.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
        self.items[cred.TargetName] = data
        self.last_blob = cred.CredentialBlob
        return 1

    def CredReadW(self, target, type_, flags, out):
        assert type_ == GENERIC and flags == 0
        if self.fail_read:
            self.error = 5
            return 0
        if target not in self.items:
            self.error = NOT_FOUND
            return 0
        data = self.items[target]
        blob = (C.c_ubyte * len(data)).from_buffer_copy(data)
        cred = _CREDENTIAL()
        cred.Type = GENERIC
        cred.Persist = LOCAL_MACHINE
        cred.CredentialBlobSize = len(data)
        cred.CredentialBlob = C.cast(blob, C.POINTER(C.c_ubyte))
        self.memory = (cred, blob)
        C.cast(out, C.POINTER(_PCREDENTIAL))[0] = C.pointer(cred)
        return 1

    def CredDeleteW(self, target, type_, flags):
        if self.fail_delete:
            self.error = 5
            return 0
        if target not in self.items:
            self.error = NOT_FOUND
            return 0
        del self.items[target]
        return 1

    def CredFree(self, ownership):
        self.freed += 1
        self.memory = None


def fake_store():
    api = FakeWinCred()
    return WindowsCredentialStore("RPTextStudio/test-only", api=api, last_error=lambda: api.error), api


class CredentialTests(unittest.TestCase):
    def setUp(self):
        self.store, self.api = fake_store()
        self.env = {"OPENAI_API_KEY": "test-env-key"}
        self.service = CredentialService(self.store, self.env)

    def test_explicit_session_and_persistent_precedence_and_delete(self):
        self.assertEqual(self.service.state().source, "environment")
        self.service.use_for_session("session-key")
        self.assertEqual(self.service.state().key, "session-key")
        self.assertFalse(self.api.items)
        self.service.persist(KEY)
        self.assertEqual(self.service.state().source, "windows")
        fresh = CredentialService(self.store, self.env)
        self.assertEqual(fresh.state().key, KEY)
        self.assertNotIn(KEY, repr(fresh.state()))
        self.service.use_for_session("another-session-key")
        self.assertEqual(self.service.state().key, "another-session-key")
        self.assertEqual(fresh.state().key, KEY)
        self.service.forget()
        self.assertFalse(self.api.items)
        self.assertEqual(self.service.state().key, "test-env-key")
        self.assertEqual(fresh.state().source, "environment")
        self.assertGreater(self.api.freed, 0)
        self.assertEqual(self.env, {"OPENAI_API_KEY": "test-env-key"})

    def test_native_error_no_plaintext_fallback_or_false_success(self):
        self.service.use_for_session("original-session")
        self.api.fail_write = True
        with self.assertRaises(CredentialError) as error:
            self.service.persist(KEY)
        self.assertNotIn(KEY, str(error.exception))
        self.assertEqual(self.service.state().key, "original-session")
        self.assertFalse(self.api.items)
        self.api.fail_write = False
        self.service.persist(KEY)
        self.api.fail_delete = True
        with self.assertRaises(CredentialError):
            self.service.forget()
        self.assertEqual(self.service.state().key, KEY)
        self.api.fail_read = True
        state = self.service.state()
        self.assertIsNone(state.saved)
        self.assertIn("Code 5", state.error)
        self.assertEqual(state.source, "environment")

    def test_unavailable_store_uses_session_only(self):
        self.store.api = None
        self.service.use_for_session("session-key")
        self.assertEqual(self.service.state().source, "session")
        self.assertIsNone(self.service.state().saved)
        with self.assertRaises(CredentialError):
            self.service.persist(KEY)
        self.assertEqual(self.service.state().key, "session-key")
        self.service.forget()
        self.assertEqual(self.service.state().source, "environment")
        self.assertEqual(self.service.state().key, "test-env-key")

    def test_missing_and_invalid_key(self):
        for key in ("", "abc\ndef", "ä", "x" * 513):
            with self.assertRaises(CredentialError):
                self.service.persist(key)
        self.assertFalse(self.api.items)
        self.api.items[self.store.target] = b"\xff"
        with self.assertRaises(CredentialError):
            self.store.read()
        self.assertEqual(self.api.freed, 1)
        self.store.delete()
        self.store.delete()


@unittest.skipUnless(os.name == "nt", "Windows Credential Manager only")
class WinCredNativeTests(unittest.TestCase):
    def test_read_write_replace_delete_unique_test_entry(self):
        store = WindowsCredentialStore("RPTextStudio/tests/" + uuid4().hex)
        if not store.available:
            self.skipTest("Windows-Anmeldeinformationsverwaltung nicht verfügbar")
        try:
            self.assertIsNone(store.read())
            store.write("synthetic-no-real-key")
        except CredentialError as exc:
            if exc.code in (5, 1312):
                self.skipTest("Windows-Anmeldeinformationsverwaltung für diesen Runner nicht nutzbar")
            raise
        self.addCleanup(store.delete)
        self.assertEqual(store.read(), "synthetic-no-real-key")
        store.write("synthetic-new-key")
        self.assertEqual(store.read(), "synthetic-new-key")
        store.delete()
        self.assertIsNone(store.read())


class PreferencesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "preferences.json"

    def test_explicit_roundtrip_only_exact_nonsecret_fields(self):
        p = ProviderPreferences("ollama", "gpt-5-mini", "qwen-local:7b", 12345, 180)
        self.assertEqual(preferences(self.file), ProviderPreferences())
        self.assertFalse(self.file.exists())
        save_preferences(p, self.file, secret=KEY)
        self.assertEqual(read_preferences(self.file), p)
        data = json.loads(self.file.read_bytes())
        self.assertEqual(set(data), {"schema", "provider", "openai_model", "ollama_model",
                                     "ollama_port", "ollama_timeout"})
        self.assertNotIn(KEY, self.file.read_text())

    def test_reject_key_in_model_fields_and_invalid_preferences(self):
        invalid = (
            ProviderPreferences(openai_model=KEY),
            ProviderPreferences(ollama_model=KEY),
            ProviderPreferences(openai_model="custom-" + KEY),
            ProviderPreferences("ollama"),
            ProviderPreferences(ollama_model="cloud:7b"),
            ProviderPreferences(ollama_port=True),
            ProviderPreferences(ollama_timeout=9),
        )
        for p in invalid:
            with self.subTest(p=p.provider), self.assertRaises(SettingsError):
                save_preferences(p, self.file, secret=KEY)
        self.assertFalse(self.file.exists())

    def test_broken_settings_do_not_autowrite_or_import_secrets(self):
        self.file.write_text('{"schema":1,"api_key":"not-an-import-format"}')
        before = self.file.read_bytes()
        self.assertEqual(preferences(self.file), ProviderPreferences())
        self.assertEqual(self.file.read_bytes(), before)
        with self.assertRaises(SettingsError):
            read_preferences(self.file)

    def test_atomic_failure_retains_old_file(self):
        p = ProviderPreferences(openai_model="gpt-example")
        save_preferences(p, self.file)
        before = self.file.read_bytes()
        with patch("ai_provider_settings.os.replace", side_effect=OSError):
            with self.assertRaises(SettingsError):
                save_preferences(ProviderPreferences(), self.file)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_model_test_no_prompt_no_secret_in_url_no_automatic_requests(self):
        with patch("ai_provider_settings._fetch_with_deadline",
                   return_value=b'{"object":"model","id":"gpt-example"}') as fetch:
            check_openai_access(KEY, "gpt-example")
            req, timeout = fetch.call_args.args
            self.assertEqual(timeout, 15)
            self.assertEqual(req.full_url, "https://api.openai.com/v1/models/gpt-example")
            self.assertEqual(req.get_method(), "GET")
            self.assertIsNone(req.data)
            self.assertEqual(req.get_header("Authorization"), "Bearer " + KEY)
            fetch.reset_mock()
            for model in (KEY, "../example", "..", "https://invalid"):
                with self.assertRaises((SettingsError, CredentialError)):
                    check_openai_access(KEY, model)
            fetch.assert_not_called()

    def test_catalog_metadata_only_filters_candidates_and_sorts(self):
        names = ["gpt-6.1-terra", "gpt-6-luna", "gpt-4o-mini", "gpt-5-codex",
                 "text-embedding-3-small", "gpt-4o-realtime-preview", KEY,
                 "invalid\nidentifier", "gpt-6-luna"]
        data = {"object": "list", "data": [{"object": "model", "id": n} for n in names]}
        with patch("ai_provider_settings._fetch_with_deadline",
                   return_value=json.dumps(data).encode()) as fetch:
            result = list_openai_models(KEY)
            req, timeout = fetch.call_args.args
            self.assertEqual(req.full_url, "https://api.openai.com/v1/models")
            self.assertEqual(req.get_method(), "GET")
            self.assertIsNone(req.data)
            self.assertEqual(req.get_header("Authorization"), "Bearer " + KEY)
            self.assertEqual(timeout, 15)
            self.assertTrue(result.complete)
            self.assertEqual(result.suggested, ("gpt-6-luna", "gpt-4o-mini", "gpt-6.1-terra"))
            self.assertIn("gpt-5-codex", result.ids)
            self.assertNotIn(KEY, repr(result))
            self.assertFalse(self.file.exists())

    def test_catalog_invalid_partial_and_missing_key(self):
        for body in (b'{}', b'{"object":"list","data":[{"id":4}]}',
                     b'{"object":"list","data":[],"has_more":"false"}'):
            with patch("ai_provider_settings._fetch_with_deadline", return_value=body):
                with self.assertRaises(SettingsError):
                    list_openai_models(KEY)
        with patch("ai_provider_settings._fetch_with_deadline",
                   return_value=b'{"object":"list","data":[],"has_more":true}') as fetch:
            result = list_openai_models(KEY)
            self.assertFalse(result.complete)
            self.assertEqual(result.ids, ())
            fetch.reset_mock()
            with self.assertRaises(CredentialError):
                list_openai_models("")
            fetch.assert_not_called()

    def test_generation_probe_is_explicit_bounded_and_no_profile_data(self):
        raw = json.dumps({"status":"completed","output":[{"type":"message","role":"assistant",
            "status":"completed","content":[{"type":"output_text","text":'{"ok":true}'}]}]}).encode()
        with patch("ai_provider_settings._fetch_with_deadline", return_value=raw) as fetch:
            check_openai_generation(KEY, "gpt-example")
            fetch.assert_called_once()
            req, timeout = fetch.call_args.args
            self.assertEqual(req.full_url, "https://api.openai.com/v1/responses")
            self.assertEqual(req.get_method(), "POST")
            self.assertEqual(req.get_header("Authorization"), "Bearer " + KEY)
            body = json.loads(req.data)
            self.assertEqual(body["model"], "gpt-example")
            self.assertIs(body["store"], False)
            self.assertEqual(body["max_output_tokens"], 1024)
            self.assertIs(body["text"]["format"]["strict"], True)
            self.assertNotIn(KEY.encode(), req.data)
            self.assertEqual(body["input"], "Synthetic RPTextStudio connection test; no user data.")
            self.assertLessEqual(timeout, 60)
            self.assertFalse(self.file.exists())
        for result in ('{"ok":false}', '{"ok":1}', '{"ok":true,"private":true}', 'private-invalid'):
            data = {"status":"completed","output":[{"type":"message","role":"assistant",
                "status":"completed","content":[{"type":"output_text","text":result}]}]}
            with patch("ai_provider_settings._fetch_with_deadline", return_value=json.dumps(data).encode()):
                with self.assertRaises(SettingsError) as exc:
                    check_openai_generation(KEY, "gpt-example")
                self.assertNotIn("private", str(exc.exception))
        with patch("ai_provider_settings._fetch_with_deadline") as fetch:
            with self.assertRaises(CredentialError):
                check_openai_generation("", "gpt-example")
            fetch.assert_not_called()

    def test_model_test_malformed_or_denied(self):
        for body in (b'{}', b'{"object":"model","id":4}', b'{"object":"model","object":"model","id":"x"}'):
            with patch("ai_provider_settings._fetch_with_deadline", return_value=body):
                with self.assertRaises(SettingsError):
                    check_openai_access(KEY, "gpt-example")
        with patch("ai_provider_settings._fetch_with_deadline", side_effect=GenerationError("OpenAI API HTTP 403.")):
            with self.assertRaises(GenerationError):
                check_openai_access(KEY, "gpt-example")


if __name__ == "__main__":
    unittest.main()
