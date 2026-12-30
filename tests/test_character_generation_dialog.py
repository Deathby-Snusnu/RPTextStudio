"""Offscreen opt-in flow with a fake provider; no network or SavedVariables."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

try:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_generation import GenerationError
    from character_generation_dialog import GenerationDialog
    from character_profiles import CharacterProfile, load_profile, save_profile
    from character_text_transfer import read_bundle
    from character_texts import Character
    from character_texts_dialog import CharacterTextsDialog


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class GenerationDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.character = Character(self.root / "client", "SECRET_ACCOUNT", "SECRET_REALM", "Alda")
        self.directory = self.root / "profiles"
        addon = self.character.client_root / "Interface/AddOns/RPChatMod/locales/deDE"
        addon.mkdir(parents=True)
        (addon / "General.lua").write_text(
            'addon.localeData.deDE.generalTexts.HELLO={gruppe={"Hallo!"}}', encoding="utf-8")
        self.profile = CharacterProfile("Alda RP", race="Zwerg", lore="private Geschichte",
                                        relationships="private Beziehungen")
        save_profile(self.character, self.profile, load_profile(self.character, self.directory), self.directory)

    def dialog(self):
        dlg = GenerationDialog(self.character, "RPChatMod", profile_directory=self.directory)
        self.addCleanup(dlg.deleteLater)
        dlg.key.setText("fake-key")
        dlg.variants.setValue(2)
        return dlg

    def wait_worker(self, dlg):
        if dlg.worker is not None:
            loop = QEventLoop()
            dlg.worker.finished.connect(loop.quit)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
        self.assertIsNone(dlg.worker)

    def fake_provider(self, request):
        target = request.targets[0]
        self.assertNotIn("SECRET_", request.input_json)
        self.assertNotIn("private Geschichte", request.input_json)
        return json.dumps({"pools": [{"locale": target.locale, "key": target.key,
                                      "context": target.context, "entries": ["Grüß Euch!", "Heil dem Berg!"]}]})

    def test_default_pool_is_selected_after_reload(self):
        dlg = self.dialog()
        self.assertEqual(dlg.pool.currentIndex(), 0)
        self.assertTrue(dlg.preview_button.isEnabled())
        dlg.reload_catalog()
        self.assertEqual(dlg.pool.currentIndex(), 0)
        self.assertTrue(dlg.preview_button.isEnabled())

    def test_preview_cancel_no_api_call(self):
        dlg = self.dialog()
        self.assertFalse(dlg.fields["lore"].isChecked())
        self.assertFalse(dlg.fields["relationships"].isChecked())
        self.assertEqual(dlg.pool.count(), 1)
        with patch.object(dlg, "_preview", return_value=False),              patch("character_generation_dialog.OpenAIProvider.__call__") as provider:
            dlg.preview_and_request()
            provider.assert_not_called()
        self.assertIsNone(dlg.worker)
        self.assertFalse(dlg.export_button.isEnabled())

    def test_approved_request_and_export_only(self):
        dlg = self.dialog()
        with patch.object(dlg, "_preview", return_value=True) as preview,              patch("character_generation_dialog.OpenAIProvider.__call__", side_effect=self.fake_provider) as provider:
            dlg.preview_and_request()
            self.wait_worker(dlg)
            provider.assert_called_once_with(preview.call_args.args[0])
        self.assertTrue(dlg.export_button.isEnabled())
        self.assertIn("Grüß Euch!", dlg.result.toPlainText())
        path = self.root / "draft.json"
        with patch("character_generation_dialog.QFileDialog.getSaveFileName", return_value=(str(path), "")):
            dlg.export_draft()
        bundle = read_bundle(path)
        self.assertEqual(bundle.addon, "RPChatMod")
        self.assertEqual(bundle.pools[0].entries, ("Grüß Euch!", "Heil dem Berg!"))
        self.assertFalse(self.character.saved_variables.exists())
        self.assertEqual(load_profile(self.character, self.directory).profile, self.profile)

    def test_failed_response_is_not_exportable(self):
        dlg = self.dialog()
        with patch.object(dlg, "_preview", return_value=True),              patch("character_generation_dialog.OpenAIProvider.__call__", return_value='{"pools":[]}'):
            dlg.preview_and_request()
            self.wait_worker(dlg)
        self.assertFalse(dlg.export_button.isEnabled())
        self.assertFalse(dlg.drafts)
        self.assertIn("Unvollständige", dlg.status.text())

    def test_language_without_source_disables_request(self):
        dlg = self.dialog()
        dlg.locale.setCurrentText("frFR")
        self.assertFalse(dlg.preview_button.isEnabled())
        self.assertEqual(dlg.pool.count(), 0)

    def test_no_saved_profile_blocks(self):
        other = Character(self.character.client_root, "OTHER", "Realm", "Alda")
        with self.assertRaisesRegex(GenerationError, "Charakterprofil speichern"):
            GenerationDialog(other, "RPChatMod", profile_directory=self.directory)

    def test_parent_uses_selected_character_without_saved_variables(self):
        self.character.saved_variables.mkdir(parents=True)
        dlg = CharacterTextsDialog(self.character.client_root)
        self.addCleanup(dlg.deleteLater)
        self.assertTrue(dlg.generate_button.isEnabled())
        with patch("character_texts_dialog.GenerationDialog") as generator:
            dlg.open_generator()
            generator.assert_called_once_with(self.character, dlg.addon.currentText(), dlg)
            generator.return_value.exec.assert_called_once()
