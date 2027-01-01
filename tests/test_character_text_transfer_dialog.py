"""Offscreen import/export/recovery flow and cancellation test."""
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
    from character_text_edit_dialog import PoolReviewDialog
    from character_text_transfer import export_bundle, parse_bundle, prepare_restore
    from character_texts import discover_characters


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class TransferDialogTests(unittest.TestCase):
    def test_restore_readable_comparison_and_technical_diff(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "WTF" / "Account" / "A" / "Realm" / "CharA" / "SavedVariables"
            folder.mkdir(parents=True)
            path = folder / "JaegerRP.lua"
            original = (b'JaegerRP_CharacterDB = { other = "latest", personalTextsByLocale = {deDE = {'
                        b'HUNTERS_MARK = {"Neu"}, PET_ATTACK = {"Weg"}, PET_FOLLOW = {"Bleibt"}}}}')
            backup = folder / "JaegerRP.lua.rptextstudio.prev.bak"
            backup_bytes = (b'JaegerRP_CharacterDB = { other = "old", personalTextsByLocale = {deDE = {'
                            b'HUNTERS_MARK = {"Alt"}, SERPENT_STING = {"Frueher"}, PET_FOLLOW = {"Bleibt"}}}}')
            path.write_bytes(original)
            backup.write_bytes(backup_bytes)
            character, = discover_characters(root)
            plan = prepare_restore(character, "JaegerRP", original, backup.name)
            review = PoolReviewDialog(plan)
            try:
                compare = review.transfer_comparison
                self.assertEqual(review.review_tabs.currentIndex(), 0)
                self.assertEqual(review.review_tabs.tabText(0), "Textvergleich")
                self.assertEqual(compare.table.rowCount(), 3)
                for row, change in enumerate(compare.changes):
                    with self.subTest(change=change.key):
                        compare.table.setCurrentCell(row, 0)
                        self.assertEqual(compare.table.item(row, 1).text(), change.key)
                        self.assertEqual(compare.table.item(row, 3).text(), change.status)
                        self.assertEqual(compare.before_text.toPlainText(), "\n".join(change.before or ()))
                        self.assertEqual(compare.after_text.toPlainText(), "\n".join(change.after or ()))
                        if change.before is None:
                            self.assertIn("kein Textpool", compare.before_label.text())
                        if change.after is None:
                            self.assertIn("kein Textpool", compare.after_label.text())
                self.assertTrue(compare.before_text.isReadOnly())
                self.assertTrue(compare.after_text.isReadOnly())
                review.review_tabs.setCurrentIndex(1)
                self.assertEqual(review.diff_view.toPlainText(), plan.diff())
                self.assertFalse(review.save.isEnabled())
                review.reject()
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(backup.read_bytes(), backup_bytes)
                self.assertEqual(list(folder.glob("*.bak")), [backup])
            finally:
                review.close()
                app.processEvents()

    def test_export_import_default_cancel_and_restore(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "WTF" / "Account" / "A" / "Realm" / "CharA" / "SavedVariables"
            folder.mkdir(parents=True)
            path = folder / "JaegerRP.lua"
            original = b'JaegerRP_CharacterDB = { other = "latest", personalTextsByLocale = {deDE = {HUNTERS_MARK = {"Alt"}}}}'
            path.write_bytes(original)
            target = root / "out.json"
            incoming = root / "incoming.json"
            incoming.write_bytes(export_bundle(
                b'JaegerRP_CharacterDB = { personalTextsByLocale = {deDE = {HUNTERS_MARK = {"Neu"}}, frFR = {HUNTERS_MARK = {"Salut"}}}}',
                "JaegerRP"))
            warnings = []
            self.enterContext(patch(
                "character_texts_dialog.QMessageBox.warning",
                side_effect=lambda _parent, _title, text: warnings.append(text),
            ))
            self.addCleanup(self.assertEqual, warnings, [])
            dlg = CharacterTextsDialog(root)
            try:
                dlg.addon.setCurrentText("JaegerRP")
                self.assertTrue(dlg.export_button.isEnabled())
                with patch("character_texts_dialog.QFileDialog.getSaveFileName", return_value=(str(target), "")), \
                     patch("character_texts_dialog.QMessageBox.information"):
                    dlg.export_button.click()
                self.assertEqual(parse_bundle(target.read_bytes()).pools[0].entries, ("Alt",))
                self.assertEqual(path.read_bytes(), original)
                with patch("character_texts_dialog.QFileDialog.getOpenFileName", return_value=(str(incoming), "")), \
                     patch("character_texts_dialog.QInputDialog.getItem", return_value=("Nur fehlende Pools hinzufügen", True)), \
                     patch.object(PoolReviewDialog, "exec", return_value=QDialog.Rejected):
                    dlg.import_button.click()
                self.assertEqual(path.read_bytes(), original)
                self.assertFalse(list(folder.glob("*.bak")))

                def accept_review(review):
                    review.closed.setChecked(True)
                    return QDialog.Accepted

                with patch("character_texts_dialog.QFileDialog.getOpenFileName", return_value=(str(incoming), "")), \
                     patch("character_texts_dialog.QInputDialog.getItem", return_value=("Nur fehlende Pools hinzufügen", True)), \
                     patch.object(PoolReviewDialog, "exec", accept_review), \
                     patch("character_text_edit.assert_wow_closed"), \
                     patch("character_texts_dialog.QMessageBox.information"):
                    dlg.import_button.click()
                self.assertIn(b"Alt", path.read_bytes())
                self.assertIn(b"Salut", path.read_bytes())
                self.assertNotIn(b"Neu", path.read_bytes())
                backup, = folder.glob("*.bak")
                self.assertEqual(backup.read_bytes(), original)

                def select_backup(*args):
                    return args[3][0], True

                with patch("character_texts_dialog.QInputDialog.getItem", side_effect=select_backup), \
                     patch.object(PoolReviewDialog, "exec", accept_review), \
                     patch("character_text_edit.assert_wow_closed"), \
                     patch("character_texts_dialog.QMessageBox.information"):
                    dlg.restore_button.click()
                self.assertNotIn(b"Salut", path.read_bytes())
                self.assertIn(b'other = "latest"', path.read_bytes())
                self.assertEqual(len(list(folder.glob("*.bak"))), 2)
            finally:
                dlg.close()
                app.processEvents()


if __name__ == "__main__":
    unittest.main()
