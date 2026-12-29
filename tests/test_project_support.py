"""Reviewed public links and a quiet, explicit external-browser handoff."""
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from project_support import SUPPORT_LINKS, SupportLink

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    import project_support_dialog as ui


class SupportLinksTests(unittest.TestCase):
    def test_support_links_are_canonical_and_unique(self):
        links = [link for link in SUPPORT_LINKS if link.label == "Amazon-Wunschliste"]
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].url, "https://www.amazon.de/hz/wishlist/ls/29KQ4RBSWTMXE")
        paypal = [link for link in SUPPORT_LINKS if link.label == "PayPal.Me"]
        self.assertEqual(len(paypal), 1)
        self.assertEqual(paypal[0].url, "https://www.paypal.me/RPTextStudio")
        self.assertEqual(len({link.label for link in SUPPORT_LINKS}), len(SUPPORT_LINKS))
        self.assertEqual(len({link.url for link in SUPPORT_LINKS}), len(SUPPORT_LINKS))
        for link in SUPPORT_LINKS:
            parts = urlsplit(link.url)
            self.assertEqual(parts.scheme, "https")
            self.assertFalse(parts.query or parts.fragment)
            self.assertIsNone(parts.username)

    def test_no_insecure_or_tracking_links(self):
        for url in ("http://example.test/", "file:///tmp/x", "https://user@example.test/",
                    "https://example.test/?ref=tracking", "https://example.test/#fragment",
                    "https://example.test:444/", "https://example.test/a b",
                    "https:///no-host"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                SupportLink("Test", url)


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class ProjectSupportDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_dialog_only_opens_exact_link_on_click(self):
        with patch.object(ui.QDesktopServices, "openUrl", return_value=True) as open_url:
            dialog = ui.ProjectSupportDialog()
            self.addCleanup(dialog.deleteLater)
            self.assertEqual(len(dialog.buttons), len(SUPPORT_LINKS))
            open_url.assert_not_called()
            for button, link in zip(dialog.buttons, SUPPORT_LINKS):
                button.click()
                self.assertEqual(open_url.call_args.args[0].toString(), link.url)
            self.assertEqual(open_url.call_count, len(SUPPORT_LINKS))
            dialog.open_link(SupportLink("Andere Seite", "https://example.test/"))
            self.assertEqual(open_url.call_count, len(SUPPORT_LINKS))

    def test_failed_browser_handoff(self):
        dialog = ui.ProjectSupportDialog()
        self.addCleanup(dialog.deleteLater)
        with patch.object(ui.QDesktopServices, "openUrl", return_value=False):
            dialog.buttons[0].click()
        self.assertIn("Browser konnte nicht geöffnet", dialog.status.text())

    def test_menu_action_is_manual_and_opens_dialog(self):
        from main import Studio
        with patch("app_update_dialog.startup_check_supported", return_value=False), \
                patch("main.ProjectSupportDialog") as support:
            studio = Studio()
            self.addCleanup(studio.deleteLater)
            support.assert_not_called()
            menus = [action.menu() for action in studio.menuBar().actions() if action.text() == "Hilfe"]
            self.assertEqual(len(menus), 1)
            self.assertIn(studio.support_action, menus[0].actions())
            studio.support_action.trigger()
            support.assert_called_once_with(studio)
            support.return_value.exec.assert_called_once()
            support.return_value.deleteLater.assert_called_once()


if __name__ == "__main__":
    unittest.main()
