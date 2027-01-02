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
    from character_texts_dialog import CharacterTextsDialog, CharacterTextsPanel
    from character_workspace_page import CharacterWorkspacePage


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

    def _client(self, root, account, realm, name, text):
        folder = root / "WTF" / "Account" / account / realm / name / "SavedVariables"
        folder.mkdir(parents=True)
        (root / "Interface" / "AddOns").mkdir(parents=True, exist_ok=True)
        (root / "Wow.exe").touch()
        path = folder / "RPChatMod.lua"
        path.write_text(
            'RPChatMod_CharacterDB = { personalTextsByLocale = { deDE = { TEST = { "'
            + text + '" } } } }', encoding="utf-8")
        return path

    def test_workspace_switch_and_character_preview_do_not_write(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "WoWOne", root / "WoWTwo"
            paths = [self._client(first, "AccountA", "Realm1", "Test", "Erste"),
                     self._client(first, "AccountB", "Realm2", "Test", "*Zweite*"),
                     self._client(second, "AccountA", "Realm1", "Test", "Dritte")]
            snapshots = {path: path.read_bytes() for path in paths}
            page = CharacterWorkspacePage()
            try:
                self.assertIsNone(page.panel)
                self.assertTrue(page.open_client(first))
                panel = page.panel
                self.assertIsInstance(panel, CharacterTextsPanel)
                self.assertEqual(panel.character.count(), 2)
                panel.table.selectRow(0)
                self.assertIn("Test sagt: Erste", panel.character_preview.text())
                panel.character.setCurrentIndex(1)
                panel.table.selectRow(0)
                self.assertIn("Test Zweite", panel.character_preview.text())
                page.refresh()
                self.assertEqual(panel.character.currentIndex(), 1)
                self.assertTrue(page.open_client(first))
                self.assertIs(page.panel, panel)
                self.assertTrue(page.open_client(second))
                self.assertIsNot(page.panel, panel)
                self.assertEqual(page.panel.character.count(), 1)
                page.panel.table.selectRow(0)
                self.assertEqual(page.panel.preview.toPlainText(), "Dritte")
                self.assertIn("Test sagt: Dritte", page.panel.character_preview.text())
                with patch("character_workspace_page.QMessageBox.warning"):
                    self.assertFalse(page.open_client(root / "missing"))
                self.assertEqual(page.panel.client_root, second)
                self.assertEqual(snapshots, {path: path.read_bytes() for path in paths})
            finally:
                page.close()
                app.processEvents()

    def test_main_window_keeps_dirty_source_separate_and_disables_shortcuts(self):
        app = QApplication.instance() or QApplication([])
        from main import Studio
        from view_mode import EXPERT
        with patch("app_update_dialog.startup_check_supported", return_value=False):
            studio = Studio()
        try:
            studio.set_view_mode(EXPERT, persist=False)
            self.assertEqual(studio.workspaces.count(), 2)
            studio.changes = {Path("example.lua"): {("TEST",): ["not saved"]}}
            studio.links_dirty = True
            studio.update_status()
            studio.open_personal_texts()
            self.assertIs(studio.workspaces.currentWidget(), studio.personal_workspace)
            self.assertTrue(all(not action.isEnabled() for action in studio.source_actions))
            self.assertIn("Quelltexte:", studio.dirty_status.text())
            self.assertTrue(studio.isWindowModified())
            studio.workspaces.setCurrentIndex(0)
            self.assertTrue(all(action.isEnabled() for action in studio.source_actions))
            self.assertEqual(studio.changes[Path("example.lua")][("TEST",)], ["not saved"])
            self.assertTrue(studio.links_dirty)
        finally:
            studio.changes = {}
            studio.links_dirty = False
            studio.close()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
