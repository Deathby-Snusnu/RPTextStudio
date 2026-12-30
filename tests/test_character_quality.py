"""Offline C07 audits, disclosure and untrusted model-response validation."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from character_generation import GenerationError
from character_generation_openai import OpenAIProvider
from character_generation_ollama import OllamaProvider
from character_profiles import CharacterProfile
from character_quality import audit, build_request, review, validate_response
from character_relationships import RelatedCharacter
from character_texts import Character, LEGACY, PersonalInventory, PersonalPool


def pool(locale="deDE", key="ATTACK", entries=("Halt!", "Los!"), context="direkt"):
    return PersonalPool(locale, key, context, entries)


class QualityTests(unittest.TestCase):
    def test_duplicates_technical_and_language_hints(self):
        data = PersonalInventory((pool(entries=("Halt!", "Halt!  ", "Falsch %x")),
                                  pool(key="OTHER", entries=("Halt!",)),
                                  pool("enUS", entries=("Stop!",)),
                                  pool(LEGACY)), (), True)
        result = audit("PaladinRP", data)
        self.assertEqual(len(result.pools), 3)
        self.assertEqual(result.legacy_count, 1)
        self.assertTrue(result.complete)
        self.assertTrue(any(f.kind == "Dublette" and f.indices == (1, 2) for f in result.findings))
        self.assertTrue(any(f.kind == "Technik" and f.indices == (3,) for f in result.findings))
        self.assertEqual(sum(f.kind == "Wiederverwendung" for f in result.findings), 2)
        self.assertTrue(any(f.kind == "Sprachvarianten" and "frFR" in f.detail and "enUS" not in f.detail
                            for f in result.findings if f.pool.key == "ATTACK"))

    def test_partial_and_absent_never_claim_missing_translations(self):
        for present, warnings in ((False, ()), (True, ("Teilbestand",))):
            result = audit("JaegerRP", PersonalInventory((pool(),), warnings, present))
            self.assertFalse(result.complete)
            self.assertFalse(any(f.kind == "Sprachvarianten" for f in result.findings))

    def test_contexts_are_separate_and_locales_not_compared_as_duplicates(self):
        report = audit("PaladinRP", PersonalInventory((pool(), pool("enUS"), pool("frFR", context="gruppe")), (), True))
        self.assertFalse(any(f.kind == "Wiederverwendung" for f in report.findings))
        self.assertEqual(sum(f.kind == "Sprachvarianten" for f in report.findings), 2)

    def test_placeholder_context_checks(self):
        report = audit("PaladinRP", PersonalInventory((pool(entries=("%p", "%s", "%%"), context="gruppe"),), (), True))
        self.assertEqual([f.indices for f in report.findings if f.kind == "Technik"], [(1,), (2,)])

    def test_request_disclosure_and_provider_contract(self):
        profile = CharacterProfile("SECRET_NAME", lore="Chosen lore", speech="Unselected speech")
        request = build_request("PaladinRP", pool(), (1,), profile, ("lore",),
                                related=(RelatedCharacter("Other", "Friend"),))
        payload = json.loads(request.input_json)
        self.assertEqual(payload["originals"], [{"index": 2, "text": "Los!"}])
        self.assertEqual(payload["profile"], {"lore": "Chosen lore"})
        for forbidden in ("SECRET_NAME", "Unselected speech", "Halt!", "goal", "note"):
            self.assertNotIn(forbidden, request.input_json)
        self.assertIn("Other", request.input_json)
        cloud = OpenAIProvider("test-key").payload(request)
        local = OllamaProvider("llama3").payload(request)
        self.assertEqual(cloud["text"]["format"]["name"], "rp_quality")
        self.assertEqual(cloud["text"]["format"]["schema"], local["format"])
        self.assertFalse(cloud["store"])
        self.assertEqual(cloud["max_output_tokens"], 3000)
        self.assertEqual(local["options"]["num_predict"], 3000)

    def test_no_profile_or_contacts_by_default(self):
        request = build_request("PaladinRP", pool(), (0,))
        data = json.loads(request.input_json)
        for name in ("profile", "style", "related_characters"):
            self.assertNotIn(name, data)
        self.assertNotIn("Los!", request.input_json)

    def test_invalid_selection_rejected_before_provider(self):
        for indices in ((), (0, 0), (2,), (True,)):
            with self.assertRaises(GenerationError):
                build_request("PaladinRP", pool(), indices)
        with self.assertRaises(GenerationError):
            build_request("PaladinRP", pool(entries=("%x",)), (0,))

    def test_validated_response_and_no_retry(self):
        request = build_request("PaladinRP", pool(), (1,))
        item = {"category": "style", "indices": [2], "detail": "Stil prüfen."}
        calls = []
        def provider(req):
            calls.append(req)
            return json.dumps({"findings": [item]})
        result = review(request, provider)
        self.assertEqual(result[0].indices, (2,))
        self.assertEqual(len(calls), 1)
        self.assertEqual(validate_response(request, '{"findings":[]}'), ())
        invalid = [dict(item, indices=[1]), dict(item, indices=[True]), dict(item, indices=[2,2]),
                   dict(item, category="rewrite"), dict(item, detail="a"*501), dict(item, detail="x\n"),
                   dict(item, text="rewrite")]
        for bad in invalid:
            with self.subTest(bad=bad), self.assertRaises(GenerationError):
                validate_response(request, json.dumps({"findings": [bad]}))
        for raw in ('{"findings":[],"findings":[]}', '{"findings":{},"extra":1}', 'not JSON',
                    json.dumps({"findings": [item]*17}), json.dumps({"findings": [item,item]})):
            with self.assertRaises(GenerationError):
                validate_response(request, raw)


try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class QualityDialogTests(unittest.TestCase):
    def test_local_dialog_no_write_and_ai_explicit(self):
        from character_quality_dialog import CharacterQualityDialog, AIQualityDialog
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            char = Character(Path(tmp), "A", "Realm", "Test")
            char.saved_variables.mkdir(parents=True)
            path = char.saved_variables / "PaladinRP.lua"
            raw = b'PaladinRP_CharacterDB = { personalTextsByLocale = { deDE = { ATTACK = {"Halt!", "Halt!"} } } }'
            path.write_bytes(raw)
            dialog = CharacterQualityDialog(char, "PaladinRP")
            try:
                self.assertIn("Dublette", dialog.findings.toPlainText())
                self.assertFalse(dialog.ai_button.isEnabled())
                dialog.pool.setCurrentIndex(1)
                self.assertTrue(dialog.ai_button.isEnabled())
                self.assertIn("1. Halt!", dialog.lines.toPlainText())
                ai = AIQualityDialog(char, "PaladinRP", raw, dialog.pool.currentData(),
                                     profile_directory=Path(tmp)/"profiles")
                try:
                    self.assertFalse(ai.send.isEnabled())
                    ai.lines.item(0).setSelected(True)
                    self.assertTrue(ai.send.isEnabled())
                    path.write_bytes(raw + b"\n")
                    with patch("character_quality_dialog.warn") as warning, patch.object(ai.provider_control,"create") as create:
                        ai.start_review()
                        warning.assert_called_once()
                        create.assert_not_called()
                finally:
                    ai.close()
                self.assertEqual(path.read_bytes(), raw + b"\n")
            finally:
                dialog.close()
                app.processEvents()
