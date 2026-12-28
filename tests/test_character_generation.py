"""Plan discovery, privacy, bounded validation and stubbed OpenAI requests."""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import json
import ssl
import multiprocessing
import threading
import time
import unittest
from unittest.mock import patch, Mock, MagicMock
import urllib.error
import urllib.request

from character_generation import (
    Catalog, GenerationError, Target, build_request, discover_catalog, generate, validate_result,
)
from character_generation_openai import OpenAIProvider, _fetch
from character_profiles import CharacterProfile, CharacterStyle
from lua_text import parse_pools

LOCALE = "deDE"
REGISTRY = '''add("ROGUE","GARROTE",{703})
add("ROGUE","SPRINT",{2983})
add("ROGUE","AMBUSH",{8676})
add("PALADIN","MIGHT",{19740})
add("PALADIN","GREATER_MIGHT",{25782})
add("PALADIN","WISDOM",{19742})
add("PALADIN","SEAL_OF_WISDOM",{20166})
add("WARLOCK","SHADOW_BOLT",{686})
'''
ROGUE = '''addon.localeData.deDE.texts = {
 GARROTE = {ziel={"%s, leise!"}, gruppe={"Stille."}},
 SPRINT = {gruppe={"Schnell."}},
 GUESS = {ziel={"%s?"}},
 AMBUSH = {gruppe={"Vorbei."}}
}
'''
MUSIC = '''local _, addon = ...
addon.musicRP = {deDE={}, enUS={}, frFR={}}
addon.musicRPReferences = {GARROTE={artist="A",song="B"}}
addon.musicRP.deDE.GARROTE = {gruppe={"Takt"},ziel={"%s, Rhythmus!"}}
function addon.ChooseMusicText(key)
    return nil
end
'''


class Fixture:

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.addons = self.root / "Interface" / "AddOns"
        self.write("RPChatMod/core/SpellRegistry.lua", REGISTRY)
        self.write("SchurkenRP/locales/deDE/Texts.lua", ROGUE)
        self.write("SchurkenRP/locales/deDE/Ambient.lua",
                   'addon.localeData.deDE.ambient = {NEUTRAL={"Schweigen."}}')
        self.write("SchurkenRP/music/MusicRP.lua", MUSIC)
        self.profile = CharacterProfile("Alda", lore="private lore omitted", race="Zwerg",
                                        relationships="private relation", style=CharacterStyle(humor=71))

    def write(self, name, text):
        path = self.addons / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def request(self, variants=2, target="ziel"):
        catalog = discover_catalog(self.root, "SchurkenRP", LOCALE)
        choice = next(t for t in catalog.targets if t.key == "GARROTE" and t.context == target)
        return build_request(catalog, (choice,), self.profile, ("name", "race"), variants)

    def answer(self, request, entries=("Gute Nacht, %s.", "*senkt die Stimme.*")):
        target = request.targets[0]
        return json.dumps({"pools": [{"locale": target.locale, "key": target.key,
                                      "context": target.context, "entries": list(entries)}]})

