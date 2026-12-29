"""Standard-source comparison, reviewed append-only transfer, and offscreen UI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from character_comparison import compare_pools, prepare_append, verify_standard
from character_generation import discover_catalog, build_request
from character_profiles import CharacterProfile
from character_text_edit import apply_edit
from character_texts import CharacterDataError, discover_characters, inventory_from_bytes

ADDON = "RPChatMod"
SOURCE = '''addon.localeData.deDE.generalTexts = {
 AGREE = {gruppe={"Ja", "Genau", "Ja"}, ziel={"%s, ja!"}},
 THANK = {gruppe={"Danke!"}},
 BAD = {gruppe={"%s", "Gut"}}
}'''
SAVED = b'''RPChatMod_CharacterDB = {
 personalTextChance = 40,
 personalTexts = { AGREE = {gruppe={"Legacy"}} },
 personalTextsByLocale = {
  deDE = { AGREE = {gruppe={"Ja", "Meine Meinung"}, ziel={"Mein Ziel %s"}},
           CUSTOM = {gruppe={"Eigener Pool"}} },
  enUS = { AGREE = {gruppe={"Sure"}} }
 }
}'''


class Fixture:
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "Interface" / "AddOns" / ADDON / "locales" / "deDE" / "General.lua"
        self.source.parent.mkdir(parents=True)
        self.source.write_text(SOURCE, encoding="utf-8")
        for realm, account in (("Realm1", "A"), ("Realm2", "B")):
            folder = self.root / "WTF" / "Account" / account / realm / "SameName" / "SavedVariables"
            folder.mkdir(parents=True)
            (folder / (ADDON + ".lua")).write_bytes(SAVED)
        self.char, self.other = discover_characters(self.root)
        self.path = self.char.saved_variables / (ADDON + ".lua")
        self.other_path = self.other.saved_variables / (ADDON + ".lua")

    def compare(self, locale="deDE", snapshot=SAVED):
        return compare_pools(self.char, ADDON, locale, snapshot)

    def row(self, result, key="AGREE", context="gruppe"):
        return next(r for r in result.rows if (r.key, r.context) == (key, context))


class ComparisonTests(Fixture, unittest.TestCase):
    def test_exact_context_language_and_legacy_separation(self):
        data = self.compare()
        row = self.row(data)
        self.assertEqual(row.standard.entries, ("Ja", "Genau", "Ja"))
        self.assertEqual(row.personal.entries, ("Ja", "Meine Meinung"))
        self.assertEqual(self.row(data, context="ziel").standard.entries, ("%s, ja!",))
        self.assertIsNone(self.row(data, "THANK").personal)
        self.assertIsNone(self.row(data, "CUSTOM").standard)
        self.assertNotIn("Legacy", [line for r in data.rows if r.personal for line in r.personal.entries])
        english = self.compare("enUS")
        self.assertEqual(self.row(english).personal.entries, ("Sure",))
        self.assertIsNone(self.row(english).standard)
        self.assertEqual(self.path.read_bytes(), SAVED)
        self.assertEqual(self.other_path.read_bytes(), SAVED)
        self.assertEqual(self.source.read_text(encoding="utf-8"), SOURCE)

    def test_append_deduplicates_and_preserves_every_other_pool(self):
        data = self.compare()
        plan = prepare_append(data, self.row(data), [2, 1, 0, 1])
        self.assertEqual(plan.before, ("Ja", "Meine Meinung"))
        self.assertEqual(plan.after, ("Ja", "Meine Meinung", "Genau"))
        self.assertEqual(self.path.read_bytes(), SAVED)
        with self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=False)
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_edit(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), SAVED)
        self.assertEqual(self.other_path.read_bytes(), SAVED)
        self.assertEqual(self.source.read_text(encoding="utf-8"), SOURCE)
        before = {(p.locale,p.key,p.context): p.entries for p in inventory_from_bytes(SAVED, ADDON).pools}
        after = {(p.locale,p.key,p.context): p.entries for p in inventory_from_bytes(self.path.read_bytes(), ADDON).pools}
        before[("deDE", "AGREE", "gruppe")] = plan.after
        self.assertEqual(after, before)
        self.assertIn(b"personalTextChance = 40", self.path.read_bytes())

    def test_create_missing_personal_context_and_reject_duplicates(self):
        data = self.compare()
        plan = prepare_append(data, self.row(data, "THANK"), [0])
        self.assertEqual(plan.before, ())
        self.assertEqual(plan.after, ("Danke!",))
        with self.assertRaises(CharacterDataError):
            prepare_append(data, self.row(data), [0,2])
        for indices in ([], [-1], [True], [3]):
            with self.subTest(indices=indices), self.assertRaises(CharacterDataError):
                prepare_append(data, self.row(data), indices)
        with self.assertRaises(CharacterDataError):
            prepare_append(data, self.row(data, "BAD"), [0])  # target in group
        self.assertEqual(self.path.read_bytes(), SAVED)

    def test_reject_stale_source_or_target_and_ambiguous_source(self):
        data = self.compare()
        row = self.row(data)
        plan = prepare_append(data, row, [1])
        self.source.write_text(SOURCE.replace("Genau", "Anders"), encoding="utf-8")
        with self.assertRaises(CharacterDataError):
            verify_standard(data, row)
        with self.assertRaises(CharacterDataError):
            prepare_append(data, row, [1])
        self.source.write_text(SOURCE, encoding="utf-8")
        self.path.write_bytes(SAVED + b"\n-- external edit")
        with self.assertRaises(CharacterDataError):
            prepare_append(data, row, [1])
        with patch("character_text_edit.assert_wow_closed"), self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=True)
        self.assertFalse(list(self.path.parent.glob("*.bak")))
        self.path.write_bytes(SAVED)
        self.source.write_text(SOURCE + SOURCE, encoding="utf-8")
        fresh = self.compare()
        self.assertIsNone(self.row(fresh).standard)
        self.assertTrue(fresh.warnings)

    def test_absent_saved_variables_remains_read_only_and_missing_source_is_explicit(self):
        self.path.unlink()
        data = self.compare(snapshot=None)
        self.assertIsNone(self.row(data).personal)
        with self.assertRaises(CharacterDataError):
            prepare_append(data, self.row(data), [1])
        self.assertFalse(self.path.exists())
        self.path.write_bytes(SAVED)
        self.source.unlink()
        fresh = self.compare()
        self.assertIsNone(self.row(fresh).standard)
        with self.assertRaises(CharacterDataError):
            prepare_append(fresh, self.row(fresh), [0])

    def test_partial_personal_pool_does_not_get_overwritten(self):
        raw = SAVED.replace(b'"Ja", "Meine Meinung"', b'"Ja", 123')
        self.path.write_bytes(raw)
        data = self.compare(snapshot=raw)
        self.assertFalse(data.personal_complete)
        with self.assertRaises(CharacterDataError):
            prepare_append(data, self.row(data), [1])
        self.assertEqual(self.path.read_bytes(), raw)

    def test_source_pools_are_opt_in_and_not_model_input(self):
        normal = discover_catalog(self.root, ADDON, "deDE")
        evidence = discover_catalog(self.root, ADDON, "deDE", include_sources=True)
        self.assertEqual(normal.targets, evidence.targets)
        self.assertFalse(normal.source_pools)
        self.assertEqual(len(evidence.source_pools), len(evidence.targets))
        target = next(t for t in evidence.targets if t.key == "THANK")
        request = build_request(evidence, [target], CharacterProfile("Test"), ("name",), 1)
        self.assertNotIn("Danke!", request.input_json)

    def test_class_source_registry_ambient_and_music_mapping(self):
        root = self.root / "Interface" / "AddOns"
        registry = root / "RPChatMod" / "core" / "SpellRegistry.lua"
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_text('add("ROGUE","GARROTE",{703})', encoding="utf-8")
        base = root / "SchurkenRP"
        locale = base / "locales" / "deDE"
        locale.mkdir(parents=True)
        (locale / "Texts.lua").write_text(
            'addon.localeData.deDE.texts={GARROTE={ziel={"%s, leise!"},gruppe={"Still."}}, GUESS={gruppe={"Guess"}}}',
            encoding="utf-8")
        (locale / "Ambient.lua").write_text(
            'addon.localeData.deDE.ambient={NEUTRAL={"Schweigen."}}', encoding="utf-8")
        music = base / "music" / "MusicRP.lua"
        music.parent.mkdir()
        music.write_text("""local _, addon = ...
