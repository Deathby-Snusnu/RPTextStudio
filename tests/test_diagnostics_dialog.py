"""Offscreen Qt checks for explicit probes, report copy and worker lifetime."""
from pathlib import Path
import time
import threading
import unittest
from unittest.mock import patch

import diagnostics as d
from wow_detection import WoWInstallation

try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QThread
except ImportError:
    QApplication = None

if QApplication is not None:
    import diagnostics_dialog as ui


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class DialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        client = WoWInstallation(Path("PRIVATE_LOCAL_PATH"), Path("PRIVATE_LOCAL_PATH/Interface/AddOns"),
                                 "classic", "SECRET", "hoch", (), (), True)
        status = d.LocalStatus("classic", "hoch", "16001", "Kein WoW-Client erkannt",
                               "OpenAI", "Konfiguriert", "Verfügbar",
                               (("JaegerRP", "Installiert", "1.2.3", "16001", "Nicht verifiziert"),),
                               "Lokale Katalog-AddOns geprüft")
        self.scan = d.LocalScan((client,), client, status)

    def wait(self, condition):
        until = time.monotonic() + 5
        while not condition():
            self.app.processEvents()
            if time.monotonic() > until:
                self.fail("Zeitlimit für Qt-Worker überschritten")
            time.sleep(.005)
        self.app.processEvents()

    def create(self):
        dialog = ui.DiagnosticsDialog()
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(lambda: self.wait(lambda: dialog.worker is None))
        self.wait(lambda: dialog.scan is not None and dialog.worker is None)
        return dialog

    def test_metadata_only_after_confirmation_and_copy(self):
        with patch.object(d, "scan_local", return_value=self.scan) as scan, \
                patch.object(d, "probe_app", return_value="Update verfügbar (Release 2.7.0)") as app, \
                patch.object(d, "probe_addon", return_value="Versionsgleich (Release 1.2.3)") as addon, \
                patch.object(d, "probe_model", return_value="Metadaten zugänglich") as model:
            dialog = self.create()
            scan.assert_called_once()
            for probe in (app, addon, model):
                probe.assert_not_called()
            self.assertIn("PRIVATE_LOCAL_PATH", dialog.clients.currentText())
            self.assertNotIn("PRIVATE_LOCAL_PATH", dialog.report.toPlainText())
            with patch.object(dialog, "_confirm", return_value=False):
                dialog.app_check.click()
                dialog.addon_check.click()
                dialog.ai_check.click()
            for probe in (app, addon, model):
                probe.assert_not_called()
            with patch.object(dialog, "_confirm", return_value=True):
                for button in (dialog.app_check, dialog.addon_check, dialog.ai_check):
                    button.click()
                    self.wait(lambda: dialog.worker is None)
            app.assert_called_once_with()
            addon.assert_called_once_with(self.scan.selected.client_root, "JaegerRP")
            model.assert_called_once_with("OpenAI")
            self.assertIn("Versionsgleich", dialog.report.toPlainText())
            self.assertIn("Update verfügbar", dialog.report.toPlainText())
            dialog.copy.click()
            self.assertEqual(self.app.clipboard().text(), dialog.report.toPlainText())
            dialog.refresh.click()
            self.wait(lambda: dialog.worker is None)
            self.assertNotIn("Versionsgleich", dialog.report.toPlainText())
            self.assertNotIn("Metadaten zugänglich", dialog.report.toPlainText())

    def test_busy_close_waits_and_no_callbacks_after_close(self):
        gate = threading.Event()
        with patch.object(d, "scan_local", return_value=self.scan):
            dialog = self.create()
        try:
            dialog.show()
            with patch.object(d, "probe_app", side_effect=lambda: gate.wait(3) and "Test"), \
                    patch.object(dialog, "_confirm", return_value=True):
                dialog.app_check.click()
                self.assertIsNotNone(dialog.worker)
                self.assertFalse(dialog.ai_check.isEnabled())
                dialog.reject()
                self.assertTrue(dialog.isVisible())
                gate.set()
                self.wait(lambda: dialog.worker is None)
                self.assertFalse(dialog.isVisible())
                self.assertEqual(dialog.app_status, d.NOT_CHECKED)
        finally:
            gate.set()

    def test_help_menu_opens_dialog(self):
        from main import Studio
        with patch("app_update_dialog.startup_check_supported", return_value=False), \
                patch("main.DiagnosticsDialog") as mocked:
            studio = Studio()
            self.addCleanup(studio.deleteLater)
            mocked.assert_not_called()
            menu = next(a.menu() for a in studio.menuBar().actions() if a.text() == "Hilfe")
            action = next(a for a in menu.actions() if a.text() == "Status und Diagnose…")
            action.trigger()
            mocked.assert_called_once_with(studio, app_result=studio.app_updates.result)
            mocked.return_value.exec.assert_called_once()
            mocked.return_value.deleteLater.assert_called_once()


if __name__ == "__main__":
    unittest.main()
