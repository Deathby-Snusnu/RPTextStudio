"""Language-adaptation plans, strict validation and protected destination writes."""
from dataclasses import replace
import json
import unittest
from unittest.mock import Mock, patch

from character_collection import (
    build_job, bundle_bytes, complete_translation_pools, compose_bundle,
    estimate, identity, prepare_collection_import, read_collection, run_job, selectable,
)
from character_generation import Catalog, GenerationError, Target
from character_generation_openai import OpenAIProvider
from character_text_transfer import apply_transfer, parse_bundle
from character_texts import PersonalPool
from character_translation import (
    INSTRUCTIONS, TranslationChoice, TranslationRequest, build_translation_request,
    validate_translation,
)
from test_character_collection import ADDON, SOURCE, Fixture


def translation_response(request):
    return json.dumps({"locale": request.locale, "key": request.key, "context": request.context,
                       "revisions": [{"index": row.index + 1,
                                      "text": f"{request.locale}: {row.original}"}
                                     for row in request.rows]}, ensure_ascii=False)


class TranslationTests(Fixture, unittest.TestCase):
    def choices(self, locale="deDE"):
        return selectable(self.collection, self.catalog, "translate", source_locale=locale)

    def job(self, choices=None, source_locale="deDE", profile=None, fields=()):
        return build_job(self.collection, self.catalog, "translate",
                         self.choices(source_locale) if choices is None else choices,
                         profile, fields, source_locale=source_locale)

    def test_only_missing_verified_destinations_matching_source_context(self):
        self.assertEqual({identity(c) for c in self.choices()},
                         {("enUS", "HELLO", "ziel"), ("frFR", "HELLO", "ziel"),
                          ("frFR", "HELLO", "gruppe")})
        self.assertEqual({identity(c) for c in self.choices("enUS")},
                         {("frFR", "HELLO", "gruppe")})
        self.assertEqual(self.choices("frFR"), ())
        self.assertTrue(all(c.source.locale == "deDE" for c in self.choices()))

    def test_incompatible_placeholder_and_unverified_target_excluded(self):
        catalog = Catalog(ADDON, (Target("enUS", "HELLO", "ziel", ("%%",)),
                                 Target("enUS", "MY_ACTION", "gruppe", ("%%",)),
                                 Target("frFR", "HELLO", "gruppe", ("%%",))))
        self.assertEqual([identity(c) for c in selectable(self.collection, catalog, "translate")],
                         [("frFR", "HELLO", "gruppe")])
        invalid = TranslationChoice(self.choices()[0].source, catalog.targets[0])
        with self.assertRaises(GenerationError):
            build_translation_request(ADDON, invalid, [0])

    def test_explicit_source_and_existing_destination_cannot_be_forged(self):
        c = self.choices()[0]
        with self.assertRaises(GenerationError):
            self.job([c], source_locale="enUS")
        forged = TranslationChoice(c.source, Target("deDE", c.key, c.context, ("%s","%%")))
        with self.assertRaises(GenerationError):
            self.job([forged])
        with self.assertRaises(GenerationError):
            self.job([c,c])

    def test_payload_privacy_and_destination_language(self):
        req = self.job([self.choices()[0]], profile=self.profile, fields=("race",)).requests[0]
        self.assertIsInstance(req, TranslationRequest)
        payload = OpenAIProvider("fake-key").payload(req)
        data = json.loads(payload["input"])
        self.assertEqual(payload["instructions"], INSTRUCTIONS)
        self.assertEqual(payload["text"]["format"]["name"], "rp_translations")
        self.assertEqual(data["source_locale"], "deDE")
        self.assertEqual(data["source_language"], "Deutsch")
        self.assertEqual(data["locale"], "enUS")
        self.assertEqual(data["language"], "English")
        self.assertEqual(data["profile"], {"race":"Zwerg"})
        self.assertNotIn("style", data)
        self.assertEqual([row["text"] for row in data["originals"]], ["Hallo, %s.", "Noch ein Gruss, %s."])
        for secret in ("SECRET_", "Privater Name", "Nicht freigegebene Lore", "Altbestand",
                       "Hallo euch.", "Individueller Text.", "fake-key", str(self.root)):
            self.assertNotIn(secret, req.input_json)

    def test_no_profile_needed_and_source_reversal(self):
        req = self.job(source_locale="enUS").requests[0]
        self.assertEqual(req.source_locale, "enUS")
        self.assertEqual(req.locale, "frFR")
        self.assertNotIn("profile", json.loads(req.input_json))

    def test_bad_locale_indices_tokens_and_duplicate_response(self):
        req = self.job([self.choices()[0]]).requests[0]
        data = json.loads(translation_response(req))
        for bad in (
            dict(data, locale="deDE"),
            dict(data, key="BYE"),
            dict(data, revisions=data["revisions"][:1]),
            dict(data, revisions=[data["revisions"][0]] * 2),
            dict(data, revisions=[{"index":1,"text":"No target"},data["revisions"][1]]),
            dict(data, revisions=[{"index":1,"text":"%s %s"},data["revisions"][1]]),
            dict(data, revisions=[{"index":1,"text":"%s!"},{"index":2,"text":"%s!"}]),
            dict(data, revisions=[{"index":1,"text":"/say %s"},data["revisions"][1]]),
        ):
            with self.subTest(bad=bad), self.assertRaises(GenerationError):
                validate_translation(req, json.dumps(bad))
        data["revisions"].reverse()
        self.assertEqual([row.index for row in validate_translation(req, json.dumps(data))], [0,1])

    def test_emotes_and_repeated_placeholders_preserved(self):
        source = PersonalPool("deDE","HELLO","ziel",("*nickt %s zu und grüsst %s*",))
        target = Target("enUS","HELLO","ziel",("%s","%%"))
        req = build_translation_request("JaegerRP", TranslationChoice(source,target), [0])
        def result(text):
            return json.dumps({"locale":"enUS","key":"HELLO","context":"ziel",
                               "revisions":[{"index":1,"text":text}]})
        self.assertEqual(validate_translation(req,result("*nods to %s and greets %s*"))[0].index,0)
        for text in ("Nods to %s and greets %s", "*nods to %s*", "*nods to %s and %s %%*"):
            with self.assertRaises(GenerationError):
                validate_translation(req,result(text))

    def test_complete_pool_approval_and_revalidation(self):
        job = self.job()
        result = run_job(job, translation_response)
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.total, 3)
        coord = ("enUS","HELLO","ziel")
        drafts = tuple(d for d in result.drafts if d.identity == coord)
        self.assertEqual(len(drafts),2)
        with self.assertRaisesRegex(GenerationError, "vollständig"):
            compose_bundle(job, drafts[:1])
        with self.assertRaises(GenerationError):
            compose_bundle(job, (replace(drafts[0], text="No placeholder."),drafts[1]))
        with self.assertRaises(GenerationError):
            compose_bundle(job, (replace(drafts[0], original="Fake %s"),drafts[1]))
        bundle = compose_bundle(job, tuple(reversed(drafts)))
        self.assertEqual(bundle.pools[0].entries, tuple(d.text for d in drafts))
        self.assertEqual(parse_bundle(bundle_bytes(bundle)),bundle)
        self.assertEqual(self.path.read_bytes(),SOURCE)

    def test_transfer_writes_only_missing_destinations_and_preserves_backup(self):
        job = self.job()
        result = run_job(job, translation_response)
        plan = prepare_collection_import(job, result.drafts)
        self.assertEqual(plan.mode, "missing")
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_transfer(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), SOURCE)
        after = read_collection(self.character, ADDON, self.path.read_bytes())
        by_key = {identity(p):p.entries for p in after.pools}
        for p in self.collection.pools:
            self.assertEqual(by_key[identity(p)],p.entries)
        self.assertEqual(len(after.pools),len(self.collection.pools)+3)
        self.assertIn(b"Altbestand",self.path.read_bytes())
        self.assertIn(b"67",self.path.read_bytes())

    def test_split_pool_and_incomplete_batches_not_committable(self):
        raw = SOURCE.replace(b'{"Hallo, %s.", "Noch ein Gruss, %s."}',
                             b'{' + b','.join(f'"Zeile {i}, %s."'.encode() for i in range(10)) + b'}')
        self.path.write_bytes(raw)
        self.collection = read_collection(self.character, ADDON, raw)
        c = self.choices()[0]
        self.assertEqual(estimate("translate",[c],8),(2,10))
        job = self.job([c])
        self.assertEqual([len(r.rows) for r in job.requests],[8,2])
        provider = Mock(side_effect=[translation_response(job.requests[0]),"{}"])
        result = run_job(job,provider)
        self.assertEqual(result.status,"error")
        self.assertEqual(len(result.drafts),8)
        self.assertEqual(complete_translation_pools(job,result.drafts),set())
        with self.assertRaisesRegex(GenerationError,"vollständig"):
            compose_bundle(job,result.drafts)
        self.assertEqual(self.path.read_bytes(),raw)

    def test_duplicate_across_batches_rejected_at_composition(self):
        raw = SOURCE.replace(b'{"Hallo, %s.", "Noch ein Gruss, %s."}',
                             b'{' + b','.join(f'"Zeile {i}, %s."'.encode() for i in range(10)) + b'}')
        self.path.write_bytes(raw)
        self.collection = read_collection(self.character, ADDON, raw)
        job = self.job([self.choices()[0]])
        result = run_job(job, translation_response)
        self.assertEqual(len(result.drafts),10)
        edited = (*result.drafts[:-1], replace(result.drafts[-1],text=result.drafts[0].text))
        with self.assertRaisesRegex(GenerationError,"doppelte"):
            compose_bundle(job,edited)

    def test_stale_snapshot_cannot_write_or_send(self):
        job = self.job()
        result = run_job(job,translation_response)
        self.path.write_bytes(SOURCE+b"\n")
        with self.assertRaises(GenerationError):
            prepare_collection_import(job,result.drafts)
        provider = Mock(side_effect=translation_response)
        self.assertEqual(run_job(job,provider).status,"error")
        provider.assert_not_called()


if __name__ == "__main__":
    unittest.main()
