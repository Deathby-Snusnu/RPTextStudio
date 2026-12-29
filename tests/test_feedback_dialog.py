"""Offscreen feedback review, explicit browser handoff and clipboard/export."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    import feedback_dialog as ui
    from feedback import ISSUES_URL, markdown, template_url


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class FeedbackDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self):
        dlg = ui.FeedbackDialog()
        self.addCleanup(dlg.deleteLater)
        return dlg

    def fill(self, dlg):
        dlg.title_edit.setText("Test & Fehler")
        dlg.description.setPlainText("Beim Öffnen: äöü? + #")
        dlg.steps.setPlainText("1. Projekt öffnen")

    def test_no_browser_without_review_and_edit_invalidates_review(self):
        with patch.object(ui.QDesktopServices, "openUrl", return_value=True) as open_url:
            dlg = self.dialog()
            self.assertFalse(dlg.browse.isEnabled())
            self.assertFalse(dlg.technical.isChecked())
            self.fill(dlg)
            self.assertIn("Projekt öffnen", dlg.preview.toPlainText())
            dlg.open_draft()
            open_url.assert_not_called()
            dlg.confirm.setChecked(True)
            self.assertTrue(dlg.browse.isEnabled())
            dlg.title_edit.setText("Neu")
            self.assertFalse(dlg.confirm.isChecked())
            self.assertFalse(dlg.browse.isEnabled())
            dlg.confirm.setChecked(True)
            draft = dlg.draft
            dlg.browse.click()
            open_url.assert_called_once()
            decoded = urlsplit(bytes(open_url.call_args.args[0].toEncoded()).decode("ascii"))
            self.assertEqual(parse_qs(decoded.query)["body"], [draft.body])
            self.assertEqual(parse_qs(decoded.query)["title"], [draft.title])
            self.assertFalse(dlg.confirm.isChecked())
            self.assertIn("selbst veröffentlichen", dlg.status.text())

    def test_categories_hide_and_exclude_bug_fields(self):
        dlg = self.dialog()
        self.fill(dlg)
        dlg.category.setCurrentIndex(dlg.category.findData("feature"))
        self.assertNotIn("Projekt öffnen", dlg.preview.toPlainText())
        self.assertEqual(dlg.draft.category,"feature")
        self.assertIn("Funktionswunsch", dlg.preview.toPlainText())
        dlg.technical.setChecked(True)
        self.assertIn("Betriebssystem", dlg.preview.toPlainText())
        self.assertFalse(dlg.confirm.isChecked())

    def test_long_text_template_only_and_explicit_blank_open(self):
        dlg = self.dialog()
        self.fill(dlg)
        dlg.description.setPlainText("ä"*3000)
        self.assertIsNone(dlg.url)
        self.assertIn("zu lang", dlg.status.text())
        with patch.object(ui.QDesktopServices, "openUrl", return_value=True) as open_url:
            dlg.confirm.setChecked(True)
            dlg.open_draft()
            self.assertEqual(bytes(open_url.call_args.args[0].toEncoded()).decode("ascii"),
                             template_url("bug"))
            dlg.open_blank_template()
            self.assertEqual(bytes(open_url.call_args.args[0].toEncoded()).decode("ascii"),
                             template_url("bug"))
            dlg.open_issues()
            self.assertEqual(open_url.call_args.args[0].toString(), ISSUES_URL)

    def test_copy_and_export_only_local_and_cancel_export(self):
        dlg = self.dialog()
        self.fill(dlg)
        with patch.object(ui.QDesktopServices, "openUrl") as open_url, \
                patch.object(ui.QApplication, "clipboard") as clipboard:
            dlg.copy_title_text()
            clipboard.return_value.setText.assert_called_with(dlg.draft.title)
            dlg.copy_body_text()
            clipboard.return_value.setText.assert_called_with(dlg.draft.body)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp).resolve()/"feedback.md"
                with patch.object(ui.QFileDialog, "getSaveFileName", return_value=("", "")):
                    dlg.export_draft()
                    self.assertFalse(path.exists())
                with patch.object(ui.QFileDialog, "getSaveFileName", return_value=(str(path),"")):
                    dlg.export_draft()
                    self.assertEqual(path.read_text(encoding="utf-8"), markdown(dlg.draft))
                    dlg.export_draft()
                    self.assertIn("Export nicht möglich", dlg.status.text())
            open_url.assert_not_called()

    def test_secret_warning_blocks_handoff_and_browser_failure_has_feedback(self):
        dlg = self.dialog()
        self.fill(dlg)
        dlg.description.setPlainText("sk-"+"a"*32)
        self.assertIsNone(dlg.draft)
        self.assertFalse(dlg.confirm.isEnabled())
        self.assertFalse(dlg.browse.isEnabled())
        self.assertIn("Zugangsdaten",dlg.status.text())
        self.fill(dlg)
        dlg.confirm.setChecked(True)
        with patch.object(ui.QDesktopServices, "openUrl", return_value=False):
            dlg.open_draft()
        self.assertIn("Browser konnte nicht geöffnet",dlg.status.text())
        self.assertFalse(dlg.confirm.isChecked())

    def test_studio_help_menu_action_opens_dialog(self):
        from main import Studio
        with patch("app_update_dialog.startup_check_supported", return_value=False):
            studio = Studio()
        self.addCleanup(studio.deleteLater)
        menus = [action.menu() for action in studio.menuBar().actions() if action.text() == "Hilfe"]
        self.assertEqual(len(menus),1)
        self.assertIn(studio.feedback_action, menus[0].actions())
        with patch("main.FeedbackDialog") as feedback:
            studio.feedback_action.trigger()
            feedback.assert_called_once_with(studio)
            feedback.return_value.exec.assert_called_once()
            feedback.return_value.deleteLater.assert_called_once()


if __name__ == "__main__":
    unittest.main()