class GenerationTests(Fixture, unittest.TestCase):
    def test_literal_source_registry_intersection_and_contexts(self):
        catalog = discover_catalog(self.root, "SchurkenRP", LOCALE)
        ids = {t.identity: t.placeholders for t in catalog.targets}
        self.assertIn("%s", ids[LOCALE, "GARROTE", "ziel"])
        self.assertNotIn("%s", ids[LOCALE, "GARROTE", "gruppe"])
        self.assertNotIn((LOCALE, "SPRINT", "ziel"), ids)
        self.assertNotIn((LOCALE, "GUESS", "ziel"), ids)
        self.assertIn((LOCALE, "AMBIENT_DEFAULT", "direkt"), ids)
        self.assertEqual(ids[LOCALE, "MUSIC_GARROTE", "direkt"], ("%%",))

    def test_missing_registry_skips_spells_not_ambient(self):
        (self.addons / "RPChatMod/core/SpellRegistry.lua").unlink()
        catalog = discover_catalog(self.root, "SchurkenRP", LOCALE)
        self.assertTrue(catalog.warnings)
        self.assertEqual({t.key for t in catalog.targets}, {"AMBIENT_DEFAULT", "MUSIC_GARROTE"})

    def test_wrong_language_and_duplicate_sources_are_not_guessed(self):
        self.write("SchurkenRP/locales/frFR/Texts.lua", ROGUE)
        self.assertFalse(discover_catalog(self.root, "SchurkenRP", "frFR").targets)
        self.write("SchurkenRP/locales/deDE/Texts.lua", ROGUE + ROGUE)
        self.assertNotIn("GARROTE", {t.key for t in discover_catalog(self.root, "SchurkenRP", LOCALE).targets})
        self.assertTrue(parse_pools(ROGUE + ROGUE))
        self.assertFalse(parse_pools(ROGUE + ROGUE, reject_duplicate_paths=True))

    def test_nonliteral_override_and_racial_not_used(self):
        self.write("SchurkenRP/locales/deDE/Texts.lua",
                   'addon.localeData.deDE.texts = { GARROTE={ziel={"%s" .. dynamic}} }')
        self.write("SchurkenRP/locales/deDE/Racial.lua",
                   'addon.localeData.deDE.texts = { GARROTE={ziel={"%s"}} }')
        self.assertNotIn("GARROTE", {t.key for t in discover_catalog(self.root, "SchurkenRP", LOCALE).targets})

    def test_paladin_greater_and_explicit_alias(self):
        self.write("PaladinRP/locales/deDE/Blessings.lua",
                   'addon.localeData.deDE.Blessings = {MIGHT={ziel={"%s"}},WISDOM={ziel={"%s"}}}')
        self.write("PaladinRP/locales/deDE/GreaterBlessings.lua",
                   'addon.localeData.deDE.GreaterBlessings = {MIGHT={gruppe={"Macht"}}}')
        self.write("PaladinRP/locales/deDE/Seals.lua",
                   'addon.localeData.deDE.Seals = {WISDOM={gruppe={"Weisheit"}}}\n'
                   'addon.localeData.deDE.Seals.SEAL_OF_WISDOM = addon.localeData.deDE.Seals.WISDOM\n')
        catalog = discover_catalog(self.root, "PaladinRP", LOCALE)
        self.assertEqual({t.identity for t in catalog.targets}, {
            (LOCALE, "MIGHT", "ziel"), (LOCALE, "WISDOM", "ziel"),
            (LOCALE, "GREATER_MIGHT", "gruppe"), (LOCALE, "SEAL_OF_WISDOM", "gruppe"),
        })

    def test_paladin_legacy_wisdom_requires_explicit_alias(self):
        self.write("PaladinRP/locales/deDE/Blessings.lua",
                   'addon.localeData.deDE.Blessings = {WISDOM={ziel={"%s"},gruppe={"Segen"}}}')
        self.write("PaladinRP/locales/deDE/Seals.lua",
                   'addon.localeData.deDE.Seals = {WISDOM={gruppe={"Siegel"},ziel={"%s"}}}')
        catalog = discover_catalog(self.root, "PaladinRP", LOCALE)
        self.assertEqual({t.identity for t in catalog.targets},
                         {(LOCALE, "WISDOM", "ziel"), (LOCALE, "WISDOM", "gruppe")})

    def test_rejected_cross_file_identity_is_not_offered(self):
        self.write("RPChatMod/locales/deDE/General.lua",
                   'addon.localeData.deDE.generalTexts.AGREE={gruppe={"Ja"},ziel={"%s"}}')
        self.write("RPChatMod/locales/deDE/SocialVoices.lua",
                   'addon.localeData.deDE.generalTexts.AGREE.gruppe={"Ja"}\n'
                   'addon.localeData.deDE.generalTexts.AGREE.gruppe={"Nein"}')
        catalog = discover_catalog(self.root, "RPChatMod", LOCALE)
        self.assertEqual({t.identity for t in catalog.targets}, {(LOCALE, "AGREE", "ziel")})
        self.assertTrue(catalog.warnings)

    def test_conflicting_writes_exclude_affected_catalog_targets(self):
        base = ('addon.localeData.deDE.generalTexts = {'
                'AGREE={gruppe={"Ja"},ziel={"%s"}}, OTHER={gruppe={"Andere"}}}\n')
        for write, expected in (
            ('addon.localeData.deDE.generalTexts.AGREE.gruppe = dynamic',
             {(LOCALE, "AGREE", "ziel"), (LOCALE, "OTHER", "gruppe")}),
            ('addon.localeData.deDE.generalTexts["AGREE"] = nil',
             {(LOCALE, "OTHER", "gruppe")}),
            ('addon.localeData.deDE.generalTexts.AGREE[context] = dynamic',
             {(LOCALE, "OTHER", "gruppe")}),
        ):
            for other_file in (False, True):
                with self.subTest(write=write, other_file=other_file):
                    self.write("RPChatMod/locales/deDE/General.lua",
                               base if other_file else base + write)
                    self.write("RPChatMod/locales/deDE/SocialVoices.lua",
                               write if other_file else "")
                    catalog = discover_catalog(self.root, "RPChatMod", LOCALE)
                    self.assertEqual({t.identity for t in catalog.targets}, expected)

    def test_hexer_ambient_is_target_free_and_pet_observed(self):
        self.write("HexerRP/locales/deDE/Texts.lua",
                   'addon.localeData.deDE.texts = {SHADOW_BOLT={ziel={"%s, %p!"}}}')
        self.write("HexerRP/locales/deDE/Ambient.lua",
                   'addon.localeData.deDE.ambient = {MURMUR={"%p murmelte."},FAKE={"%s!"}}')
        catalog = discover_catalog(self.root, "HexerRP", LOCALE)
        targets = {t.key: t for t in catalog.targets}
        self.assertEqual(targets["SHADOW_BOLT"].placeholders, ("%%", "%p", "%s"))
        self.assertEqual(targets["AMBIENT_MURMUR"].placeholders, ("%%", "%p"))
        self.assertNotIn("AMBIENT_FAKE", targets)
        self.assertNotIn("%s", targets["AMBIENT_DEFAULT"].placeholders)

    def test_rpchatmod_source_only_and_no_emotes(self):
        self.write("RPChatMod/locales/deDE/SpokenEmotes01.lua",
                   'addon.localeData.deDE.generalTexts.AGREE = {gruppe={"Ja."},ziel={"%s!"}}')
        catalog = discover_catalog(self.root, "RPChatMod", LOCALE)
        target = next(t for t in catalog.targets if t.context == "gruppe")
        request = build_request(catalog, [target], self.profile, ["name"], 1)
        with self.assertRaises(GenerationError):
            validate_result(request, self.answer(request, ["*nickt.*"]))
        self.assertEqual(validate_result(request, self.answer(request, ["Einverstanden."]))[0].entries,
                         ("Einverstanden.",))

    def test_linked_source_is_not_read(self):
        original = self.addons / "SchurkenRP/locales/deDE/Texts.lua"
        target = original.with_name("elsewhere.lua")
        original.rename(target)
        try:
            original.symlink_to(target)
        except OSError:
            self.skipTest("Symlinks not available")
        catalog = discover_catalog(self.root, "SchurkenRP", LOCALE)
        self.assertNotIn("GARROTE", {t.key for t in catalog.targets})
        self.assertTrue(catalog.warnings)

    def test_private_fields_and_source_text_are_not_transmitted(self):
        request = self.request()
        payload = json.loads(request.input_json)
        self.assertEqual(payload["profile"], {"name": "Alda", "race": "Zwerg"})
        self.assertEqual(payload["style"]["humor"], 71)
        for absent in (str(self.root), "private lore", "private relation", "leise!", "SpellRegistry"):
            self.assertNotIn(absent, request.input_json)
        self.assertIn("original", request.preview())

    def test_forged_target_duplicate_fields_and_invalid_limits_rejected(self):
        catalog = discover_catalog(self.root, "SchurkenRP", LOCALE)
        target = catalog.targets[0]
        for targets, fields, count in (
            ([replace(target, key="UNKNOWN")], ["name"], 1),
            ([target, target], ["name"], 1),
            ([target], ["account"], 1), ([target], ["name", "name"], 1),
            ([target], [], 1), ([target], ["name"], True),
            ([target], ["name"], 9),
        ):
            with self.subTest(targets=targets, fields=fields, count=count), self.assertRaises(GenerationError):
                build_request(catalog, targets, self.profile, fields, count)

    def test_response_uses_exact_pool_and_validated_variants(self):
        req = self.request()
        provider = Mock(return_value=self.answer(req))
        drafts = generate(req, provider)
        provider.assert_called_once_with(req)
        self.assertEqual(drafts[0].entries, ("Gute Nacht, %s.", "*senkt die Stimme.*"))
        for raw in ('{}', '{"pools":[]}', '{"pools":[],"pools":[]}', 'not JSON', self.answer(req, ["Nur eine."]),
                    self.answer(req).replace("GARROTE", "UNBEKANNT"),
                    self.answer(req).replace('"deDE"', '"frFR"'),
                    self.answer(req).replace('"ziel"', '"gruppe"'),
                    self.answer(req).replace('"entries":', '"extra":1,"entries":')):
            with self.subTest(raw=raw), self.assertRaises(GenerationError):
                validate_result(req, raw)

    def test_invalid_entries_fail_closed(self):
        req = self.request()
        for bad in ("", " ", "/say Hallo", "|cffff0000Test", "%p", "%q", "%s %s",
                    "Wort\nWort", "Wort\u202e", "Wort\u2028", "😺"*64, "*unvollständig",
                    "**", "A * B", "  Rand", "gute nacht, %s."):
            with self.subTest(bad=bad), self.assertRaises(GenerationError):
                validate_result(req, self.answer(req, ["Gute Nacht, %s.", bad]))
        group = self.request(target="gruppe")
        with self.assertRaises(GenerationError):
            validate_result(group, self.answer(group))

    def test_multi_pool_validation_and_missing_or_duplicate_identity(self):
        cat = discover_catalog(self.root, "SchurkenRP", LOCALE)
        targets = tuple(t for t in cat.targets if t.key == "GARROTE")
        req = build_request(cat, targets, self.profile, ["name"], 1)
        rows = [{"locale": t.locale, "key": t.key, "context": t.context, "entries": ["Stille."]}
                for t in targets]
        self.assertEqual(tuple(p.context for p in validate_result(req, json.dumps({"pools": rows[::-1]}))),
                         tuple(t.context for t in targets))
        with self.assertRaises(GenerationError):
            validate_result(req, json.dumps({"pools": [rows[0], rows[0]]}))


