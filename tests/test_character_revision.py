"""Existing localized RP pools: data disclosure, indexed revision, safe writes."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import Mock, patch

from character_generation import GenerationError
from character_generation_openai import OpenAIProvider
from character_profiles import CharacterProfile, CharacterStyle
from character_revision import (
    RevisedLine, build_revision_request, compose_approved, prepare_revision,
    read_revision_pool, revise, validate_revision,
)
from character_text_edit import apply_edit
from character_texts import Character, CharacterDataError, PersonalPool, inventory_from_bytes

ADDON = "SchurkenRP"
KEY = "PERSONAL_CUSTOM"
ORIGINALS = ("Leise, %s. %s!", "*beugt sich zu %s.*", "Nicht senden: mein Geheimnis.")
SOURCE = '''SchurkenRP_CharacterDB = {
    personalPriority = 67,
    personalTexts = { PERSONAL_CUSTOM = {"Legacy"} },
    personalTextsByLocale = {
        deDE = {
            PERSONAL_CUSTOM = {
                "Direkte Zeile.",
                ziel = {"Leise, %s. %s!", "*beugt sich zu %s.*", "Nicht senden: mein Geheimnis."},
                gruppe = {"Gruppenzeile."},
            },
            OTHER = {"Andere Zeile."},
        },
        enUS = { PERSONAL_CUSTOM = { ziel = {"Quiet."} } },
    },
}
'''.encode()


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.character = Character(Path(self.temp.name).resolve(), "PRIVATE_ACCOUNT", "PRIVATE_REALM", "PRIVATE_CHAR")
        self.character.saved_variables.mkdir(parents=True)
        self.path = self.character.saved_variables / (ADDON + ".lua")
        self.path.write_bytes(SOURCE)
        self.pool = PersonalPool("deDE", KEY, "ziel", ORIGINALS)
        self.profile = CharacterProfile("Privater RP-Name", race="Zwerg", lore="Nicht gesendete Lore",
                                        style=CharacterStyle(irony=90))

    def request(self, indices=(0, 1)):
        return build_revision_request(ADDON, self.pool, indices, self.profile, ("race",),
                                      goal="voice", note="Trocken")

    def response(self, request=None, rows=None):
        request = request or self.request()
        return json.dumps({"locale": request.locale, "key": request.key, "context": request.context,
                           "revisions": rows if rows is not None else [
                               {"index": 2, "text": "*neigt sich zu %s.*"},
                               {"index": 1, "text": "%s, leise jetzt, %s."}]})

    def test_exact_existing_pool_without_any_registry(self):
        self.assertEqual(read_revision_pool(self.character, ADDON, SOURCE, self.pool), self.pool)
        self.assertFalse((self.character.client_root / "Interface").exists())
        for wrong in (replace(self.pool, locale="sprachunabhängig"), replace(self.pool, key="UNKNOWN"),
                      replace(self.pool, entries=self.pool.entries[:1])):
            with self.subTest(wrong=wrong), self.assertRaises((GenerationError, CharacterDataError)):
                read_revision_pool(self.character, ADDON, SOURCE, wrong)

    def test_selected_originals_and_profile_are_only_transmitted_data(self):
        req = self.request()
        body = json.loads(req.input_json)
        self.assertEqual(body["originals"], [{"index": 1, "text": ORIGINALS[0]},
                                             {"index": 2, "text": ORIGINALS[1]}])
        self.assertEqual(body["profile"], {"race": "Zwerg"})
        self.assertEqual(body["style"]["irony"], 90)
        self.assertEqual(body["note"], "Trocken")
        for secret in ("PRIVATE_", str(self.character.client_root), ORIGINALS[2],
                       "Privater RP-Name", "Nicht gesendete Lore", "Gruppenzeile", "Legacy"):
            self.assertNotIn(secret, req.input_json)

    def test_without_profile_or_sources(self):
        req = build_revision_request(ADDON, self.pool, [2], None, goal="concise")
        self.assertNotIn("profile", json.loads(req.input_json))
        self.assertNotIn("style", json.loads(req.input_json))
        self.assertEqual(req.rows[0].original, ORIGINALS[2])

    def test_invalid_requests(self):
        for indices, fields, goal, note in (
            ([], [], "voice", ""), ([0, 0], [], "voice", ""), ([3], [], "voice", ""),
            ([True], [], "voice", ""), ([0], ["account"], "voice", ""), ([0], ["race", "race"], "voice", ""),
            ([0], [], "invented", ""), ([0], [], "voice", "a" * 601), ([0], [], "voice", "bad\nline"),
        ):
            with self.subTest(indices=indices, fields=fields, goal=goal, note=note), self.assertRaises(GenerationError):
                build_revision_request(ADDON, self.pool, indices, self.profile, fields, goal=goal, note=note)
        with self.assertRaises(GenerationError):
            build_revision_request(ADDON, replace(self.pool, entries=("A",)*10), range(9), None)

    def test_stale_snapshot_and_partial_literal_are_rejected(self):
        self.path.write_bytes(SOURCE + b"\n")
        with self.assertRaises(GenerationError):
            read_revision_pool(self.character, ADDON, SOURCE, self.pool)
        raw = SOURCE.replace(b'"Direkte Zeile."', b'["unexpected"] = "value"')
        self.path.write_bytes(raw)
        with self.assertRaises(CharacterDataError):
            read_revision_pool(self.character, ADDON, raw, self.pool)
        raw = SOURCE.replace(b'"Nicht senden: mein Geheimnis."', b'true')
        self.path.write_bytes(raw)
        with self.assertRaises(CharacterDataError):
            read_revision_pool(self.character, ADDON, raw, replace(self.pool, entries=ORIGINALS[:2]))

    def test_response_order_uses_indices_and_calls_once(self):
        req = self.request()
        fake = Mock(return_value=self.response(req))
        result = revise(req, fake)
        fake.assert_called_once_with(req)
        self.assertEqual(result, (RevisedLine(0, ORIGINALS[0], "%s, leise jetzt, %s."),
                                  RevisedLine(1, ORIGINALS[1], "*neigt sich zu %s.*")))

    def test_reject_wrong_identity_missing_unknown_and_duplicate_indices(self):
        req = self.request()
        raw = self.response(req)
        for invalid in (
            raw.replace(KEY, "OTHER"), raw.replace('"deDE"', '"enUS"'), raw.replace('"ziel"', '"gruppe"'),
            self.response(req, [{"index": 1, "text": "%s %s"}]),
            self.response(req, [{"index": 1, "text": "%s %s"}, {"index": 1, "text": "%s %s"}]),
            self.response(req, [{"index": 3, "text": "%s %s"}, {"index": 2, "text": "*%s*"}]),
            self.response(req, [{"index": True, "text": "%s %s"}, {"index": 2, "text": "*%s*"}]),
            '{"locale":"deDE","locale":"deDE","key":"PERSONAL_CUSTOM","context":"ziel","revisions":[]}',
            "not JSON", raw.replace('"index": 2', '"index": 2, "extra": true'),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(GenerationError):
                validate_revision(req, invalid)

    def test_exact_placeholder_count_and_emote_type_preserved(self):
        req = self.request()
        for bad in ("%s", "%s %s %s", "%s %s %%", "*%s %s*", "%s %s %q", "%s %s\n",
                    " %s %s", "%s %s |cffff0000", "%s %s \u202e", "%s %s " + "ä"*130):
            with self.subTest(bad=bad), self.assertRaises(GenerationError):
                validate_revision(req, self.response(req, [{"index": 1, "text": bad},
                                                           {"index": 2, "text": "*%s*"}]))
        with self.assertRaises(GenerationError):
            validate_revision(req, self.response(req, [{"index": 1, "text": "%s %s"},
                                                       {"index": 2, "text": "%s"}]))
        self.assertEqual(len(validate_revision(req, self.response(req))), 2)

    def test_approval_preserves_unselected_and_revalidates_manual_edits(self):
        proposals = validate_revision(self.request(), self.response())
        after = compose_approved(ADDON, self.pool, proposals[:1])
        self.assertEqual(after, (proposals[0].text, *ORIGINALS[1:]))
        for approval in ((), (replace(proposals[0], original="Fake"),),
                         (replace(proposals[0], text="%s"),), (proposals[0], proposals[0])):
            with self.subTest(approval=approval), self.assertRaises(GenerationError):
                compose_approved(ADDON, self.pool, approval)

    def test_validation_errors_identify_actual_pool_row(self):
        pool = replace(self.pool, entries=("A", "B", "C", "D", "Hallo %s"))
        req = build_revision_request(ADDON, pool, [4], None)
        for text, reason in (
            ("", "Leere Texte"),
            (" Hallo %s", "unzulässigen Leerraum"),
            ("Hallo", "Platzhalter"),
            ("*Hallo %s*", "Gesprochener Text"),
        ):
            with self.subTest(text=text):
                with self.assertRaises(GenerationError) as response_error:
                    validate_revision(req, self.response(req, [{"index": 5, "text": text}]))
                with self.assertRaises(GenerationError) as approval_error:
                    compose_approved(ADDON, pool, [RevisedLine(4, "Hallo %s", text)])
                for error in (response_error.exception, approval_error.exception):
                    self.assertTrue(str(error).startswith("Zeile 5: "), str(error))
                    self.assertIn(reason, str(error))

    def test_original_line_error_identifies_actual_pool_row(self):
        pool = replace(self.pool, entries=("A", "B", "C", "D", " Hallo"))
        with self.assertRaisesRegex(GenerationError, "^Zeile 5: .*unzulässigen Leerraum"):
            build_revision_request(ADDON, pool, [4], None)

    def test_new_duplicates_not_allowed_even_against_unselected_lines(self):
        pool = replace(self.pool, entries=("A", "B", "B"))
        with self.assertRaises(GenerationError):
            compose_approved(ADDON, pool, [RevisedLine(0, "A", "b")])
        self.assertEqual(compose_approved(ADDON, pool, [RevisedLine(0, "A", "C")]), ("C", "B", "B"))

    def test_apply_requires_review_and_preserves_every_other_pool(self):
        proposals = validate_revision(self.request(), self.response())
        plan = prepare_revision(self.character, ADDON, SOURCE, self.pool, proposals[:1])
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertFalse(plan.placeholder_changed)
        with self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=False)
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_edit(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), SOURCE)
        before = inventory_from_bytes(SOURCE, ADDON)
        after = inventory_from_bytes(self.path.read_bytes(), ADDON)
        self.assertEqual(tuple(p for p in before.pools if p != self.pool),
                         tuple(p for p in after.pools if (p.locale, p.key, p.context) != ("deDE", KEY, "ziel")))
        self.assertIn(b"personalPriority = 67", self.path.read_bytes())
        self.assertIn(proposals[0].text, next(p.entries for p in after.pools if
                      (p.locale, p.key, p.context) == ("deDE", KEY, "ziel")))

    def test_stale_after_preview_blocks_apply(self):
        plan = prepare_revision(self.character, ADDON, SOURCE, self.pool, validate_revision(self.request(), self.response()))
        changed = SOURCE + b"\n"
        self.path.write_bytes(changed)
        with patch("character_text_edit.assert_wow_closed"), self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=True)
        self.assertEqual(self.path.read_bytes(), changed)

    def test_openai_revision_schema_and_explicit_payload(self):
        req = self.request()
        provider = OpenAIProvider("test-not-real")
        payload = provider.payload(req)
        self.assertEqual(payload["input"], req.input_json)
        self.assertEqual(payload["text"]["format"]["name"], "rp_revisions")
        self.assertTrue(payload["text"]["format"]["strict"])
        self.assertFalse(payload["store"])
        self.assertNotIn("test-not-real", json.dumps(payload))
        self.assertIn("exact per-line counts", payload["instructions"])
