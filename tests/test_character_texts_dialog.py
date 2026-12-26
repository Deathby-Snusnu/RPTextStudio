"""Offscreen UI checks for character isolation, filtering and read-only previews."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_texts_dialog import CharacterTextsDialog


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class CharacterDialogTests(unittest.TestCase):
    def test_workshop_requires_successful_load_including_missing_file(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "WTF" / "Account" / "A" / "Realm" / "Test" / "SavedVariables"
            folder.mkdir(parents=True)
            path = folder / "RPChatMod.lua"
            path.write_text('RPChatMod_CharacterDB = {}', encoding="utf-8")
            dlg = CharacterTextsDialog(root)
            try:
                self.assertTrue(dlg.collection_button.isEnabled())
                with patch("character_texts_dialog.read_personal_bytes", side_effect=OSError("read failed")):
                    dlg.load_inventory()
                self.assertFalse(dlg.collection_button.isEnabled())
                self.assertIn("read failed", dlg.status.text())
                path.write_bytes(b"not valid lua")
                dlg.load_inventory()
                self.assertFalse(dlg.collection_button.isEnabled())
                path.unlink()
                dlg.load_inventory()
                self.assertTrue(dlg.collection_button.isEnabled())
                self.assertIsNone(dlg.snapshot)
            finally:
                dlg.close()
                app.processEvents()

    def test_priority_display_tracks_character_and_runtime_version(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, value in (("Alpha", 25), ("Beta", 80)):
                folder = root / "WTF" / "Account" / "A" / "Realm" / name / "SavedVariables"
                folder.mkdir(parents=True)
                (folder / "RPChatMod.lua").write_text(
                    f"RPChatMod_CharacterDB = {{ personalTextChance = {value} }}", encoding="utf-8")
            toc = root / "Interface" / "AddOns" / "RPChatMod" / "RPChatMod.toc"
            toc.parent.mkdir(parents=True)
            toc.write_text("## Version: 0.7.8\n", encoding="utf-8")
            dlg = CharacterTextsDialog(root)
            try:
                self.assertIn("25 %", dlg.priority_label.text())
                self.assertFalse(dlg.priority_button.isEnabled())
                toc.write_text("## Version: 0.7.9\n", encoding="utf-8")
                dlg.reload()
                self.assertTrue(dlg.priority_button.isEnabled())
                dlg.character.setCurrentIndex(1)
                self.assertIn("80 %", dlg.priority_label.text())
                dlg.addon.setCurrentText("JaegerRP")
                self.assertFalse(dlg.priority_button.isEnabled())
                dlg.addon.setCurrentText("RPChatMod")
                self.assertIn("80 %", dlg.priority_label.text())
                self.assertIn("80", (root / "WTF" / "Account" / "A" / "Realm" / "Beta" / "SavedVariables" / "RPChatMod.lua").read_text())
            finally:
                dlg.close()
                app.processEvents()

    def test_kind_filter_is_addon_specific_and_read_only(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "WTF" / "Account" / "A" / "Realm" / "Test" / "SavedVariables"
            folder.mkdir(parents=True)
            raw = (b'JaegerRP_CharacterDB = { personalTextsByLocale = { deDE = { '
                   b'HUNTERS_MARK = {"normal"}, AMBIENT_PET = {"ambient"}, '
                   b'MUSIC_HUNTERS_MARK = {"music"} } } }')
            path = folder / "JaegerRP.lua"
            path.write_bytes(raw)
            dlg = CharacterTextsDialog(root)
            try:
                dlg.addon.setCurrentText("JaegerRP")
                self.assertEqual(dlg.table.rowCount(), 3)
                for kind, body in (("ordinary", "normal"), ("ambient", "ambient"), ("music", "music")):
                    dlg.kind.setCurrentIndex(dlg.kind.findData(kind))
                    self.assertEqual(dlg.table.rowCount(), 1)
                    dlg.table.selectRow(0)
                    self.assertEqual(dlg.preview.toPlainText(), body)
                dlg.addon.setCurrentText("RPChatMod")
                self.assertEqual(dlg.kind.currentData(), "")
                self.assertEqual(dlg.kind.findData("ambient"), -1)
                self.assertEqual(path.read_bytes(), raw)
            finally:
                dlg.close()
                app.processEvents()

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
