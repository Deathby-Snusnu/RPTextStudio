"""U07: shared target, guarded package/collection routes and exact backup restore."""
import shutil
import unittest
from unittest.mock import patch

from character_text_transfer import parse_bundle
from test_character_comparison import ADDON, SAVED, Fixture

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserBackupTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.app = QApplication.instance() or QApplication([])
        (self.root / "Wow.exe").touch()
        mock = patch("app_update_dialog.startup_check_supported", return_value=False)
        mock.start()
        self.addCleanup(mock.stop)

    def backup(self, suffix="old", *, source=None, character=None):
        character = character or self.char
        path = character.saved_variables / f"{ADDON}.lua.rptextstudio.{suffix}.bak"
        path.write_bytes(source if source is not None else SAVED)
        return path

    def panel(self):
        from main import Studio
        from view_mode import USER
        studio = Studio(ui_settings=QSettings(str(self.root / "ui.ini"), QSettings.IniFormat))
        studio.set_view_mode(USER)
        self.addCleanup(studio.close)
        studio.user_home.backup_button.click()
        self.assertTrue(studio.user_navigation.backup.isChecked())
        self.assertEqual(studio.personal_workspace.section, "backup")
        self.assertTrue(studio.personal_workspace.open_client(self.root))
        panel = studio.personal_workspace.panel
        return studio, panel, panel.backup_page

    def choose(self, panel):
        panel.character.setCurrentIndex(panel.characters.index(self.char))
        self.assertEqual(panel.addon.currentText(), ADDON)

    def test_shared_navigation_no_automatic_target_or_backup(self):
        from view_mode import EXPERT
        own = self.backup()
        self.backup("other", character=self.other)
        studio, panel, page = self.panel()
        self.assertEqual(panel.character.currentIndex(), -1)
        self.assertFalse(page.package_export.isEnabled())
        self.assertFalse(page.restore.isEnabled())
        self.choose(panel)
        self.assertTrue(page.package_export.isEnabled())
        self.assertTrue(page.collection_export.isEnabled())
        self.assertEqual([x.name for x in page.entries], [own.name])
        self.assertFalse(page.restore.isEnabled())
        page.table.selectRow(0)
        self.assertTrue(page.restore.isEnabled())
        selector, addon = panel.character, panel.addon
        studio.user_navigation.personal.click()
        studio.user_navigation.backup.click()
        self.assertIs(panel.character, selector)
        self.assertIs(panel.addon, addon)
        self.assertIs(panel.sections.currentWidget(), page)
        self.assertFalse(page.restore.isEnabled())
        studio.set_view_mode(EXPERT)
        studio.open_personal_texts()
        self.assertIs(panel.sections.currentWidget(), panel.texts_page)
        self.assertEqual(self.path.read_bytes(), SAVED)
        self.assertEqual(self.other_path.read_bytes(), SAVED)

    def test_package_entries_use_existing_dialog_without_addon_file(self):
        self.path.unlink()
        _, panel, page = self.panel()
        self.choose(panel)
        self.assertTrue(page.package_export.isEnabled())
        self.assertTrue(page.package_import.isEnabled())
        self.assertFalse(page.collection_import.isEnabled())
        self.assertFalse(page.restore.isEnabled())
        with patch("character_texts_dialog.CharacterPackageDialog") as dialog:
            dlg = dialog.return_value
            page.package_export.click()
            dialog.assert_called_once_with(self.char, panel)
            dlg.scan.assert_called_once()
            dlg.exec.assert_called_once()
            dlg.reset_mock()
            dlg.open_package.return_value = False
            page.package_import.click()
            dlg.open_package.assert_called_once()
            dlg.exec.assert_not_called()
            dlg.reset_mock()
            dlg.open_package.return_value = True
            page.package_import.click()
            dlg.exec.assert_called_once()
        self.assertFalse(self.path.exists())
        self.assertEqual(self.other_path.read_bytes(), SAVED)

    def test_collection_export_and_cancel_import(self):
        _, panel, page = self.panel()
        self.choose(panel)
        destination = self.root / "collection.json"
        with patch("character_texts_dialog.QFileDialog.getSaveFileName", return_value=(str(destination), "")), \
                patch("character_texts_dialog.QMessageBox.information"):
            page.collection_export.click()
        self.assertEqual(parse_bundle(destination.read_bytes()).addon, ADDON)
        with patch("character_texts_dialog.QFileDialog.getOpenFileName", return_value=("", "")), \
                patch("character_texts_dialog.PoolReviewDialog") as review:
            page.collection_import.click()
            review.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SAVED)
        self.assertFalse(list(self.char.saved_variables.glob("*.bak")))

    def test_selected_restore_reuses_review_cancel_then_apply(self):
        old = SAVED.replace(b"Mein Ziel %s", b"Alter Text %s").replace(b"personalTextChance = 40", b"personalTextChance = 5")
        backup = self.backup(source=old)
        self.backup("other", character=self.other)
        _, panel, page = self.panel()
        self.choose(panel)
        page.table.selectRow(0)
        from character_text_edit_dialog import PoolReviewDialog
        with patch.object(PoolReviewDialog, "exec", return_value=QDialog.Rejected), \
                patch("character_texts_dialog.QInputDialog.getItem") as picker:
            page.restore.click()
            picker.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SAVED)

        def accept(review):
            review.closed.setChecked(True)
            return QDialog.Accepted

        from character_text_transfer import prepare_restore
        with patch.object(PoolReviewDialog, "exec", accept), \
                patch("character_texts_dialog.prepare_restore", wraps=prepare_restore) as prepare, \
                patch("character_text_edit.assert_wow_closed"), \
                patch("character_texts_dialog.QMessageBox.information"):
            page.restore.click()
            prepare.assert_called_once_with(self.char, ADDON, SAVED, backup.name)
        self.assertIn(b"Alter Text %s", self.path.read_bytes())
        self.assertIn(b"personalTextChance = 40", self.path.read_bytes())
        self.assertEqual(self.other_path.read_bytes(), SAVED)
        self.assertEqual(backup.read_bytes(), old)
        self.assertEqual(len(page.entries), 2)
        self.assertFalse(page.restore.isEnabled())

    def test_changed_backup_and_removed_character_require_reselection(self):
        backup = self.backup()
        _, panel, page = self.panel()
        self.choose(panel)
        page.table.selectRow(0)
        backup.write_bytes(b"changed")
        with patch.object(panel, "restore_collection") as restore:
            page.restore.click()
            restore.assert_not_called()
            self.assertIn("geändert", page.notice.text())
            self.assertFalse(page.restore.isEnabled())
        self.assertEqual(self.path.read_bytes(), SAVED)
        shutil.rmtree(self.char.saved_variables.parent)
        with patch.object(panel, "open_package") as package:
            page.package_export.click()
            package.assert_not_called()
        self.assertEqual(panel.character.currentIndex(), -1)
        self.assertFalse(page.package_export.isEnabled())
        self.assertFalse(page.restore.isEnabled())
        self.assertEqual(page.table.rowCount(), 0)
        self.assertEqual(self.other_path.read_bytes(), SAVED)


if __name__ == "__main__":
    unittest.main()
