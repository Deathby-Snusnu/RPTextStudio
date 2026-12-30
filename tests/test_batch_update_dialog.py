"""Offscreen smoke checks for the joint update review and channel-specific selection."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

try:
    from PySide6.QtWidgets import QApplication, QDialog, QTableWidget, QDialogButtonBox
except ImportError:
    QApplication = None

from github_updates import VersionCheck
from user_addon_manager import InstalledAddon
from wow_client_profiles import ClientProfile


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class BatchUpdateDialogTests(unittest.TestCase):
    def setUp(self):
        from user_addon_manager_gui import UserAddonManagerPanel
        self.app = QApplication.instance() or QApplication([])
        self.target = Path("test-client") / "Interface" / "AddOns"
        self.profile = ClientProfile(Path("test-client"), "forever", "16001", "manual")
        self.dlg = UserAddonManagerPanel(auto_discover=False)
        self.addCleanup(self.dlg.close)
        self.dlg.candidates = [SimpleNamespace(addons_path=self.target, client_root=self.profile.client_root)]
        self.dlg.installations.blockSignals(True)
        self.dlg.installations.addItem("Test")
        self.dlg.installations.setCurrentIndex(0)
        self.dlg.installations.blockSignals(False)
        self.dlg._done("local", [
            InstalledAddon("JaegerRP", "1.0", "16001", "Installiert"),
            InstalledAddon("HexerRP", "1.0", "16001", "Installiert"),
            InstalledAddon("PaladinRP", None, None, "Nicht installiert"),
        ])
        self.dlg._done("github", [
            VersionCheck("HexerRP", "1.0", "1.1", "development", "Update verfügbar", "Test"),
            VersionCheck("JaegerRP", "1.0", "1.1", "development", "Update verfügbar", "Test"),
            VersionCheck("PaladinRP", None, "1.1", "development", "Nicht installiert", "Test"),
        ])
        self.dlg._set_busy(False)

    def test_select_known_updates_and_prepare(self):
        self.assertTrue(self.dlg.select_updates_button.isEnabled())
        self.dlg.select_updates_button.click()
        self.assertEqual(set(self.dlg._selected_addon_ids()), {"JaegerRP", "HexerRP"})
        self.assertTrue(self.dlg.batch_update_button.isEnabled())
        with patch("user_addon_manager_gui.get_profile", return_value=self.profile), \
                patch.object(self.dlg, "_start") as start:
            self.dlg.batch_update_button.click()
        self.assertEqual(start.call_args.args, ("prepare_updates",))
        self.assertEqual(set(start.call_args.kwargs["selected_names"]), {"JaegerRP", "HexerRP"})
        self.dlg.channel.setCurrentIndex(0)
        self.assertFalse(self.dlg.select_updates_button.isEnabled())
        self.assertEqual(self.dlg.table.item(0, 3).text(), "Noch nicht geprüft")

    def test_review_cancel_and_review_accept(self):
        def entry(name, ready):
            return SimpleNamespace(
                package=SimpleNamespace(name=name, version="1.1", commit="a" * 40),
                plan=SimpleNamespace(new_files=(), original_overwrites=("core.lua",),
                                     toc_changed=True, protected=() if ready else ("text.lua",)),
                installed_version="1.0", reason="" if ready else "Geschützte Dateien – einzeln prüfen")
        good, bad = entry("JaegerRP", True), entry("HexerRP", False)
        batch = SimpleNamespace(ready=(good,), entries=(good, bad), target=self.target,
                                profile=self.profile, channel="development")

        def reject_review(dialog):
            table = dialog.findChild(QTableWidget)
            self.assertEqual(table.rowCount(), 2)
            self.assertEqual(table.item(0, 5).text(), "Wird aktualisiert")
            self.assertIn("Geschützte", table.item(1, 5).text())
            return QDialog.Rejected

        self.dlg.update_batch = batch
        with patch("user_addon_manager_gui.get_profile", return_value=self.profile), \
                patch.object(QDialog, "exec", reject_review), \
                patch("user_addon_manager_gui.discard_updates") as discard, \
                patch.object(self.dlg, "_start") as start:
            self.dlg._review_batch_update()
            start.assert_not_called()
            discard.assert_called_once_with(batch)
        self.assertIsNone(self.dlg.update_batch)

        def accept_review(dialog):
            box = dialog.findChild(QDialogButtonBox)
            self.assertIn("1 AddOns", box.button(QDialogButtonBox.Ok).text())
            return QDialog.Accepted

        def start_worker(operation, **kwargs):
            self.dlg._operation = operation
            self.dlg.thread = SimpleNamespace()
        self.dlg.update_batch = batch
        try:
            with patch("user_addon_manager_gui.get_profile", return_value=self.profile), \
                    patch.object(QDialog, "exec", accept_review), \
                    patch("user_addon_manager_gui.discard_updates") as discard, \
                    patch.object(self.dlg, "_start", side_effect=start_worker) as start:
                self.dlg._review_batch_update()
                start.assert_called_once_with("install_updates", staging_target=batch)
                discard.assert_not_called()
        finally:
            self.dlg.thread = self.dlg._operation = self.dlg.update_batch = None


if __name__ == "__main__":
    unittest.main()
