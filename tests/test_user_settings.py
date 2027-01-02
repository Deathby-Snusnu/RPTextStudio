"""U08 settings hub offscreen: navigation, offline entry and existing workflows."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ai_provider_settings import ProviderPreferences
from app_updates import ReleaseCheck
from view_mode import EXPERT, USER, read_mode

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserSettingsTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.settings = QSettings(str(self.root / "ui.ini"), QSettings.IniFormat)
        guard = patch("app_update_dialog.startup_check_supported", return_value=False)
        guard.start()
        self.addCleanup(guard.stop)
        pref = patch("user_settings_status.read_preferences", return_value=ProviderPreferences())
        self.preferences = pref.start()
        self.addCleanup(pref.stop)

    def create(self):
        from main import Studio
        studio = Studio(ui_settings=self.settings)
        self.addCleanup(self.close_studio, studio)
        studio.app_updates.settings = self.settings
        return studio

    def close_studio(self, studio):
        studio.changes = {}
        studio.links_dirty = False
        studio.close()
        self.app.processEvents()

    def open(self, studio):
        studio.set_view_mode(USER)
        studio.user_home.settings_button.click()
        self.assertIs(studio.workspace_stack.currentWidget(), studio.user_settings)
        self.assertTrue(studio.user_navigation.settings.isChecked())
        return studio.user_settings

    def test_entry_offline_and_navigation_preserves_editor_drafts(self):
        studio = self.create()
        studio.set_view_mode(EXPERT, persist=False)
        editor = studio.editor
        file = self.root / "example.lua"
        file.write_text("original", encoding="utf-8")
        studio.changes = {file: {("TEST",): ["Entwurf"]}}
        studio.links_dirty = True
        with patch.object(studio.app_updates, "open_dialog") as update, \
                patch("main.DiagnosticsDialog") as diag, \
                patch("main.FeedbackDialog") as feedback, \
                patch("main.ProjectSupportDialog") as support, \
                patch("ai_provider_settings_dialog.ProviderSettingsDialog") as ai, \
                patch("ai_provider_settings_dialog.credentials") as credentials:
            page = self.open(studio)
            self.assertIn("Einstellungen und Hilfe", studio.project_status.text())
            self.assertIn("keine Installation", page.installation_status.text())
            self.assertIn("Zugang nicht geprüft", page.provider_status.text())
            self.assertIn("Noch kein Release", page.update_status.text())
            self.assertTrue(all(not action.isEnabled() for action in studio.source_actions))
            for mock in (update, diag, feedback, support, ai, credentials):
                mock.assert_not_called()
            studio.user_navigation.home.click()
            studio.user_navigation.settings.click()
            self.assertIs(studio.workspace_stack.currentWidget(), page)
            page.expert_button.click()
            self.assertEqual(studio.view_mode, EXPERT)
            self.assertEqual(read_mode(self.settings), EXPERT)
            self.assertIs(studio.editor, editor)
            self.assertEqual(studio.changes[file][("TEST",)], ["Entwurf"])
            self.assertTrue(studio.links_dirty)
            self.assertEqual(file.read_text(encoding="utf-8"), "original")

    def test_existing_dialog_routes_only_on_click(self):
        studio = self.create()
        page = self.open(studio)
        with patch("main.DiagnosticsDialog") as diag, \
                patch("main.FeedbackDialog") as feedback, \
                patch("main.ProjectSupportDialog") as support, \
                patch("ai_provider_settings_dialog.ProviderSettingsDialog") as ai, \
                patch.object(studio, "show_help") as manual, \
                patch.object(studio, "show_about") as about, \
                patch.object(studio.app_updates, "open_dialog") as updates:
            self.preferences.return_value = ProviderPreferences(provider="ollama", ollama_model="local")
            page.ai_button.click()
            ai.assert_called_once_with(studio)
            ai.return_value.exec.assert_called_once()
            self.assertIn("Ollama", page.provider_status.text())
            page.manual_button.click()
            manual.assert_called_once()
            page.diagnostics_button.click()
            diag.assert_called_once_with(studio, app_result=studio.app_updates.result)
            diag.return_value.exec.assert_called_once()
            page.feedback_button.click()
            feedback.assert_called_once_with(studio)
            feedback.return_value.exec.assert_called_once()
            page.support_button.click()
            support.assert_called_once_with(studio)
            support.return_value.exec.assert_called_once()
            page.about_button.click()
            about.assert_called_once()
            page.update_button.click()
            updates.assert_called_once_with()
            self.assertIs(studio.workspace_stack.currentWidget(), page)

    def test_update_status_follows_controller_without_query(self):
        studio = self.create()
        page = self.open(studio)
        controller = studio.app_updates
        with patch.object(controller, "start_check") as start, \
                patch("app_update_dialog.startup_check_supported", return_value=True):
            controller.set_startup_enabled(False)
            self.assertIn("ausgeschaltet", page.startup_status.text())
            controller.set_startup_enabled(True)
            self.assertIn("eingeschaltet", page.startup_status.text())
            controller.result = ReleaseCheck("2.6.2", "3.0.0", "notes", None)
            controller._refresh_dialog()
            self.assertIn("3.0.0", page.update_status.text())
            controller.result = None
            controller.error = "private-path"
            controller._refresh_dialog()
            self.assertIn("Fehler", page.update_status.text())
            self.assertNotIn("private-path", page.update_status.text())
            start.assert_not_called()

    def test_shared_client_route_and_busy_guard(self):
        studio = self.create()
        page = self.open(studio)
        with patch.object(studio, "addons_can_leave", return_value=False):
            self.assertFalse(studio.open_user_settings())
            self.assertIs(studio.workspace_stack.currentWidget(), page)
        with patch.object(studio.personal_workspace, "choose_installation") as choose:
            page.installation_button.click()
            choose.assert_called_once()
            self.assertIs(studio.workspace_stack.currentWidget(), studio.workspaces)
            self.assertEqual(studio.personal_workspace.section, "characters")
        self.assertTrue(studio.user_navigation.characters.isChecked())
        studio.user_navigation.settings.click()
        self.assertIs(studio.workspace_stack.currentWidget(), page)
        self.assertTrue(studio.user_navigation.settings.isChecked())

    def test_expert_has_original_menu_entries_and_explicit_hub_entry(self):
        studio = self.create()
        studio.set_view_mode(EXPERT, persist=False)
        self.assertEqual(studio.view_mode, EXPERT)
        menu = next(a.menu() for a in studio.menuBar().actions() if a.text() == "Hilfe")
        entries = {a.text(): a for a in menu.actions()}
        self.assertIn("Feedback geben…", entries)
        self.assertIn("Projekt unterstützen…", entries)
        self.assertIn("Status und Diagnose…", entries)
        entries["Anwender: Einstellungen und Hilfe"].trigger()
        self.assertEqual(studio.view_mode, USER)
        self.assertEqual(read_mode(self.settings), USER)
        self.assertIs(studio.workspace_stack.currentWidget(), studio.user_settings)


if __name__ == "__main__":
    unittest.main()
