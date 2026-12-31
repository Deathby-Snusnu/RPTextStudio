"""Language matrix uses exactly the existing missing-target translation contract."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from character_generation import Catalog, GenerationError, Target
from character_texts import CharacterDataError
from character_translation import translation_choices
from character_translation_overview import (
    ELIGIBLE, INCOMPATIBLE, NO_SOURCE, PRESENT, UNVERIFIED, TranslationOverview,
    inspect_translations,
)
from test_character_collection import ADDON, SOURCE, Fixture


class TranslationOverviewTests(Fixture, unittest.TestCase):
    def overview(self):
        return inspect_translations(self.character, ADDON, SOURCE)

    def test_matrix_has_exact_contexts_and_existing_target_protection(self):
        model = self.overview()
        rows = {r.identity: r for r in model.rows("deDE", "enUS")}
        self.assertEqual(set(rows), {("HELLO", "ziel"), ("HELLO", "gruppe"), ("MY_ACTION", "direkt")})
        target = rows["HELLO", "ziel"]
        self.assertEqual(target.status, ELIGIBLE)
        self.assertEqual(target.pool("deDE").entries, ("Hallo, %s.", "Noch ein Gruss, %s."))
        self.assertIsNone(target.pool("enUS"))
        group = rows["HELLO", "gruppe"]
        self.assertEqual(group.status, PRESENT)
        self.assertEqual(group.pool("enUS").entries, ("Hello.",))
        self.assertIsNone(group.choice)
        self.assertEqual(rows["MY_ACTION", "direkt"].status, UNVERIFIED)
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_all_six_directions_match_authoritative_choices(self):
        model = self.overview()
        for source in ("deDE", "enUS", "frFR"):
            for target in ("deDE", "enUS", "frFR"):
                if source == target:
                    with self.assertRaises(GenerationError):
                        model.rows(source, target)
                    continue
                with self.subTest(source=source, target=target):
                    expected = {c for c in translation_choices(model.collection, model.catalog, source)
                                if c.locale == target}
                    self.assertEqual({r.choice for r in model.rows(source, target) if r.status == ELIGIBLE},
                                     expected)
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_no_source_unverified_and_incompatible_are_distinct(self):
        model = self.overview()
        catalog = Catalog(ADDON, (Target("enUS", "HELLO", "ziel", ("%%",)),))
        model = replace(model, catalog=catalog)
        rows = {r.identity: r for r in model.rows("deDE", "enUS")}
        self.assertEqual(rows["HELLO", "ziel"].status, INCOMPATIBLE)
        self.assertEqual(rows["HELLO", "gruppe"].status, PRESENT)
        self.assertEqual(rows["MY_ACTION", "direkt"].status, UNVERIFIED)
        rows = {r.identity: r for r in model.rows("frFR", "enUS")}
        self.assertEqual(rows["HELLO", "ziel"].status, NO_SOURCE)
        self.assertEqual(rows["HELLO", "gruppe"].status, PRESENT)

    def test_missing_personal_file_does_not_read_standard_sources(self):
        self.path.unlink()
        with patch("character_translation_overview.discover_collection_catalog") as discover:
            model = inspect_translations(self.character, ADDON, None)
        discover.assert_not_called()
        self.assertFalse(model.rows("deDE", "enUS"))
        self.assertFalse(self.path.exists())

    def test_partial_or_stale_snapshot_rejected_before_catalog(self):
        bad = SOURCE.replace(b'{"Hallo euch."}', b'{false}')
        self.path.write_bytes(bad)
        with patch("character_translation_overview.discover_collection_catalog") as discover:
            with self.assertRaises((GenerationError, CharacterDataError)):
                inspect_translations(self.character, ADDON, SOURCE)
            with self.assertRaises((GenerationError, CharacterDataError)):
                inspect_translations(self.character, ADDON, bad)
        discover.assert_not_called()
        self.assertEqual(self.path.read_bytes(), bad)