addon.musicRP = {deDE={}, enUS={}, frFR={}}
addon.musicRPReferences = {GARROTE={artist="A",song="B"}}
addon.musicRP.deDE.GARROTE = {gruppe={"Takt"},ziel={"%s, Rhythmus!"}}
function addon.ChooseMusicText(key)
    return nil
end
""", encoding="utf-8")
        result = discover_catalog(self.root, "SchurkenRP", "deDE", include_sources=True)
        by_id = {(p.key,p.context): p.entries for p in result.source_pools}
        self.assertEqual(by_id[("GARROTE", "ziel")], ("%s, leise!",))
        self.assertEqual(by_id[("GARROTE", "gruppe")], ("Still.",))
        self.assertEqual(by_id[("AMBIENT_DEFAULT", "direkt")], ("Schweigen.",))
        self.assertIn("Takt", by_id[("MUSIC_GARROTE", "direkt")])
        self.assertNotIn(("GUESS", "gruppe"), by_id)


try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_comparison_dialog import ComparisonDialog


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class ComparisonDialogTests(Fixture, unittest.TestCase):
    def test_partial_inventory_stays_read_only_even_for_complete_pool(self):
        app = QApplication.instance() or QApplication([])
        raw = SAVED.replace(b'"Eigener Pool"', b'"Eigener Pool", 123')
        self.path.write_bytes(raw)
        dialog = ComparisonDialog(self.char, ADDON, raw)
        try:
            dialog.select_identity(("AGREE", "gruppe"))
            self.assertEqual(dialog.personal.toPlainText(), "Ja\nMeine Meinung")
            dialog.standard.item(1).setSelected(True)
            self.assertFalse(dialog.comparison.personal_complete)
            self.assertFalse(dialog.append_button.isEnabled())
            with patch("character_comparison_dialog.PoolReviewDialog") as review, \
                 patch("character_comparison_dialog.apply_edit") as apply:
                dialog.append_selected()
                review.assert_not_called()
                apply.assert_not_called()
            self.assertEqual(self.path.read_bytes(), raw)

            self.path.write_bytes(SAVED)
            dialog.reload()
            dialog.standard.item(1).setSelected(True)
            self.assertTrue(dialog.append_button.isEnabled())
            self.path.write_bytes(raw)
            dialog.reload()
            dialog.standard.item(1).setSelected(True)
            self.assertFalse(dialog.append_button.isEnabled())
        finally:
            dialog.close()
            app.processEvents()

    def test_preview_cancel_and_confirmed_append(self):
        app = QApplication.instance() or QApplication([])
        dialog = ComparisonDialog(self.char, ADDON, SAVED)
        try:
            dialog.select_identity(("AGREE", "gruppe"))
            self.assertEqual(dialog.standard.count(), 3)
            self.assertEqual(dialog.personal.toPlainText(), "Ja\nMeine Meinung")
            self.assertFalse(dialog.append_button.isEnabled())
            dialog.standard.item(1).setSelected(True)
            self.assertTrue(dialog.append_button.isEnabled())
            with patch("character_comparison_dialog.PoolReviewDialog") as review:
                review.return_value.exec.return_value = 0
                dialog.append_selected()
            self.assertEqual(self.path.read_bytes(), SAVED)
            with patch("character_comparison_dialog.PoolReviewDialog") as review, \
                 patch("character_text_edit.assert_wow_closed"), \
                 patch("character_comparison_dialog.QMessageBox.information"):
                review.return_value.exec.return_value = 1
                review.return_value.closed.isChecked.return_value = True
                dialog.append_selected()
            self.assertEqual(dialog.personal.toPlainText(), "Ja\nMeine Meinung\nGenau")
            self.assertEqual(self.other_path.read_bytes(), SAVED)
            dialog.locale.setCurrentText("enUS")
            dialog.select_identity(("AGREE", "gruppe"))
            self.assertEqual(dialog.standard.count(), 0)
            self.assertFalse(dialog.append_button.isEnabled())
            self.assertEqual(dialog.personal.toPlainText(), "Sure")
        finally:
            dialog.close()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
