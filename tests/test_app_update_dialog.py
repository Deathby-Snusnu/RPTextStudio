"""Offscreen update UI tests; no actual GitHub request or executable launch."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QApplication, QMainWindow
except ImportError:
    QApplication = None

from app_updates import ReleaseCheck, UpdateCheckError, RELEASES_URL


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class AppUpdateDialogTests(unittest.TestCase):
    def setUp(self):
        import app_update_dialog as ui
        self.ui = ui
        self.app = QApplication.instance() or QApplication([])
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = QSettings(str(Path(self.tmp.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.window = QMainWindow()
        self.action = QAction(ui.CHECK_LABEL, self.window)
        with patch.object(ui, "startup_check_supported", return_value=False):
            self.controller = ui.AppUpdateController(self.window, self.action, self.settings)
            self.controller.dialog = ui.AppUpdateDialog(self.controller)
        self.dialog = self.controller.dialog
        self.addCleanup(self.window.close)
        self.addCleanup(self.dialog.close)

    def test_update_notice_and_plain_text_release_notes(self):
        self.controller.result = ReleaseCheck("2.6.1", "2.10.0", "<b>notes</b>", 50_000_000)
        self.controller._refresh_notice()
        self.dialog.refresh()
        self.assertIn("2.10.0", self.action.text())
        self.assertFalse(self.controller.notice.isHidden())
        self.assertIn("MiB", self.dialog.size_label.text())
        self.assertEqual(self.dialog.notes.toPlainText(), "<b>notes</b>")
        self.assertTrue(self.dialog.notes.isReadOnly())

    def test_no_downgrade_and_error_feedback(self):
        self.controller.result = ReleaseCheck("2.6.1", "2.5.0", "", None)
        self.controller._refresh_notice()
        self.dialog.refresh()
        self.assertTrue(self.controller.notice.isHidden())
        self.assertIn("Kein Downgrade", self.dialog.status.text())
        self.controller.result = None
        self.controller.error = "Netz nicht erreichbar."
        self.dialog.refresh()
        self.assertIn("Netz nicht erreichbar", self.dialog.status.text())

    def test_browser_only_after_explicit_action_and_fixed_url(self):
        self.controller.result = ReleaseCheck("2.6.1", "2.7.0", "", None)
        with patch.object(self.ui.QDesktopServices, "openUrl", return_value=True) as open_url:
            self.dialog.refresh()
            open_url.assert_not_called()
            self.dialog.browser.click()
            self.assertEqual(open_url.call_args.args[0].toString(), RELEASES_URL + "/tag/v2.7.0")

    def test_startup_preference_and_source_mode(self):
        self.assertFalse(self.controller.startup_enabled())
        self.assertFalse(self.dialog.startup.isEnabled())
        with patch.object(self.ui, "startup_check_supported", return_value=True):
            self.assertTrue(self.controller.startup_enabled())
            self.controller.set_startup_enabled(False)
            self.assertFalse(self.controller.startup_enabled())
            self.settings.sync()
            saved = QSettings(self.settings.fileName(), QSettings.Format.IniFormat)
            self.assertFalse(saved.value(self.ui.STARTUP_KEY, True, type=bool))

    def test_worker_success_and_failure(self):
        worker = self.ui.UpdateCheckWorker()
        result = ReleaseCheck("2.6.1", "2.7.0", "", None)
        with patch.object(self.ui, "check_for_update", return_value=result):
            worker.run()
        self.assertEqual(worker.result, result)
        failed = self.ui.UpdateCheckWorker()
        with patch.object(self.ui, "check_for_update", side_effect=UpdateCheckError("Offline")):
            failed.run()
        self.assertIsNone(failed.result)
        self.assertEqual(failed.error, "Offline")

    def test_worker_updates_controller_on_qt_event_loop(self):
        from PySide6.QtTest import QTest
        result = ReleaseCheck("2.6.1", "2.7.0", "Neue Version", 50_000_000)
        with patch.object(self.ui, "check_for_update", return_value=result) as check:
            self.controller.start_check()
            for _ in range(100):
                if not self.controller.busy:
                    break
                QTest.qWait(20)
            self.assertFalse(self.controller.busy)
            check.assert_called_once()
        self.assertEqual(self.controller.result, result)
        self.assertIn("2.7.0", self.action.text())
        self.assertEqual(self.dialog.notes.toPlainText(), "Neue Version")

    def test_no_parallel_requests_and_deferred_close(self):
        from unittest.mock import Mock
        worker = Mock()
        self.controller.worker = worker
        with patch.object(self.ui, "UpdateCheckWorker") as constructor:
            self.controller.start_check()
            constructor.assert_not_called()
        self.assertTrue(self.controller.defer_close())
        self.assertFalse(self.dialog.retry.isEnabled())
        worker.result, worker.error = None, "Offline"
        with patch.object(self.ui.QTimer, "singleShot") as schedule:
            self.controller._finished()
            schedule.assert_called_once()
        self.assertIsNone(self.controller.worker)
        self.assertTrue(self.dialog.retry.isEnabled())


if __name__ == "__main__":
    unittest.main()