class OpenAIAdapterTests(Fixture, unittest.TestCase):
    def response(self, request):
        return {"status": "completed", "output": [
            {"type": "reasoning"},
            {"type": "message", "role": "assistant", "status": "completed",
             "content": [{"type": "output_text", "text": self.answer(request)}]}]}

    def call_with(self, data, request):
        with patch("character_generation_openai._fetch_with_deadline",
                   return_value=json.dumps(data).encode()) as fetch:
            result = OpenAIProvider("test-not-real")(request)
        return result, fetch

    def test_openai_request_body_and_single_request(self):
        req = self.request()
        result, fetch = self.call_with(self.response(req), req)
        self.assertEqual(len(validate_result(req, result)), 1)
        fetch.assert_called_once()
        raw = fetch.call_args.args[0]
        self.assertEqual(raw.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(raw.get_header("Authorization"), "Bearer test-not-real")
        body = json.loads(raw.data)
        self.assertFalse(body["store"])
        self.assertTrue(body["text"]["format"]["strict"])
        self.assertEqual(body["input"], req.input_json)
        self.assertNotIn("test-not-real", repr(OpenAIProvider("test-not-real")))
        self.assertNotIn("test-not-real", raw.data.decode())

    def test_incomplete_refusal_and_unexpected_outputs(self):
        req = self.request()
        for data in ({"status": "incomplete"}, {"status": "failed"},
                     {"status": "completed", "output": []},
                     {"status": "completed", "output": [{"type":"message", "role":"assistant",
                      "status":"completed", "content":[{"type":"refusal","refusal":"No"}]}]},
                     {"status": "completed", "output": [{"type": "function_call"}]}):
            with self.subTest(data=data), self.assertRaises(GenerationError):
                self.call_with(data, req)

    def test_http_failure_does_not_retry_or_leak_provider_text(self):
        opener = MagicMock()
        opener.open.side_effect = urllib.error.HTTPError(
            "https://api.openai.com", 429, "private response", {}, None)
        with patch("character_generation_openai.urllib.request.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "HTTP 429") as error:
                _fetch(urllib.request.Request("https://api.openai.com"), 1)
        opener.open.assert_called_once()
        self.assertNotIn("private response", str(error.exception))

    def test_http_diagnostics_are_specific_bounded_and_sanitized(self):
        cases = (
            (401, {}, "Authentifizierung"),
            (403, {}, "Zugriff verweigert"),
            (404, {"code":"model_not_found"}, "Modell"),
            (400, {"code":"unsupported_parameter"}, "Antwortformat"),
            (400, {"code":"context_length_exceeded"}, "Kontextlimit"),
            (429, {"code":"insufficient_quota"}, "Guthaben"),
            (429, {"code":"credit_balance_exhausted"}, "Guthaben"),
            (429, {"code":"project_spend_limit_exceeded"}, "Ausgabenlimit des API-Projekts"),
            (429, {"code":"api_key_spend_limit_exceeded"}, "Ausgabenlimit des API-Keys"),
            (429, {"code":"organization_usage_limit_exceeded"}, "Nutzungskontingent der Organisation"),
            (429, {"code":"rate_limit_exceeded"}, "Rate-Limit"),
            (429, {"type":"rate_limit_error"}, "Rate-Limit"),
            (429, {"code":"private-unknown-code"}, "Kontingent"),
            (503, {}, "ausgelastet"),
            (302, {}, "Weiterleitung blockiert"),
        )
        for status, error, hint in cases:
            with self.subTest(status=status, hint=hint):
                error["message"] = "private-response sk-test-key C:/private/file"
                raw = io.BytesIO(json.dumps({"error":error}).encode())
                opener = MagicMock()
                opener.open.side_effect = urllib.error.HTTPError(
                    "https://api.openai.com/private", status, "private reason",
                    {"X-Request-ID":"private-header"}, raw)
                with patch("character_generation_openai.urllib.request.build_opener", return_value=opener):
                    with self.assertRaisesRegex(GenerationError, hint) as exc:
                        _fetch(urllib.request.Request("https://api.openai.com"), 1)
                self.assertIn(f"HTTP {status}", str(exc.exception))
                self.assertNotIn("private", str(exc.exception))
                self.assertNotIn("sk-test-key", str(exc.exception))
                opener.open.assert_called_once()
                self.assertTrue(raw.closed)
        for payload in (b"not-json-private", b"x" * (32 * 1024),
                        b'{"error":{"code":{"message":"private"}}}',
                        b'{"error":{"code":"insufficient_quota","code":"rate_limit_exceeded"}}'):
            opener = MagicMock()
            raw = io.BytesIO(payload)
            opener.open.side_effect = urllib.error.HTTPError(
                "https://api.openai.com", 429, "private", {}, raw)
            with patch("character_generation_openai.urllib.request.build_opener", return_value=opener):
                with self.assertRaisesRegex(GenerationError, "Anfragelimit oder Kontingent") as exc:
                    _fetch(urllib.request.Request("https://api.openai.com"), 1)
            self.assertNotIn("private", str(exc.exception))
            self.assertTrue(raw.closed)

    def test_network_diagnostics_do_not_expose_exception_details(self):
        for error, hint in ((TimeoutError("private"), "Zeitlimit"),
                            (urllib.error.URLError(TimeoutError("private")), "Zeitlimit"),
                            (urllib.error.URLError(ssl.SSLError("private")), "TLS"),
                            (urllib.error.URLError("private"), "nicht erreichbar")):
            opener = MagicMock()
            opener.open.side_effect = error
            with patch("character_generation_openai.urllib.request.build_opener", return_value=opener):
                with self.assertRaisesRegex(GenerationError, hint) as exc:
                    _fetch(urllib.request.Request("https://api.openai.com"), 1)
            self.assertNotIn("private", str(exc.exception))

    def test_response_failure_diagnostics_are_specific_and_sanitized(self):
        for data, hint in (
                ({"status":"incomplete","incomplete_details":{"reason":"max_output_tokens"}}, "Ausgabelimit"),
                ({"status":"incomplete","incomplete_details":{"reason":"content_filter"}}, "Inhaltsfilter"),
                ({"status":"failed","error":{"code":"model_not_found","message":"private"}}, "Modell"),
                ({"status":"failed","error":{"code":"insufficient_quota","message":"private"}}, "Guthaben"),
                ({"status":"failed","error":{"code":"private","message":"private"}}, "Modellverarbeitung")):
            with self.subTest(hint=hint), self.assertRaisesRegex(GenerationError, hint) as exc:
                self.call_with(data, self.request())
            self.assertNotIn("private", str(exc.exception))

    def test_total_deadline_stops_trickling_response_and_reaps_process(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.end_headers()
                try:
                    for _ in range(50):
                        self.wfile.write(b"x")
                        self.wfile.flush()
                        time.sleep(0.1)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        before = {p.pid for p in multiprocessing.active_children()}
        start = time.monotonic()
        with patch("character_generation_openai.ENDPOINT",
                   f"http://127.0.0.1:{server.server_port}/"):
            with self.assertRaisesRegex(GenerationError, "Zeitlimit"):
                OpenAIProvider("test-not-real", timeout=1)(self.request())
        self.assertLess(time.monotonic() - start, 3)
        self.assertEqual({p.pid for p in multiprocessing.active_children()} - before, set())

    def test_spawned_request_success_and_http_failure(self):
        req = self.request()
        body = json.dumps(self.response(req)).encode()

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path == "/error":
                    self.send_error(429, "private response")
                elif self.path == "/quota":
                    self.send_response(429)
                    self.end_headers()
                    self.wfile.write(b'{"error":{"code":"credit_balance_exhausted","message":"private response"}}')
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        endpoint = f"http://127.0.0.1:{server.server_port}"
        with patch("character_generation_openai.ENDPOINT", endpoint):
            self.assertEqual(len(validate_result(req, OpenAIProvider("test-not-real")(req))), 1)
        with patch("character_generation_openai.ENDPOINT", endpoint + "/error"):
            with self.assertRaisesRegex(GenerationError, "HTTP 429") as error:
                OpenAIProvider("test-not-real")(req)
            self.assertNotIn("private response", str(error.exception))
        with patch("character_generation_openai.ENDPOINT", endpoint + "/quota"):
            with self.assertRaisesRegex(GenerationError, "Guthaben erschöpft") as error:
                OpenAIProvider("test-not-real")(req)
            self.assertNotIn("private response", str(error.exception))

    def test_bad_credentials_or_model_never_called(self):
        for key, model in (("", "gpt-5-mini"), ("test\nkey", "gpt-5-mini"), ("test", "\n!")):
            with self.assertRaises(GenerationError):
                OpenAIProvider(key, model)
