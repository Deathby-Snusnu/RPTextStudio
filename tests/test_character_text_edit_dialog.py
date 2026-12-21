"""Offscreen confirmation and save-flow tests for localized personal text editing."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_texts_dialog import CharacterTextsDialog
    from character_text_edit_dialog import PoolEditDialog, PoolReviewDialog
    from character_text_edit import prepare_edit


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class PersonalEditDialogTests(unittest.TestCase):
    def test_editor_kind_and_manual_music_key(self):
        app = QApplication.instance() or QApplication([])
        dlg = PoolEditDialog(addon="JaegerRP", keys=("HUNTERS_MARK", "MUSIC_CUSTOM"),
                             registry_keys=("HUNTERS_MARK",), default_kind="ambient")
        try:
            self.assertFalse(dlg.key.isEditable())
            self.assertEqual(dlg.selected_key(), "AMBIENT_DEFAULT")
            self.assertGreaterEqual(dlg.key.findText("AMBIENT_PET"), 0)
            self.assertEqual(dlg.key.findText("AMBIENT_PRAYER"), -1)
            dlg.kind.setCurrentIndex(dlg.kind.findData("music"))
            self.assertTrue(dlg.key.isEditable())
            self.assertGreaterEqual(dlg.key.findText("MUSIC_HUNTERS_MARK"), 0)
            self.assertEqual(dlg.selected_key(), "")
            dlg.key.setEditText("HUNTERS_MARK")
            self.assertEqual(dlg.selected_key(), "MUSIC_HUNTERS_MARK")
            dlg.entries.setPlainText("Ziel %s")
            with patch("character_text_edit_dialog.QMessageBox.warning") as warning:
                dlg.accept()
                warning.assert_called_once()
            self.assertEqual(dlg.result(), QDialog.Rejected)
            dlg.entries.setPlainText("Ein eigener Refrain")
            dlg.accept()
            self.assertEqual(dlg.result(), QDialog.Accepted)
        finally:
            dlg.close()
            app.processEvents()
        basic = PoolEditDialog(addon="RPChatMod")
        try:
            self.assertEqual(basic.kind.count(), 1)
        finally:
            basic.close()

    def test_existing_special_pool_key_stays_fixed(self):
        from character_texts import PersonalPool
        app = QApplication.instance() or QApplication([])
        pool = PersonalPool("frFR", "AMBIENT_OLD", "direkt", ("Texte.",))
        dlg = PoolEditDialog(addon="JaegerRP", pool=pool)
        try:
            self.assertEqual(dlg.selected_key(), "AMBIENT_OLD")
            self.assertFalse(dlg.key.isEnabled())
            self.assertFalse(dlg.kind.isEnabled())
            self.assertEqual(dlg.kind.currentData(), "ambient")
        finally:
            dlg.close()
            app.processEvents()

    def test_priority_preview_cancel_and_confirm(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "WTF" / "Account" / "A" / "Realm" / "Test" / "SavedVariables"
            folder.mkdir(parents=True)
            path = folder / "RPChatMod.lua"
            original = b'RPChatMod_CharacterDB = { personalTextsByLocale = {deDE = {WAVE = {"Hallo"}}}, textChance = 30 }'
            path.write_bytes(original)
            toc = root / "Interface" / "AddOns" / "RPChatMod" / "RPChatMod.toc"
            toc.parent.mkdir(parents=True)
            toc.write_text("## Version: 0.7.9\n", encoding="utf-8")
            dlg = CharacterTextsDialog(root)
            try:
                self.assertTrue(dlg.priority_button.isEnabled())
                with patch("character_texts_dialog.QInputDialog.getInt", return_value=(40, False)):
                    dlg.priority_button.click()
                with patch("character_texts_dialog.QInputDialog.getInt", return_value=(40, True)), \
                     patch.object(PoolReviewDialog, "exec", return_value=QDialog.Rejected):
                    dlg.priority_button.click()
                self.assertEqual(path.read_bytes(), original)
                self.assertFalse(list(folder.glob("*.bak")))

                def accept_review(review):
                    self.assertFalse(review.save.isEnabled())
                    review.closed.setChecked(True)
                    self.assertTrue(review.save.isEnabled())
                    return QDialog.Accepted

                with patch("character_texts_dialog.QInputDialog.getInt", return_value=(40, True)), \
                     patch.object(PoolReviewDialog, "exec", accept_review), \
                     patch("character_text_edit.assert_wow_closed"), \
                     patch("character_texts_dialog.QMessageBox.information"):
                    dlg.priority_button.click()
                self.assertEqual(path.read_bytes().replace(b' ["personalTextChance"] = 40, ', b'', 1), original)
                backup, = folder.glob("*.bak")
                self.assertEqual(backup.read_bytes(), original)
                self.assertIn("40 %", dlg.priority_label.text())
                self.assertEqual(dlg.table.rowCount(), 1)
            finally:
                dlg.close()
                app.processEvents()

    def test_inventory_edit_preview_cancel_and_confirm(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "WTF" / "Account" / "A" / "Realm" / "Biergar" / "SavedVariables"
            folder.mkdir(parents=True)
            path = folder / "JaegerRP.lua"
            original = (b'JaegerRP_CharacterDB = { personalTexts = {HUNTERS_MARK = {"Legacy"}}, '
                        b'personalTextsByLocale = {deDE = {HUNTERS_MARK = {"Alt %s"}}}}')
            path.write_bytes(original)
            dlg = CharacterTextsDialog(root)
            try:
                dlg.addon.setCurrentText("JaegerRP")
                dlg.locale.setCurrentIndex(dlg.locale.findData("sprachunabhängig"))
                dlg.table.selectRow(0)
                self.assertFalse(dlg.edit_button.isEnabled())
                self.assertFalse(dlg.delete_button.isEnabled())
                dlg.locale.setCurrentIndex(dlg.locale.findData("deDE"))
                dlg.table.selectRow(0)
                self.assertTrue(dlg.edit_button.isEnabled())
                self.assertTrue(dlg.delete_button.isEnabled())
                plan = prepare_edit(dlg.characters[0], "JaegerRP", "deDE", "HUNTERS_MARK",
                                    "direkt", original, ("Neu %s",))
                review = PoolReviewDialog(plan)
                self.assertFalse(review.save.isEnabled())
                review.closed.setChecked(True)
                self.assertTrue(review.save.isEnabled())
                review.close()

                def accept_editor(editor):
                    editor.entries.setPlainText("Neu %s")
                    return QDialog.Accepted

                with patch.object(PoolEditDialog, "exec", accept_editor), \
                     patch.object(PoolReviewDialog, "exec", return_value=QDialog.Rejected):
                    dlg.edit_button.click()
                self.assertEqual(path.read_bytes(), original)
                self.assertFalse(list(folder.glob("*.bak")))

                def accept_review(review):
                    review.closed.setChecked(True)
                    return QDialog.Accepted

                with patch.object(PoolEditDialog, "exec", accept_editor), \
                     patch.object(PoolReviewDialog, "exec", accept_review), \
                     patch("character_text_edit.assert_wow_closed"), \
                     patch("character_texts_dialog.QMessageBox.information"):
                    dlg.edit_button.click()
                self.assertIn(b"Neu %s", path.read_bytes())
                backup, = folder.glob("*.bak")
                self.assertEqual(backup.read_bytes(), original)
                self.assertEqual(dlg.table.rowCount(), 1)
                dlg.table.selectRow(0)
                self.assertEqual(dlg.preview.toPlainText(), "Neu %s")
            finally:
                dlg.close()
                app.processEvents()


if __name__ == "__main__":
    unittest.main()
