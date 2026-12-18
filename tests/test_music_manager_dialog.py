"""Offscreen smoke test for the developer MusicRP manager."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    from PySide6.QtWidgets import QApplication, QMessageBox
    from music_manager_dialog import MusicManagerDialog
except ImportError:
    QApplication = None

from test_music_manager import BASE


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class MusicDialogTests(unittest.TestCase):
    def test_filter_preview_and_confirmed_edit(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as root:
            path = Path(root, "MagierRP", "music", "MusicRP.lua")
            path.parent.mkdir(parents=True)
            path.write_text(BASE, encoding="utf-8")
            dlg = MusicManagerDialog(Path(root))
            try:
                self.assertEqual(dlg.tree.topLevelItemCount(), 8)
                dlg.artist.setCurrentIndex(dlg.artist.findData("Metallica"))
                dlg.language.setCurrentIndex(dlg.language.findData("enUS"))
                self.assertEqual(dlg.tree.topLevelItemCount(), 3)
                dlg.tree.setCurrentItem(dlg.tree.topLevelItem(0))
                self.assertTrue(dlg.edit_button.isEnabled())
                self.assertIn("Metallica", dlg.preview.toPlainText())
                self.assertIn("/say: Fire", dlg.preview.toPlainText())
                with patch("music_manager_dialog.QInputDialog.getText", return_value=("Flame", True)), \
                     patch("music_manager_dialog.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes), \
                     patch("music_manager_dialog.QMessageBox.information"):
                    dlg.edit_voice()
                self.assertIn('"Flame"', path.read_text(encoding="utf-8"))
                self.assertEqual(len(list(path.parent.glob("*.bak"))), 1)
                self.assertIn("/say: Flame", dlg.preview.toPlainText())
                dlg.search.setText("Spark")
                self.assertEqual(dlg.tree.topLevelItemCount(), 1)
            finally:
                dlg.close()
                app.processEvents()
