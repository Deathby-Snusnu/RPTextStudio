"""Offscreen relationship suggestion, cancellation and staging only."""
import json
import unittest
from threading import Event
from unittest.mock import patch

try:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_relationship_suggestion_dialog import RelationshipSuggestionDialog
    from character_relationships_dialog import RelationshipDialog
    from character_profiles import CharacterProfile
    from character_contacts import book_path
    from character_generation_openai import OpenAIProvider

from test_character_collection import Fixture, SOURCE


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class SuggestionDialogTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self):
        contact = CharacterProfile("Mira", race="Zwerg", lore="private Lore")
        dlg = RelationshipSuggestionDialog(self.profile, contact, "Bisherige Beziehung")
        self.addCleanup(dlg.deleteLater)
        dlg.provider_control.kind.setCurrentIndex(0)
        dlg.provider_control.key.setText("test-key")
        dlg.provider_control.model.setText("test-model")
        return dlg

    def wait_worker(self, dlg):
        if dlg.worker is not None:
            loop = QEventLoop()
            dlg.worker.finished.connect(loop.quit)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
        self.assertIsNone(dlg.worker)

    def test_no_request_without_explicit_fields_or_consent(self):
        dlg = self.dialog()
        self.assertFalse(any(b.isChecked() for b in dlg.main_fields.values()))
        self.assertFalse(any(b.isChecked() for b in dlg.contact_fields.values()))
        self.assertFalse(dlg.include_existing.isChecked())
        with patch.object(dlg, "_preview", return_value=False) as preview, \
                patch.object(OpenAIProvider, "__call__") as provider:
            dlg.preview_and_request()
            preview.assert_not_called()
            dlg.main_fields["race"].setChecked(True)
            dlg.preview_and_request()
            preview.assert_called_once()
            provider.assert_not_called()
        self.assertIsNone(dlg.worker)
        self.assertFalse(dlg.accept_button.isEnabled())

    def test_approved_request_edit_and_accept(self):
        dlg = self.dialog()
        dlg.main_fields["race"].setChecked(True)
        dlg.contact_fields["lore"].setChecked(True)
        with patch.object(dlg, "_preview", return_value=True) as preview, \
                patch.object(OpenAIProvider, "__call__", return_value='{"relationship":"Freundliche Rivalität."}') as provider:
            dlg.preview_and_request()
            self.wait_worker(dlg)
            provider.assert_called_once_with(preview.call_args.args[0])
        request = preview.call_args.args[0]
        self.assertNotIn("Bisherige Beziehung", request.input_json)
        self.assertNotIn(self.profile.lore, request.input_json)
        self.assertIn("private Lore", request.input_json)
        self.assertTrue(dlg.accept_button.isEnabled())
        dlg.edit.setPlainText("x"*601)
        self.assertFalse(dlg.accept_button.isEnabled())
        dlg.edit.setPlainText("Vorsichtige Freundschaft.")
        dlg.accept_draft()
        self.assertEqual(dlg.accepted_text, "Vorsichtige Freundschaft.")
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_failed_result_not_usable(self):
        dlg = self.dialog()
        dlg.include_existing.setChecked(True)
        with patch.object(dlg, "_preview", return_value=True), \
                patch.object(OpenAIProvider, "__call__", return_value='{}'):
            dlg.preview_and_request()
            self.wait_worker(dlg)
        self.assertFalse(dlg.accept_button.isEnabled())
        self.assertIsNone(dlg.accepted_text)

    def test_cancel_does_not_allow_late_success(self):
        dlg = self.dialog()
        dlg.include_existing.setChecked(True)
        release = Event()
        self.addCleanup(release.set)
        def fake(_):
            release.wait(3)
            return '{"relationship":"Freunde."}'
        with patch.object(dlg, "_preview", return_value=True), \
                patch.object(OpenAIProvider, "__call__", side_effect=fake):
            dlg.preview_and_request()
            dlg.reject()
            release.set()
            self.wait_worker(dlg)
        self.assertFalse(dlg.accept_button.isEnabled())
        self.assertEqual(dlg.edit.toPlainText(),"")
        self.assertIn("abgebrochen",dlg.status.text())

    def test_parent_only_transfers_explicit_draft(self):
        directory = self.root / "profiles"
        dlg = RelationshipDialog(self.character,self.profile,profile_directory=directory)
        self.addCleanup(dlg.deleteLater)
        self.assertFalse(dlg.suggest_button.isEnabled())
        contact = CharacterProfile("Mira", race="Zwerg")
        dlg.set_loaded(contact,relationship="Original",selected_fields=("race",))
        self.assertTrue(dlg.suggest_button.isEnabled())
        self.assertFalse(book_path(self.character,directory).exists())
        with patch("character_relationship_suggestion_dialog.RelationshipSuggestionDialog") as modal:
            modal.return_value.exec.return_value = QDialog.Rejected
            dlg.suggest_relationship()
            self.assertEqual(dlg.relation.text(),"Original")
            modal.return_value.exec.return_value = QDialog.Accepted
            modal.return_value.accepted_text = "Überprüfter Vorschlag."
            dlg.suggest_relationship()
            self.assertEqual(dlg.relation.text(),"Überprüfter Vorschlag.")
        self.assertEqual(dlg.records,[])
        self.assertEqual(dlg.items,[])
        self.assertTrue(dlg.fields["race"].isChecked())
        self.assertFalse(book_path(self.character,directory).exists())
        self.assertEqual(self.path.read_bytes(),SOURCE)
        dlg.save_current()
        self.assertEqual(len(dlg.records),1)
        self.assertFalse(book_path(self.character,directory).exists())
        dlg.accept_selection()
        self.assertTrue(book_path(self.character,directory).exists())


if __name__ == "__main__":
    unittest.main()
