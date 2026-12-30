"""U03 offscreen tests: evidenced scope, exact target identity and reviewed writes."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch

from character_texts import ADDONS, LEGACY, Character

try:
    from PySide6.QtWidgets import QApplication, QDialog
    from PySide6.QtCore import QSettings, Qt
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserRPTextWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.client = self.root / "WoW-Test"
        self.addons = self.client / "Interface" / "AddOns"
        (self.addons / "JaegerRP").mkdir(parents=True)
        (self.client / "Wow.exe").touch()
        self.first = Character(self.client, "A", "Realm1", "Test")
        self.second = Character(self.client, "B", "Realm2", "Test")
        for char in (self.first, self.second):
            char.saved_variables.mkdir(parents=True)
        self.path = self.first.saved_variables / "JaegerRP.lua"
        self.original = (b'JaegerRP_CharacterDB = { personalTexts = {HUNTERS_MARK = {"Legacy"}}, '
                         b'personalTextsByLocale = {deDE = {HUNTERS_MARK = {"Alt %s"}, '
                         b'AMBIENT_PET = {"Futterzeit"}}, frFR = {HUNTERS_MARK = {"Salut"}}}}')
        self.path.write_bytes(self.original)
        (self.first.saved_variables / "HexerRP.lua").write_bytes(b"HexerRP_CharacterDB = {}")
        (self.second.saved_variables / "PaladinRP.lua").write_bytes(b"PaladinRP_CharacterDB = {}")
        self.saved = {p: p.read_bytes() for p in self.client.rglob("*.lua")}

    def panel(self, *, user=True):
        from character_texts_dialog import CharacterTextsPanel
        panel = CharacterTextsPanel(self.client, user_mode=user)
        self.addCleanup(panel.close)
        return panel

    @staticmethod
    def addons_in(panel):
        return tuple(panel.addon.itemText(i) for i in range(panel.addon.count()))

    def test_explicit_character_and_local_addons_with_archive_visible(self):
        panel = self.panel()
        self.assertEqual(panel.character.currentIndex(), -1)
        self.assertEqual(panel.addon.count(), 0)
        self.assertFalse(panel.add_button.isEnabled())
        panel.character.setCurrentIndex(0)
        self.assertEqual(self.addons_in(panel), ("JaegerRP", "HexerRP"))
        self.assertEqual(panel.addon.currentText(), "JaegerRP")
        self.assertIn("kein Live-Ladestatus", panel.addon_hint.text())
        panel.addon.setCurrentText("HexerRP")
        self.assertIn("Kein lokaler AddOn", panel.addon_hint.text())
        self.assertIn("Charakterdatei lokal vorhanden", panel.addon_hint.text())
        panel.character.setCurrentIndex(1)
        self.assertEqual(self.addons_in(panel), ("JaegerRP", "PaladinRP"))
        self.assertEqual(panel.addon.currentIndex(), -1)
        self.assertFalse(panel.add_button.isEnabled())
        self.assertFalse(panel.generate_button.isEnabled())
        self.assertFalse(panel.quality_button.isEnabled())
        self.assertTrue(panel.character_inventory_button.isEnabled())
        panel.show_all_addons.setChecked(True)
        self.assertEqual(self.addons_in(panel), ADDONS)
        self.assertEqual(panel.addon.currentIndex(), -1)
        panel.addon.setCurrentText("HexerRP")
        self.assertIn("nicht automatisch an", panel.status.text())
        self.assertFalse(panel.add_button.isEnabled())
        self.assertFalse((self.second.saved_variables / "HexerRP.lua").exists())
        panel.show_all_addons.setChecked(False)
        self.assertEqual(panel.addon.currentIndex(), -1)
        self.assertEqual(self.saved, {p: p.read_bytes() for p in self.client.rglob("*.lua")})

    def test_language_area_search_and_legacy_guard(self):
        panel = self.panel()
        panel.character.setCurrentIndex(0)
        self.assertIn("3 lokalisierte Pools", panel.pool_summary.text())
        self.assertIn("1 sprachunabhängige Alt-Pools", panel.pool_summary.text())
        panel.locale.setCurrentIndex(panel.locale.findData("deDE"))
        self.assertEqual(panel.locale.currentText(), "Deutsch (deDE)")
        panel.search.setText("hunters mark")
        self.assertEqual(panel.table.rowCount(), 1)
        self.assertEqual(panel.table.item(0, 2).text(), "HUNTERS MARK")
        self.assertEqual(panel.table.item(0, 2).toolTip(), "HUNTERS_MARK")
        self.assertEqual(panel.table.item(0, 2).data(Qt.UserRole), "HUNTERS_MARK")
        panel.table.selectRow(0)
        self.assertTrue(panel.edit_button.isEnabled())
        self.assertIn("HUNTERS_MARK · deDE · direkt", panel.selection_hint.text())
        self.assertEqual(panel.preview.toPlainText(), "Alt %s")
        panel.locale.setCurrentIndex(panel.locale.findData(LEGACY))
        self.assertEqual(panel.table.rowCount(), 1)
        panel.table.selectRow(0)
        self.assertFalse(panel.edit_button.isEnabled())
        self.assertFalse(panel.delete_button.isEnabled())
        self.assertIn("nur lesbar", panel.selection_hint.text())
        panel.locale.setCurrentIndex(0)
        panel.search.clear()
        panel.kind.setCurrentIndex(panel.kind.findData("ambient"))
        self.assertEqual(panel.table.rowCount(), 1)
        self.assertIn("Umgebungstexte", panel.kind.currentText())
        self.assertIn("AMBIENT_PET", panel.table.item(0, 2).toolTip())
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_removed_character_remains_unselected_across_reloads(self):
        panel = self.panel()
        panel.character.setCurrentIndex(0)
        shutil.rmtree(self.first.saved_variables.parent)
        for _ in range(2):
            panel.reload()
            self.assertEqual(panel.character.currentIndex(), -1)
            self.assertEqual(panel.addon.count(), 0)
            self.assertFalse(panel.edit_button.isEnabled())

    def test_user_expert_use_same_widgets_and_secondary_actions(self):
        from main import Studio
        from view_mode import USER, EXPERT
        settings = QSettings(str(self.root / "ui.ini"), QSettings.IniFormat)
        with patch("app_update_dialog.startup_check_supported", return_value=False):
            studio = Studio(ui_settings=settings)
        self.addCleanup(studio.close)
        studio.set_view_mode(USER)
        studio.open_personal_texts()
        page = studio.personal_workspace
        self.assertTrue(page.open_client(self.client))
        panel = page.panel
        panel.character.setCurrentIndex(0)
        panel.locale.setCurrentIndex(panel.locale.findData("deDE"))
        selector, table = panel.character, panel.table
        self.assertFalse(panel.more_button.isHidden())
        self.assertTrue(panel.generate_button.isHidden())
        panel._sync_more_menu()
        action = next(a for a, b in panel._secondary_actions if b is panel.generate_button)
        self.assertTrue(action.isEnabled())
        with patch("character_texts_dialog.GenerationDialog") as generator:
            action.trigger()
            generator.assert_called_once_with(self.first, "JaegerRP", panel)
        studio.set_view_mode(EXPERT)
        studio.open_personal_texts()
        self.assertIs(page.panel, panel)
        self.assertIs(panel.character, selector)
        self.assertIs(panel.table, table)
        self.assertEqual(panel.character.currentIndex(), 0)
        self.assertEqual(panel.addon.currentText(), "JaegerRP")
        self.assertEqual(self.addons_in(panel), ADDONS)
        self.assertEqual(panel.locale.currentText(), "deDE")
        self.assertTrue(panel.more_button.isHidden())
        self.assertFalse(panel.generate_button.isHidden())
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_user_edit_uses_exact_existing_review_backup_and_scope(self):
        from character_text_edit_dialog import PoolEditDialog, PoolReviewDialog
        panel = self.panel()
        panel.character.setCurrentIndex(0)
        panel.locale.setCurrentIndex(panel.locale.findData("deDE"))
        panel.search.setText("hunters mark")
        panel.table.selectRow(0)

        def accept_editor(editor):
            self.assertEqual(editor.selected_key(), "HUNTERS_MARK")
            self.assertEqual(editor.locale.currentText(), "deDE")
            self.assertEqual(editor.context.currentText(), "direkt")
            editor.entries.setPlainText("Neu %s")
            return QDialog.Accepted

        with patch.object(PoolEditDialog, "exec", accept_editor), \
                patch.object(PoolReviewDialog, "exec", return_value=QDialog.Rejected):
            panel.edit_button.click()
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertFalse(list(self.first.saved_variables.glob("*.bak")))

        def accept_review(review):
            self.assertFalse(review.save.isEnabled())
            review.closed.setChecked(True)
            return QDialog.Accepted

        with patch.object(PoolEditDialog, "exec", accept_editor), \
                patch.object(PoolReviewDialog, "exec", accept_review), \
                patch("character_text_edit.assert_wow_closed"), \
                patch("character_texts_dialog.QMessageBox.information"):
            panel.edit_button.click()
        self.assertIn(b"Neu %s", self.path.read_bytes())
        self.assertIn(b"Legacy", self.path.read_bytes())
        backup, = self.first.saved_variables.glob("*.bak")
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertEqual((self.second.saved_variables / "PaladinRP.lua").read_bytes(),
                         self.saved[self.second.saved_variables / "PaladinRP.lua"])

    def test_priority_remains_reviewed_and_independent_of_text_content(self):
        from character_text_edit_dialog import PoolReviewDialog
        from character_text_priority import read_priority
        (self.addons / "JaegerRP" / "JaegerRP.toc").write_text("## Version: 0.7.6\n", encoding="utf-8")
        panel = self.panel()
        panel.character.setCurrentIndex(0)
        self.assertIn("100 %", panel.priority_label.text())
        self.assertIn("0 % Standard", panel.priority_label.text())
        self.assertTrue(panel.priority_button.isEnabled())
        with patch("character_texts_dialog.QInputDialog.getInt", return_value=(40, True)), \
                patch.object(PoolReviewDialog, "exec", return_value=QDialog.Rejected):
            panel.priority_button.click()
        self.assertEqual(self.path.read_bytes(), self.original)
        def approve(review):
            self.assertFalse(review.save.isEnabled())
            review.closed.setChecked(True)
            return QDialog.Accepted
        with patch("character_texts_dialog.QInputDialog.getInt", return_value=(40, True)), \
                patch.object(PoolReviewDialog, "exec", approve), \
                patch("character_text_edit.assert_wow_closed"), \
                patch("character_texts_dialog.QMessageBox.information"):
            panel.priority_button.click()
        self.assertEqual(read_priority(self.path.read_bytes(), "JaegerRP").value, 40)
        self.assertEqual(panel.table.rowCount(), 4)
        backup, = self.first.saved_variables.glob("*.bak")
        self.assertEqual(backup.read_bytes(), self.original)


if __name__ == "__main__":
    unittest.main()
