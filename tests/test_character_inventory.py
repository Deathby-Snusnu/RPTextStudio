"""Cross-AddOn, character-scoped evidence and exact navigation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from character_inventory import (
    build_inventory, PRESENT, PERSONAL_ONLY, MISSING, NO_FILE, UNKNOWN, PARTIAL, OLD,
)
from character_texts import Character, LEGACY, PersonalPool, read_personal_bytes
from character_pool_kinds import pool_kind, AMBIENT, MUSIC

CHAT = "RPChatMod"
ROGUE = "SchurkenRP"
SAVED = b'''RPChatMod_CharacterDB = {
 personalTexts = { AGREE = {gruppe={"Legacy"}} },
 personalTextsByLocale = {
  deDE = {AGREE={gruppe={"Eigene Meinung"}}, CUSTOM={gruppe={"Nur eigener Text"}}},
  enUS = {AGREE={gruppe={"Sure"}}}
 }
}'''


class Fixture:
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.char = Character(self.root, "Account", "Realm", "SameName")
        self.other = Character(self.root, "OtherAccount", "Realm", "SameName")
        for char in (self.char, self.other):
            char.saved_variables.mkdir(parents=True)
        self.path = self.char.saved_variables / (CHAT + ".lua")
        self.other_path = self.other.saved_variables / (CHAT + ".lua")
        self.path.write_bytes(SAVED)
        self.other_path.write_bytes(SAVED.replace(b"Eigene Meinung", b"Anderer Charakter"))
        self.source = self.write_source(CHAT, "locales/deDE/General.lua",
            'addon.localeData.deDE.generalTexts={AGREE={gruppe={"Ja"},ziel={"%s, ja!"}},THANK={gruppe={"Danke"}}}')
        self.write_source(CHAT, "locales/enUS/General.lua",
            'addon.localeData.enUS.generalTexts={AGREE={gruppe={"Yes"}}}')
        self.write_source(CHAT, "core/SpellRegistry.lua", 'add("ROGUE","GARROTE",{703})')
        self.write_source(ROGUE, "locales/deDE/Texts.lua",
            'addon.localeData.deDE.texts={GARROTE={gruppe={"Still."}},GUESS={gruppe={"Guess"}}}')
        self.write_source(ROGUE, "locales/deDE/Ambient.lua",
            'addon.localeData.deDE.ambient={NEUTRAL={"Schweigen."}}')
        self.write_source(ROGUE, "music/MusicRP.lua", """local _, addon = ...
addon.musicRP = {deDE={}, enUS={}, frFR={}}
addon.musicRPReferences = {GARROTE={artist="A",song="B"}}
addon.musicRP.deDE.GARROTE = {gruppe={"Takt"},ziel={"Rhythmus!"}}
function addon.ChooseMusicText(key)
    return nil
