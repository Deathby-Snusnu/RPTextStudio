"""Central opt-in and prefill in all five existing AI entry points."""
import unittest
from unittest.mock import patch

try:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox, QLineEdit, QInputDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from ai_credentials import CredentialService
    from ai_provider_settings import ProviderPreferences, save_preferences, ModelCatalog
    from ai_provider_settings_dialog import ProviderSettingsDialog
    from ai_translation_dialog import TranslationDialog
    from character_provider_dialog import ProviderControl
    from character_generation_dialog import GenerationDialog
    from character_revision_dialog import RevisionDialog
    from character_collection_dialog import CollectionDialog
    from main import Studio
    from workspace_wizard import WorkspaceWizard
    from character_profiles import load_profile, save_profile
from test_ai_provider_settings import KEY, fake_store
from test_character_collection import ADDON, SOURCE, Fixture


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class SettingsDialogTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.store, self.api = fake_store()
        self.service = CredentialService(self.store, {})
        self.pref_file = self.root / "ai_preferences.json"
        self.directory = self.root / "profiles"
        save_profile(self.character, self.profile, load_profile(self.character,self.directory), self.directory)
        for p in (patch("ai_credentials._service", self.service),
                  patch("ai_provider_settings.preferences_path", return_value=self.pref_file)):
            p.start()
            self.addCleanup(p.stop)

    def dialog(self, **kwargs):
        dlg = ProviderSettingsDialog(**kwargs)
        self.addCleanup(dlg.deleteLater)
        return dlg

    def test_explicit_save_session_persist_remove_and_cancel(self):
        dlg = self.dialog()
        dlg.key.setText(KEY)
        self.assertEqual(dlg.key.echoMode(), QLineEdit.Password)
        dlg.save_defaults_clicked()
        self.assertNotIn(KEY, self.pref_file.read_text())
        self.assertFalse(self.api.items)
        self.assertEqual(self.service.state().source, "none")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            dlg.store_persistent()
        self.assertFalse(self.api.items)
        dlg.store_session()
        self.assertEqual(self.service.state().source, "session")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            dlg.store_persistent()
        self.assertEqual(self.service.state().source, "windows")
        self.assertEqual(self.dialog().key.text(), KEY)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            dlg.remove_key()
        self.assertFalse(self.api.items)
        self.assertEqual(self.dialog().key.text(), "")

    def test_all_five_dialogs_share_key_and_provider_defaults(self):
        self.service.persist(KEY)
        save_preferences(ProviderPreferences("ollama","gpt-custom","local-test:7b",13555,120), self.pref_file)
        pool = next(p for p in self.collection.pools if p.key == "HELLO" and p.context == "ziel")
        studio = Studio()
        self.addCleanup(studio.deleteLater)
        dialogs = (GenerationDialog(self.character, ADDON, profile_directory=self.directory),
                   RevisionDialog(self.character, ADDON, SOURCE, pool, profile_directory=self.directory),
                   CollectionDialog(self.character, ADDON, SOURCE, profile_directory=self.directory),
                   TranslationDialog(studio, "Test", ADDON, "Zwerg", lambda x: False),
                   WorkspaceWizard(studio))
        for d in dialogs:
            self.addCleanup(d.deleteLater)
        for d in dialogs[:3]:
            control = d.provider_control
            self.assertEqual(control.key.text(), KEY)
            self.assertEqual(control.kind.currentData(), "ollama")
            self.assertEqual(control.model.text(), "gpt-custom")
            self.assertEqual(control.local_model.text(), "local-test:7b")
            self.assertEqual(control.port.value(), 13555)
            self.assertFalse(control.cloud_disabled.isChecked())
        self.assertEqual(dialogs[3].api_key.text(), KEY)
        self.assertEqual(dialogs[4].api.text(), KEY)
        self.assertEqual(dialogs[3].model.text(), "gpt-custom")
        self.assertEqual(dialogs[4].model.text(), "gpt-custom")
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_dialog_override_only_unless_explicit_action(self):
        control = ProviderControl()
        self.addCleanup(control.deleteLater)
        control.key.setText(KEY)
        with patch.object(ProviderSettingsDialog, "exec", return_value=0):
            control.open_settings()
        self.assertEqual(control.key.text(), KEY)
        self.assertEqual(self.service.state().source, "none")
        self.assertFalse(self.api.items)
        def save_session(d):
            self.assertEqual(d.key.text(), KEY)
            d.store_session()
            return 0
        with patch.object(ProviderSettingsDialog, "exec", save_session):
            control.open_settings()
        self.assertEqual(self.service.state().source, "session")
        self.assertEqual(self.dialog().key.text(), KEY)
        self.assertFalse(self.api.items)

    def test_catalog_selection_requires_confirmation_and_explicit_save(self):
        dlg = self.dialog()
        dlg.key.setText(KEY)
        previous = dlg.model.text()
        catalog = ModelCatalog(("gpt-6-luna",), ("gpt-6-luna",), True)
        with patch("ai_provider_settings_dialog.list_openai_models") as query, \
                patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            dlg.load_models_clicked()
            query.assert_not_called()
        for accepted in (False, True):
            with patch("ai_provider_settings_dialog.list_openai_models", return_value=catalog) as query, \
                    patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
                    patch.object(QInputDialog, "getItem", return_value=("gpt-6-luna", accepted)):
                dlg.load_models_clicked()
                if dlg.worker is not None:
                    loop = QEventLoop()
                    dlg.worker.finished.connect(loop.quit)
                    QTimer.singleShot(5000, loop.quit)
                    loop.exec()
                self.assertIsNone(dlg.worker)
                query.assert_called_once_with(KEY)
            self.assertEqual(dlg.model.text(), "gpt-6-luna" if accepted else previous)
            self.assertFalse(self.pref_file.exists())
            self.assertFalse(self.api.items)
        dlg.save_defaults_clicked()
        self.assertIn("gpt-6-luna", self.pref_file.read_text())
        self.assertNotIn(KEY, self.pref_file.read_text())

    def test_generation_probe_requires_separate_consent_and_no_saving(self):
        dlg = self.dialog()
        dlg.key.setText(KEY)
        with patch("ai_provider_settings_dialog.test_openai_generation") as generate, \
                patch.object(QMessageBox,"question",return_value=QMessageBox.No):
            dlg.test_generation_clicked()
            generate.assert_not_called()
        with patch("ai_provider_settings_dialog.test_openai_generation") as generate, \
                patch("ai_provider_settings_dialog.test_openai_access") as metadata, \
                patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            dlg.test_generation_clicked()
            if dlg.worker is not None:
                loop = QEventLoop()
                dlg.worker.finished.connect(loop.quit)
                QTimer.singleShot(5000, loop.quit)
                loop.exec()
            self.assertIsNone(dlg.worker)
            generate.assert_called_once()
            self.assertEqual(generate.call_args.args, (KEY, dlg.model.text()))
            self.assertEqual(generate.call_args.kwargs["usage"].model, dlg.model.text())
            metadata.assert_not_called()
        self.assertIn("Generierungstest bestanden", dlg.status.text())
        self.assertFalse(self.pref_file.exists())
        self.assertFalse(self.api.items)
        self.assertNotIn(KEY, dlg.status.text())

    def test_access_test_obeys_consent_without_saving(self):
        dlg = self.dialog()
        dlg.key.setText(KEY)
        with patch("ai_provider_settings_dialog.test_openai_access") as access, \
             patch.object(QMessageBox,"question",return_value=QMessageBox.No):
            dlg.test_clicked()
            access.assert_not_called()
        with patch("ai_provider_settings_dialog.test_openai_access") as access, \
             patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            dlg.test_clicked()
            if dlg.worker is not None:
                loop = QEventLoop()
                dlg.worker.finished.connect(loop.quit)
                QTimer.singleShot(5000, loop.quit)
                loop.exec()
            self.assertIsNone(dlg.worker)
            access.assert_called_once_with(KEY, dlg.model.text())
        self.assertFalse(self.api.items)
        self.assertEqual(self.service.state().source, "none")
        self.assertFalse(self.pref_file.exists())
        self.assertNotIn(KEY, dlg.status.text())


if __name__ == "__main__":
    unittest.main()
