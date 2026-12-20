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