end
""")
        self.rogue_path = self.char.saved_variables / (ROGUE + ".lua")
        self.rogue_path.write_bytes(b"SchurkenRP_CharacterDB = {}")

    def write_source(self, addon, relative, content):
        path = self.root / "Interface" / "AddOns" / addon / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def rows(self):
        return {r.identity: r for r in build_inventory(self.char).rows}


class InventoryTests(Fixture, unittest.TestCase):
    def test_exact_language_context_character_and_known_addons(self):
        result = build_inventory(self.char)
        rows = {r.identity: r for r in result.rows}
        self.assertEqual({a.addon for a in result.addons}, {CHAT, ROGUE})
        agree = rows[CHAT, "deDE", "AGREE", "gruppe"]
        self.assertEqual((agree.status, agree.standard_count, agree.personal_count), (PRESENT, "1", "1"))
        self.assertEqual(agree.personal.entries, ("Eigene Meinung",))
        self.assertEqual(rows[CHAT, "deDE", "AGREE", "ziel"].status, MISSING)
        self.assertEqual(rows[CHAT, "enUS", "AGREE", "gruppe"].status, PRESENT)
        self.assertEqual(rows[CHAT, "deDE", "CUSTOM", "gruppe"].status, PERSONAL_ONLY)
        self.assertEqual(rows[CHAT, LEGACY, "AGREE", "gruppe"].status, OLD)
        self.assertNotIn((ROGUE, "deDE", "GUESS", "gruppe"), rows)
        self.assertEqual(rows[ROGUE, "deDE", "GARROTE", "gruppe"].status, MISSING)
        for key, kind in (("AMBIENT_DEFAULT", AMBIENT), ("MUSIC_GARROTE", MUSIC)):
            row = rows[ROGUE, "deDE", key, "direkt"]
            self.assertEqual(row.status, MISSING)
            self.assertEqual(pool_kind(row.addon, row.key), kind)
        self.assertEqual(self.path.read_bytes(), SAVED)
        self.assertIn(b"Anderer Charakter", self.other_path.read_bytes())
        self.assertEqual(self.rogue_path.read_bytes(), b"SchurkenRP_CharacterDB = {}")

    def test_no_saved_file_and_old_uninstalled_addon(self):
        self.rogue_path.unlink()
        (self.char.saved_variables / "JaegerRP.lua").write_bytes(
            b'JaegerRP_CharacterDB={personalTextsByLocale={deDE={HUNTERS_MARK={gruppe={"Alt"}}}}}')
        rows = self.rows()
        self.assertEqual(rows[ROGUE, "deDE", "GARROTE", "gruppe"].status, NO_FILE)
        self.assertEqual(rows["JaegerRP", "deDE", "HUNTERS_MARK", "gruppe"].status, PERSONAL_ONLY)
        self.assertFalse(self.rogue_path.exists())

    def test_malformed_and_partial_are_not_missing(self):
        self.path.write_bytes(b"not literal")
        rows = self.rows()
        self.assertEqual(rows[CHAT, "deDE", "THANK", "gruppe"].status, UNKNOWN)
        self.assertEqual(rows[CHAT, "deDE", "THANK", "gruppe"].personal_count, "?")
        self.path.write_bytes(SAVED.replace(b'"Eigene Meinung"', b'"Eigene Meinung",123'))
        rows = self.rows()
        self.assertEqual(rows[CHAT, "deDE", "AGREE", "gruppe"].status, PARTIAL)
        self.assertEqual(rows[CHAT, "deDE", "AGREE", "gruppe"].personal_count, "≥ 1")
        self.assertEqual(rows[CHAT, "deDE", "THANK", "gruppe"].status, UNKNOWN)

    def test_changed_during_scan_is_not_missing(self):
        def read(character, addon):
            value = read_personal_bytes(character, addon)
            if addon == CHAT and value == SAVED:
                self.path.write_bytes(SAVED + b"\n-- changed")
            return value
        with patch("character_inventory.read_personal_bytes", side_effect=read):
            rows = self.rows()
        self.assertEqual(rows[CHAT, "deDE", "THANK", "gruppe"].status, UNKNOWN)
        self.assertIsNone(rows[CHAT, "deDE", "AGREE", "gruppe"].personal)

    def test_unavailable_or_ambiguous_source_not_reported_missing(self):
        self.source.write_text(self.source.read_text(encoding="utf-8") * 2, encoding="utf-8")
        rows = self.rows()
        self.assertEqual(rows[CHAT, "deDE", "AGREE", "gruppe"].status, PERSONAL_ONLY)
        self.assertNotIn((CHAT, "deDE", "THANK", "gruppe"), rows)

    def test_linked_source_or_saved_data_not_read(self):
        other = self.root / "outside.lua"
        other.write_bytes(b"secret")
        self.path.unlink()
        try:
            self.path.symlink_to(other)
        except OSError:
            self.skipTest("Symlinks not available")
        rows = self.rows()
        self.assertEqual(rows[CHAT, "deDE", "THANK", "gruppe"].status, UNKNOWN)
        self.source.unlink()
        self.source.symlink_to(other)
        self.assertFalse(any(row.addon == CHAT and row.locale == "deDE" for row in self.rows().values()))
        self.assertEqual(other.read_bytes(), b"secret")


try:
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_inventory_dialog import CharacterInventoryDialog
    from character_texts_dialog import CharacterTextsDialog
    from character_generation_dialog import GenerationDialog
    from character_generation import GenerationError
    from character_profiles import CharacterProfile, load_profile, save_profile


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class InventoryDialogTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self):
        dialog = CharacterInventoryDialog(self.char)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def select(self, dlg, identity):
        index = next(i for i, row in enumerate(dlg.visible) if row.identity == identity)
        dlg.table.selectRow(index)

    def test_filters_and_exact_navigation(self):
        dlg = self.dialog()
        dlg.addon.setCurrentIndex(dlg.addon.findData(ROGUE))
        dlg.locale.setCurrentIndex(dlg.locale.findData("deDE"))
        dlg.kind.setCurrentIndex(dlg.kind.findData(AMBIENT))
        self.assertEqual(len(dlg.visible), 1)
        self.select(dlg, (ROGUE, "deDE", "AMBIENT_DEFAULT", "direkt"))
        self.assertTrue(dlg.edit_button.isEnabled())
        with patch("character_inventory_dialog.ComparisonDialog") as comparison:
            dlg.open_comparison()
            args, kwargs = comparison.call_args
            self.assertEqual(args[:2], (self.char, ROGUE))
            self.assertEqual(kwargs["selected_pool"], PersonalPool("deDE", "AMBIENT_DEFAULT", "direkt", ()))
        self.select(dlg, (ROGUE, "deDE", "AMBIENT_DEFAULT", "direkt"))
        with patch("character_inventory_dialog.GenerationDialog") as generate:
            dlg.open_generator()
            self.assertEqual(generate.call_args.kwargs["selected_pool"].key, "AMBIENT_DEFAULT")

    def test_manual_edit_uses_exact_missing_identity_and_review(self):
        dlg = self.dialog()
        self.select(dlg, (CHAT, "deDE", "THANK", "gruppe"))
        with patch("character_inventory_dialog.PoolEditDialog") as editor, \
             patch("character_inventory_dialog.PoolReviewDialog") as review, \
             patch("character_inventory_dialog.apply_edit") as apply:
            editor.return_value.exec.return_value = QDialog.Accepted
            editor.return_value.entries.toPlainText.return_value = "Mein Dank."
            review.return_value.exec.return_value = QDialog.Rejected
            dlg.open_editor()
            plan = review.call_args.args[0]
            self.assertEqual((plan.locale, plan.key, plan.context, plan.before, plan.after),
                             ("deDE", "THANK", "gruppe", (), ("Mein Dank.",)))
            apply.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SAVED)

    def test_stale_and_unreadable_never_enter_manual_edit(self):
        dlg = self.dialog()
        self.select(dlg, (CHAT, "deDE", "THANK", "gruppe"))
        self.path.write_bytes(SAVED.replace(b'CUSTOM=', b'THANK='))
        with patch("character_inventory_dialog.PoolEditDialog") as editor, patch.object(dlg, "_warn") as warn:
            dlg.open_editor()
            editor.assert_not_called()
            warn.assert_called_once()
        self.path.write_bytes(b"invalid")
        dlg.reload()
        self.select(dlg, (CHAT, "deDE", "THANK", "gruppe"))
        self.assertFalse(dlg.edit_button.isEnabled())
        self.assertFalse(dlg.compare_button.isEnabled())
        self.assertTrue(dlg.generate_button.isEnabled())

    def test_shared_panel_inventory_works_with_absent_current_file(self):
        self.path.unlink()
        dlg = CharacterTextsDialog(self.root)
        self.addCleanup(dlg.deleteLater)
        dlg.character.setCurrentIndex(dlg.characters.index(self.char))
        dlg.addon.setCurrentText(CHAT)
        self.assertIsNone(dlg.snapshot)
        self.assertTrue(dlg.character_inventory_button.isEnabled())
        with patch("character_texts_dialog.CharacterInventoryDialog") as inventory:
            dlg.open_character_inventory()
            self.assertEqual(inventory.call_args.args[0], self.char)

    def test_generation_preselects_exact_identity_or_rejects(self):
        directory = self.root / "profiles"
        save_profile(self.char, CharacterProfile("Test"), load_profile(self.char, directory), directory)
        selected = PersonalPool("enUS", "AGREE", "gruppe", ())
        dlg = GenerationDialog(self.char, CHAT, profile_directory=directory, selected_pool=selected)
        self.addCleanup(dlg.deleteLater)
        self.assertEqual(dlg.pool.currentData().identity, ("enUS", "AGREE", "gruppe"))
        with self.assertRaises(GenerationError):
            GenerationDialog(self.char, CHAT, profile_directory=directory,
                             selected_pool=PersonalPool("enUS", "THANK", "gruppe", ()))


if __name__ == "__main__":
    unittest.main()
