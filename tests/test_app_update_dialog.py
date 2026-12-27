"""Offscreen update UI tests; no actual GitHub request or executable launch."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QApplication, QMainWindow, QDialog, QMessageBox
except ImportError:
    QApplication = None

from app_updates import ReleaseCheck, UpdateCheckError, RELEASES_URL
from app_update_download import StagedUpdate
from update_trust import UpdateTrustError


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

    def signed_release(self):
        self.controller.result = ReleaseCheck("2.6.1", "2.7.0", "Neue Version", 50_000_000, True)
        return StagedUpdate(Path(self.tmp.name), "2.7.0", "a" * 40)

    def test_download_disabled_without_key_or_signed_assets(self):
        self.signed_release()
        with patch.object(self.ui, "startup_check_supported", return_value=True), \
             patch.object(self.ui, "trust_configured", return_value=False), \
             patch.object(self.ui, "UpdateDownloadWorker") as worker:
            self.dialog.refresh()
            self.assertFalse(self.dialog.download.isEnabled())
            self.controller.start_download()
            worker.assert_not_called()
        with patch.object(self.ui, "startup_check_supported", return_value=True), \
             patch.object(self.ui, "trust_configured", return_value=True), \
             patch.object(self.ui, "UpdateDownloadWorker") as worker:
            self.controller.result = ReleaseCheck("2.6.1", "2.7.0", "", 50_000_000, False)
            self.dialog.refresh()
            self.assertFalse(self.dialog.download.isEnabled())
            self.controller.start_download()
            worker.assert_not_called()

    def test_explicit_download_then_staged_no_automatic_install(self):
        staged = self.signed_release()
        with patch.object(self.ui, "startup_check_supported", return_value=True), \
             patch.object(self.ui, "trust_configured", return_value=True), \
             patch.object(self.ui, "UpdateDownloadWorker") as factory, \
             patch.object(self.window, "close") as close:
            self.dialog.refresh()
            self.assertTrue(self.dialog.download.isEnabled())
            factory.assert_not_called()
            self.dialog.download.click()
            factory.assert_called_once()
            worker = factory.return_value
            worker.result, worker.error, worker.cancelled = staged, "", False
            self.assertTrue(self.controller.downloading)
            self.controller.start_download()
            factory.assert_called_once()
            self.controller._download_finished()
            self.assertIs(self.controller.staged, staged)
            self.assertTrue(self.dialog.install.isEnabled())
            self.assertIn("erfolgreich geprüft", self.dialog.status.text())
            self.assertIsNone(self.controller.take_approved_update())
            close.assert_not_called()

    def test_cancelled_download_discards_even_if_worker_finished_successfully(self):
        staged = self.signed_release()
        worker = Mock(result=staged, error="", cancelled=False)
        self.controller.worker = worker
        self.controller.worker_kind = "download"
        with patch.object(self.ui, "discard_staged", return_value=True) as discard:
            self.controller.cancel_download()
            worker.cancel.assert_called_once()
            self.controller._download_finished()
            discard.assert_called_once_with(staged)
        self.assertIsNone(self.controller.staged)
        self.assertIn("abgebrochen", self.controller.error)

    def test_close_cancels_download_and_defers_shutdown(self):
        staged = self.signed_release()
        worker = Mock(result=staged, error="", cancelled=False)
        self.controller.worker = worker
        self.controller.worker_kind = "download"
        self.assertTrue(self.controller.defer_close())
        worker.cancel.assert_called_once()
        with patch.object(self.ui, "discard_staged", return_value=True), \
             patch.object(self.ui.QTimer, "singleShot") as schedule:
            self.controller._download_finished()
            schedule.assert_called_once()
        self.assertIsNone(self.controller.staged)

    def test_unsaved_work_and_other_dialogs_block_installer(self):
        self.controller.staged = self.signed_release()
        with patch.object(self.ui, "startup_check_supported", return_value=True), \
             patch.object(self.ui, "trust_configured", return_value=True), \
             patch.object(self.ui.QMessageBox, "question") as question:
            self.window.changes = {"unsaved": True}
            self.controller.request_install()
            self.assertIn("speichere", self.controller.error)
            self.window.changes = {}
            self.window.links_dirty = True
            self.controller.request_install()
            self.assertIn("speichere", self.controller.error)
            self.window.links_dirty = False
            other = QDialog(self.window)
            other.show()
            try:
                self.controller.request_install()
                self.assertIn("andere", self.controller.error)
            finally:
                other.close()
            question.assert_not_called()
        self.assertIsNone(self.controller.take_approved_update())

    def test_install_requires_consent_and_real_close_approval(self):
        staged = self.signed_release()
        self.controller.staged = staged
        with patch.object(self.ui, "startup_check_supported", return_value=True), \
             patch.object(self.ui, "trust_configured", return_value=True), \
             patch.object(self.ui.QMessageBox, "question", side_effect=[
                 QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]), \
             patch.object(self.window, "close", side_effect=self.controller.approve_close_for_install) as close:
            self.controller.request_install()
            close.assert_not_called()
            self.controller.request_install()
            close.assert_called_once()
        self.assertIs(self.controller.take_approved_update(), staged)
        self.assertIsNone(self.controller.take_approved_update())

    def test_denied_close_and_normal_close_never_launch(self):
        staged = self.signed_release()
        self.controller.staged = staged
        with patch.object(self.ui, "startup_check_supported", return_value=True), \
             patch.object(self.ui, "trust_configured", return_value=True), \
             patch.object(self.ui.QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), \
             patch.object(self.window, "close", return_value=False):
            self.controller.request_install()
        self.assertIsNone(self.controller.take_approved_update())
        self.assertFalse(self.controller.install_requested)
        with patch.object(self.ui, "discard_staged", return_value=True) as discard:
            self.controller.close_without_install()
            discard.assert_called_once_with(staged)
        self.assertIsNone(self.controller.staged)

    def test_download_worker_passes_cancellation_and_progress(self):
        staged = self.signed_release()
        worker = self.ui.UpdateDownloadWorker(staged.version)
        with patch.object(self.ui, "stage_update", return_value=staged) as download:
            worker.run()
            self.assertIs(worker.result, staged)
            callback = download.call_args.kwargs["cancel"]
            self.assertFalse(callback())
            worker.cancel()
            self.assertTrue(callback())

    def test_actual_studio_close_event_blocks_dirty_work_then_approves_clean(self):
        import main
        from PySide6.QtGui import QCloseEvent
        with patch.object(self.ui, "startup_check_supported", return_value=False):
            studio = main.Studio()
        controller = studio.app_updates
        controller.result = ReleaseCheck("2.6.1", "2.7.0", "", 100, True)
        controller.staged = StagedUpdate(Path(self.tmp.name), "2.7.0", "a" * 40)
        controller.install_requested = True
        studio.changes = {"unsaved": True}
        with patch.object(self.ui, "startup_check_supported", return_value=True), \
             patch.object(self.ui, "trust_configured", return_value=True), \
             patch.object(studio, "maybe_save") as ordinary_save:
            event = QCloseEvent()
            studio.closeEvent(event)
            self.assertFalse(event.isAccepted())
            self.assertFalse(controller.install_requested)
            self.assertIsNone(controller.take_approved_update())
            studio.changes = {}
            controller.install_requested = True
            event = QCloseEvent()
            studio.closeEvent(event)
            self.assertTrue(event.isAccepted())
            self.assertIsNotNone(controller.take_approved_update())
            ordinary_save.assert_not_called()
        studio.close()

    def test_main_event_loop_finishes_before_launch_and_failure_reopens(self):
        import main
        from contextlib import contextmanager
        staged = self.signed_release()
        calls = []
        @contextmanager
        def mutex():
            calls.append("mutex enter")
            yield
            calls.append("mutex exit")
        window = Mock()
        app = Mock()
        def execute():
            calls.append("event loop finished")
            return 0
        app.exec.side_effect = execute
        window.app_updates.take_approved_update.side_effect = [staged, None]
        def launch(_stage):
            calls.append("launch")
            raise UpdateTrustError("Start fehlgeschlagen.")
        with patch.object(main, "Studio", return_value=window), \
             patch.object(main, "running_app_mutex", side_effect=mutex), \
             patch.object(main, "launch_verified_installer", side_effect=launch) as start:
            self.assertEqual(main.run_studio(app, ["rptextstudio"]), 0)
            start.assert_called_once_with(staged)
        self.assertEqual(calls, ["mutex enter", "event loop finished", "mutex exit", "launch",
                                 "mutex enter", "event loop finished", "mutex exit"])
        self.assertEqual(window.show.call_count, 2)
        window.app_updates.launch_failed.assert_called_once_with(staged, "Start fehlgeschlagen.")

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
