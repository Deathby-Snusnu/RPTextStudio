"""Offscreen U01 regression checks for shared AddOn manager and guarded navigation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from github_updates import VersionCheck
from user_addon_manager import InstalledAddon
from view_mode import USER, EXPERT

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog
    from shiboken6 import isValid
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserAddonWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        startup = patch("app_update_dialog.startup_check_supported", return_value=False)
        startup.start()
        self.addCleanup(startup.stop)

    def studio(self):
        from main import Studio
        settings = QSettings(str(Path(self.tmp.name) / "ui.ini"), QSettings.IniFormat)
        studio = Studio(ui_settings=settings)
        self.addCleanup(studio.close)
        return studio

    def panel(self, **kwargs):
        from user_addon_manager_gui import UserAddonManagerPanel
        panel = UserAddonManagerPanel(auto_discover=False, **kwargs)
        self.addCleanup(panel.close)
        return panel

    @staticmethod
    def candidate(label, verified=True):
        root = Path(label)
        return SimpleNamespace(client_root=root, addons_path=root / "Interface" / "AddOns",
                               display_name=label, verified=verified)

    def test_lazy_shared_page_and_navigation(self):
        from user_addon_manager_gui import UserAddonManagerPanel
        studio = self.studio()
        with patch.object(UserAddonManagerPanel, "_start") as start:
            studio.set_view_mode(USER)
            self.assertIsNone(studio.user_addons_panel)
            start.assert_not_called()
            studio.user_home.addons_button.click()
            start.assert_called_once_with("discover")
            panel = studio.user_addons_panel
            self.assertIs(studio.workspace_stack.currentWidget(), panel)
            self.assertTrue(studio.user_navigation.addons.isChecked())
            self.assertEqual(studio.project_status.text(), "Meine AddOns")
            studio.open_user_home()
            studio.user_navigation.addons.click()
            self.assertIs(studio.workspace_stack.currentWidget(), panel)
            start.assert_called_once()
            studio.open_personal_texts()
            self.assertTrue(studio.user_navigation.personal.isChecked())
            studio.set_view_mode(EXPERT)
            self.assertIs(studio.workspace_stack.currentWidget(), studio.workspaces)

    def test_work_and_queued_updates_block_navigation_and_close(self):
        from user_addon_manager_gui import UserAddonManagerPanel
        studio = self.studio()
        studio.set_view_mode(USER)
        with patch.object(UserAddonManagerPanel, "_start"):
            studio.open_user_addon_manager()
        panel = studio.user_addons_panel
        panel._batch_update_target = Path("test-client")
        try:
            panel._set_busy(False)
            self.assertFalse(studio.mode_combo.isEnabled())
            self.assertFalse(studio.user_navigation.isEnabled())
            self.assertFalse(studio.open_user_home())
            self.assertFalse(studio.open_personal_texts())
            self.assertFalse(studio.set_view_mode(EXPERT))
            self.assertEqual(studio.view_mode, USER)
            self.assertIs(studio.workspace_stack.currentWidget(), panel)
            event = Mock()
            with patch.object(studio, "maybe_save") as save:
                studio.closeEvent(event)
            event.ignore.assert_called_once()
            event.accept.assert_not_called()
            save.assert_not_called()
        finally:
            panel._batch_update_target = None
            panel._set_busy(False)
        self.assertTrue(studio.mode_combo.isEnabled())
        self.assertTrue(studio.open_user_home())

    def test_discovery_requires_explicit_target_or_known_preference(self):
        panel = self.panel(embedded=True)
        a, b, invalid = self.candidate("A"), self.candidate("B"), self.candidate("C", False)
        panel._done("discover", [a, b, invalid])
        self.assertEqual(panel.installations.count(), 2)
        self.assertIsNone(panel.current_target())
        self.assertFalse(panel.check_button.isEnabled())
        with patch.object(panel, "_start") as start:
            panel.installations.setCurrentIndex(1)
            start.assert_called_once_with("local")
        self.assertEqual(panel.current_target(), b.addons_path)
        self.assertIn("Noch kein", panel.summary.text())
        preferred = self.panel(embedded=True, preferred_client=b.client_root)
        preferred._done("discover", [a, b, invalid])
        self.assertEqual(preferred.current_target(), b.addons_path)
        preferred._scan_after_cleanup = False

    def test_filter_counts_selection_and_channel_reset(self):
        panel = self.panel(embedded=True)
        panel._done("discover", [self.candidate("A")])
        with patch.object(panel, "_start"):
            panel.installations.setCurrentIndex(0)
        panel._done("local", [
            InstalledAddon("JaegerRP", "1.0", "16001", "Installiert"),
            InstalledAddon("HexerRP", None, None, "Nicht installiert"),
            InstalledAddon("PaladinRP", None, None, "Unklar"),
        ])
        self.assertIn("1 installiert · 1 fehlen · 1 ungeklärt", panel.summary.text())
        self.assertIn("noch nicht geprüft", panel.summary.text())
        panel.table.setCurrentCell(0, 0)
        panel.filter.setCurrentIndex(panel.filter.findData("missing"))
        self.assertTrue(panel.table.isRowHidden(0))
        self.assertFalse(panel.table.isRowHidden(1))
        self.assertIsNone(panel._selected_addon_id())
        self.assertFalse(panel.update_button.isEnabled())
        panel._done("github", [
            VersionCheck("JaegerRP", "1.0", "1.1", "development", "Update verfügbar", "Test"),
        ])
        self.assertIn("1 Updates erkannt", panel.summary.text())
        panel.select_updates_button.click()
        self.assertFalse(panel.table.isRowHidden(0))
        self.assertTrue(panel.table.isRowHidden(1))
        self.assertEqual(panel._selected_addon_ids(), ["JaegerRP"])
        panel.channel.setCurrentIndex(0)
        self.assertEqual(panel.filter.currentData(), "all")
        self.assertIn("noch nicht geprüft", panel.summary.text())
        self.assertFalse(panel.select_updates_button.isEnabled())

    def test_character_navigation_uses_same_client(self):
        from user_addon_manager_gui import UserAddonManagerPanel
        studio = self.studio()
        studio.set_view_mode(USER)
        with patch.object(UserAddonManagerPanel, "_start"):
            studio.open_user_addon_manager()
            panel = studio.user_addons_panel
            a = self.candidate("A")
            panel._done("discover", [a])
            panel.installations.setCurrentIndex(0)
        with patch.object(studio.personal_workspace, "open_client", return_value=True) as open_client:
            panel.character_texts_button.click()
        open_client.assert_called_once_with(a.client_root)
        self.assertIs(studio.workspace_stack.currentWidget(), studio.workspaces)
        self.assertIs(studio.workspaces.currentWidget(), studio.personal_workspace)
        self.assertEqual(studio.personal_workspace.section, "characters")
        self.assertTrue(studio.user_navigation.characters.isChecked())

    def test_expert_modal_uses_same_panel_and_guards_close(self):
        from user_addon_manager_gui import UserAddonManagerDialog, UserAddonManagerPanel
        dialog = UserAddonManagerDialog(auto_discover=False)
        self.addCleanup(dialog.close)
        self.assertIsInstance(dialog.panel, UserAddonManagerPanel)
        dialog.panel._reviewing = True
        try:
            with patch.object(dialog.panel, "discard_prepared") as discard:
                dialog.reject()
                discard.assert_not_called()
        finally:
            dialog.panel._reviewing = False
        with patch.object(dialog.panel, "discard_prepared") as discard:
            dialog.reject()
            discard.assert_called_once()

    def test_worker_cleanup_is_deferred_during_result_dialog(self):
        panel = self.panel()
        panel.thread = Mock()
        original_thread = panel.thread
        panel._operation = "local"
        def nested_result(operation, results):
            self.assertEqual(operation, "local")
            panel._cleanup()
            self.assertIs(panel.thread, original_thread)
            self.assertTrue(panel.navigation_blocked())
        with patch.object(panel, "_done", side_effect=nested_result):
            panel._on_done([])
        original_thread.wait.assert_called_once()
        original_thread.deleteLater.assert_called_once()
        self.assertIsNone(panel.thread)
        self.assertFalse(panel.navigation_blocked())

    def test_scan_worker_finishes_before_cleanup(self):
        panel = self.panel(embedded=True)
        candidate = self.candidate("A")
        for result in ([candidate], RuntimeError("scan failed")):
            with self.subTest(result=result), \
                    patch("user_addon_manager_gui.load_paths", return_value=[]), \
                    patch("user_addon_manager_gui.discover_wow_installations") as discover:
                if isinstance(result, Exception):
                    discover.side_effect = result
                else:
                    discover.return_value = result
                panel._start("discover")
                worker = panel.worker
                for _ in range(500):
                    if not panel.navigation_blocked():
                        break
                    QTest.qWait(20)
                self.assertFalse(panel.navigation_blocked())
                self.assertIsNone(panel.thread)
                self.assertIsNone(panel.worker)
                self.assertFalse(isValid(worker))
                if isinstance(result, Exception):
                    self.assertIn("scan failed", panel.status.text())
                else:
                    self.assertEqual(panel.candidates, result)


if __name__ == "__main__":
    unittest.main()
