"""Offscreen UI checks for character isolation, filtering and read-only previews."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_texts_dialog import CharacterTextsDialog


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class CharacterDialogTests(unittest.TestCase):
    def test_select_search_reload_without_modifying_game_files(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("Biergar", "Ragna"):
                folder = root / "WTF" / "Account" / "A" / "Realm" / name / "SavedVariables"
                folder.mkdir(parents=True)
                (folder / "RPChatMod.lua").write_text(
                    'RPChatMod_CharacterDB = { personalTextsByLocale = { '
                    f'deDE = {{ TEST = {{ "{name}" }} }}, '
                    'frFR = { TEST = { "Salut" } } } }',
                    encoding="utf-8")
            snapshots = {p: p.read_bytes() for p in root.rglob("*.lua")}
            dlg = CharacterTextsDialog(root)
            try:
                self.assertEqual(dlg.character.count(), 2)
                self.assertEqual(dlg.table.rowCount(), 2)
                self.assertTrue(dlg.preview.isReadOnly())
                dlg.locale.setCurrentIndex(dlg.locale.findData("deDE"))
                dlg.table.selectRow(0)
                self.assertEqual(dlg.preview.toPlainText(), "Biergar")
                dlg.character.setCurrentIndex(1)
                dlg.table.selectRow(0)
                self.assertEqual(dlg.preview.toPlainText(), "Ragna")
                dlg.search.setText("Biergar")
                self.assertEqual(dlg.table.rowCount(), 0)
                dlg.search.clear()
                dlg.reload()
                self.assertEqual(dlg.character.currentIndex(), 1)
                self.assertEqual(dlg.table.rowCount(), 1)
                dlg.addon.setCurrentText("JaegerRP")
                self.assertEqual(dlg.table.rowCount(), 0)
                self.assertIn("Keine persönliche", dlg.status.text())
                self.assertEqual(snapshots, {p: p.read_bytes() for p in root.rglob("*.lua")})
            finally:
                dlg.close()
                app.processEvents()


if __name__ == "__main__":
    unittest.main()
