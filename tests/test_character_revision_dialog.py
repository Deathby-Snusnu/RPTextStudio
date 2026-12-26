"""Offscreen revision workflow without real API requests or Windows processes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

try:
    from PySide6.QtCore import QEventLoop, QTimer, Qt
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_profiles import CharacterProfile, load_profile, save_profile
    from character_revision_dialog import RevisionDialog, SEND, PROPOSAL, APPROVE
    from character_texts import Character, PersonalPool, inventory_from_bytes
    from character_texts_dialog import CharacterTextsDialog
from test_character_revision import ADDON, KEY, ORIGINALS, SOURCE


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class RevisionDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.character = Character(self.root / "client", "SECRET_ACCOUNT", "SECRET_REALM", "Alda")
        self.directory = self.root / "profiles"
        self.character.saved_variables.mkdir(parents=True)
        self.path = self.character.saved_variables / (ADDON + ".lua")
        self.path.write_bytes(SOURCE)
        self.pool = PersonalPool("deDE", KEY, "ziel", ORIGINALS)
        self.profile = CharacterProfile("Alda RP", race="Zwerg", lore="private Geschichte")
        save_profile(self.character, self.profile, load_profile(self.character, self.directory), self.directory)

    def dialog(self, *, profile=True):
        directory = self.directory if profile else self.root / "empty_profiles"
        dlg = RevisionDialog(self.character, ADDON, SOURCE, self.pool, profile_directory=directory)
        self.addCleanup(dlg.deleteLater)
        dlg.key.setText("fake-key")
        return dlg

    def wait_worker(self, dialog):
        if dialog.worker is not None:
            loop = QEventLoop()
            dialog.worker.finished.connect(loop.quit)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
        self.assertIsNone(dialog.worker)

    def fake_provider(self, request):
        self.assertNotIn("SECRET_", request.input_json)
        self.assertNotIn("private Geschichte", request.input_json)
        self.assertNotIn(ORIGINALS[2], request.input_json)
        replacement = {0: "%s, seid leise, %s.", 1: "*neigt den Kopf zu %s.*"}
        return json.dumps({"locale": request.locale, "key": request.key, "context": request.context,
                           "revisions": [{"index": r.index + 1, "text": replacement[r.index]}
                                         for r in request.rows]})

    def receive(self, dlg, indices=(0, 1)):
        for i in indices:
            dlg.table.item(i, SEND).setCheckState(Qt.Checked)
        with patch.object(dlg, "_preview", return_value=True),              patch("character_revision_dialog.OpenAIProvider.__call__", side_effect=self.fake_provider) as provider:
            dlg.preview_and_request()
            self.wait_worker(dlg)
            provider.assert_called_once()
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_initial_selection_and_cancel_disclosure(self):
        dlg = self.dialog()
        self.assertFalse(dlg.fields["name"].isChecked())
        self.assertFalse(dlg.fields["lore"].isChecked())
        self.assertFalse(dlg.request_button.isEnabled())
        self.assertFalse(dlg.apply_button.isEnabled())
        dlg.select_next()
        self.assertEqual(dlg.selected_indices(), (0, 1, 2))
        with patch.object(dlg, "_preview", return_value=False),              patch("character_revision_dialog.OpenAIProvider.__call__") as provider:
            dlg.preview_and_request()
            provider.assert_not_called()
        self.assertFalse(dlg.proposed_indices)
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_manual_edit_requires_reapproval_and_only_approved_line_saved(self):
        dlg = self.dialog()
        self.receive(dlg)
        self.assertEqual(dlg.proposed_indices, {0, 1})
        self.assertEqual(dlg.selected_indices(), ())
        self.assertEqual(dlg.approved_indices(), ())
        self.assertFalse(dlg.apply_button.isEnabled())
        dlg.table.item(0, APPROVE).setCheckState(Qt.Checked)
        dlg.table.item(0, PROPOSAL).setText("%s, leiser, %s.")
        self.assertFalse(dlg.apply_button.isEnabled())
        dlg.table.item(0, APPROVE).setCheckState(Qt.Checked)
        with (
            patch.object(dlg, "_confirm", return_value=True),
            patch("character_revision_dialog.PoolReviewDialog") as review,
            patch("character_text_edit.assert_wow_closed"),
        ):
            review.return_value.exec.return_value = QDialog.Accepted
            review.return_value.closed.isChecked.return_value = True
            dlg.apply_approved()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(dlg.backup.read_bytes(), SOURCE)
        result = next(p for p in inventory_from_bytes(self.path.read_bytes(), ADDON).pools
                      if (p.locale, p.key, p.context) == ("deDE", KEY, "ziel"))
        self.assertEqual(result.entries, ("%s, leiser, %s.", *ORIGINALS[1:]))

    def test_cancel_save_review_keeps_original_and_draft(self):
        dlg = self.dialog()
        self.receive(dlg, (0,))
        dlg.table.item(0, APPROVE).setCheckState(Qt.Checked)
        with patch("character_revision_dialog.PoolReviewDialog") as review:
            review.return_value.exec.return_value = QDialog.Rejected
            dlg.apply_approved()
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertEqual(dlg.approved_indices(), (0,))
        self.assertIsNone(dlg.backup)

    def test_stale_after_consent_never_sends(self):
        dlg = self.dialog()
        dlg.table.item(0, SEND).setCheckState(Qt.Checked)
        def change(*_):
            self.path.write_bytes(SOURCE + b"\n")
            return True
        with patch.object(dlg, "_preview", side_effect=change),              patch.object(dlg, "_warn") as warn,              patch("character_revision_dialog.OpenAIProvider.__call__") as provider:
            dlg.preview_and_request()
            provider.assert_not_called()
            warn.assert_called_once()
        self.assertIsNone(dlg.worker)

    def test_manual_placeholder_violation_and_stale_save_blocked(self):
        dlg = self.dialog()
        self.receive(dlg, (0,))
        dlg.table.item(0, PROPOSAL).setText("%s.")
        dlg.table.item(0, APPROVE).setCheckState(Qt.Checked)
        with patch.object(dlg, "_warn") as warn, patch("character_revision_dialog.PoolReviewDialog") as review:
            dlg.apply_approved()
            warn.assert_called_once()
            review.assert_not_called()
        dlg.table.item(0, PROPOSAL).setText("%s, leiser, %s.")
        dlg.table.item(0, APPROVE).setCheckState(Qt.Checked)
        self.path.write_bytes(SOURCE + b"\n")
        with patch.object(dlg, "_warn") as warn, patch("character_revision_dialog.PoolReviewDialog") as review:
            dlg.apply_approved()
            warn.assert_called_once()
            review.assert_not_called()

    def test_second_request_keeps_previous_results_on_success_and_failure(self):
        dlg = self.dialog()
        self.receive(dlg, (0,))
        dlg.table.item(0, APPROVE).setCheckState(Qt.Checked)
        self.receive(dlg, (1,))
        self.assertEqual(dlg.proposed_indices, {0, 1})
        self.assertEqual(dlg.approved_indices(), (0,))
        dlg.table.item(1, SEND).setCheckState(Qt.Checked)
        with patch.object(dlg, "_confirm", return_value=True),              patch.object(dlg, "_preview", return_value=True),              patch("character_revision_dialog.OpenAIProvider.__call__", return_value="{}"):
            dlg.preview_and_request()
            self.wait_worker(dlg)
        self.assertEqual(dlg.proposed_indices, {0, 1})
        self.assertEqual(dlg.approved_indices(), (0,))
        self.assertTrue(dlg.table.item(1, PROPOSAL).text())

    def test_without_profile_and_discard_confirmation(self):
        dlg = self.dialog(profile=False)
        self.assertIsNone(dlg.profile)
        self.receive(dlg, (0,))
        with patch.object(dlg, "_confirm", return_value=False):
            dlg.show()
            self.app.processEvents()
            dlg.close()
            self.assertTrue(dlg.isVisible())
        with patch.object(dlg, "_confirm", return_value=True):
            dlg.close()
            self.assertFalse(dlg.isVisible())

    def test_parent_uses_exact_character_pool_and_disables_legacy(self):
        dlg = CharacterTextsDialog(self.character.client_root)
        self.addCleanup(dlg.deleteLater)
        dlg.addon.setCurrentText(ADDON)
        self.assertFalse(dlg.revision_button.isEnabled())
        row = dlg.visible_pools.index(self.pool)
        dlg.table.selectRow(row)
        self.assertTrue(dlg.revision_button.isEnabled())
        with patch("character_texts_dialog.RevisionDialog") as rev:
            rev.return_value.exec.return_value = QDialog.Rejected
            dlg.open_revision()
            rev.assert_called_once_with(self.character, ADDON, SOURCE, self.pool, dlg)
        legacy = next(i for i, p in enumerate(dlg.visible_pools) if p.locale == "sprachunabhängig")
        dlg.table.selectRow(legacy)
        self.assertFalse(dlg.revision_button.isEnabled())
