"""Offscreen UI tests for the local Lore editor."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_profiles import CharacterProfile, load_profile, save_profile, write_profile_file
    from character_profiles_dialog import CharacterProfileDialog
    from character_texts import Character
    from character_texts_dialog import CharacterTextsDialog


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class ProfileDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.directory = self.root / "profiles"
        self.char = Character(self.root / "client", "A", "Realm", "Alda")

    def dialog(self, char=None):
        dlg = CharacterProfileDialog(char or self.char, directory=self.directory)
        self.addCleanup(dlg.deleteLater)
        return dlg

    def test_save_reopen_and_edit_all_addon_independent_fields(self):
        dlg = self.dialog()
        self.assertEqual(dlg.editors["name"].text(), "Alda")
        self.assertEqual(dlg.editors["character_class"].text(), "")
        dlg.editors["lore"].setPlainText("Ein ruhiger Wald.\nUnd eine Eule.")
        dlg.editors["race"].setText("Himmelsgeborene")
        dlg.sliders["humor"].setValue(12)
        dlg.sliders["emote_share"].setValue(95)
        self.assertIsNone(load_profile(self.char, self.directory).profile)
        dlg.accept()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        again = self.dialog()
        self.assertEqual(again.draft(), dlg.draft())
        other = self.dialog(replace(self.char, account="B"))
        self.assertEqual(other.editors["lore"].toPlainText(), "")
        self.assertEqual(other.sliders["humor"].value(), 50)

    def test_import_is_draft_until_save_and_cancel_preserves_original(self):
        path = self.root / "incoming.json"
        incoming = CharacterProfile("Andere RP-Figur", lore="Importierte Geschichte")
        write_profile_file(path, incoming)
        original = CharacterProfile("Original", lore="Originalgeschichte")
        save_profile(self.char, original, load_profile(self.char, self.directory), self.directory)
        dlg = self.dialog()
        with patch("character_profiles_dialog.QFileDialog.getOpenFileName", return_value=(str(path), "")), \
             patch("character_profiles_dialog.QMessageBox.question", return_value=QMessageBox.Yes):
            dlg.import_profile()
            self.assertEqual(dlg.draft(), incoming)
            self.assertEqual(load_profile(self.char, self.directory).profile, original)
            dlg.reject()
        self.assertEqual(dlg.result(), QDialog.Rejected)
        self.assertEqual(load_profile(self.char, self.directory).profile, original)

    def test_export_unsaved_draft_without_local_changes(self):
        dlg = self.dialog()
        dlg.editors["lore"].setPlainText("Neuer Entwurf")
        out = self.root / "portable.json"
        with patch("character_profiles_dialog.QFileDialog.getSaveFileName", return_value=(str(out), "")):
            dlg.export_profile()
        self.assertIn("Neuer Entwurf", out.read_text(encoding="utf-8"))
        self.assertIsNone(load_profile(self.char, self.directory).profile)

    def test_invalid_draft_cannot_save(self):
        dlg = self.dialog()
        dlg.editors["name"].clear()
        with patch.object(dlg, "_warn") as warning:
            dlg.accept()
            warning.assert_called_once()
        self.assertEqual(dlg.result(), QDialog.Rejected)
        self.assertIsNone(load_profile(self.char, self.directory).profile)

    def test_delete_requires_confirmation(self):
        profile = CharacterProfile("Original")
        save_profile(self.char, profile, load_profile(self.char, self.directory), self.directory)
        dlg = self.dialog()
        with patch("character_profiles_dialog.QMessageBox.question", return_value=QMessageBox.No):
            dlg.delete_profile()
        self.assertEqual(load_profile(self.char, self.directory).profile, profile)
        with patch("character_profiles_dialog.QMessageBox.question", return_value=QMessageBox.Yes):
            dlg.delete_profile()
        self.assertIsNone(load_profile(self.char, self.directory).profile)

    def test_personal_text_dialog_profile_button_keeps_exact_selection_even_without_addon_file(self):
        for char in (self.char, replace(self.char, account="B")):
            folder = char.saved_variables
            folder.mkdir(parents=True)
            (folder / "RPChatMod.lua").write_text("RPChatMod_CharacterDB = {}", encoding="utf-8")
        dlg = CharacterTextsDialog(self.char.client_root)
        self.addCleanup(dlg.deleteLater)
        dlg.character.setCurrentIndex(1)
        dlg.addon.setCurrentText("JaegerRP")  # Not yet initialized.
        self.assertIsNone(dlg.snapshot)
        self.assertTrue(dlg.lore_profile_button.isEnabled())
        with patch("character_texts_dialog.CharacterProfileDialog") as opened:
            dlg.open_lore_profile()
        opened.assert_called_once_with(dlg.characters[1], dlg)
        opened.return_value.exec.assert_called_once()
        self.assertEqual(dlg.characters[1].account, "B")

    def test_no_character_disables_profile_button(self):
        self.char.client_root.mkdir()
        dlg = CharacterTextsDialog(self.char.client_root)
        self.addCleanup(dlg.deleteLater)
        self.assertFalse(dlg.lore_profile_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
