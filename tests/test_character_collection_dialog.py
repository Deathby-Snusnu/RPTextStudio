"""Offscreen collection selection, explicit consent, review and cancellation."""
import os
from pathlib import Path
from threading import Event
import time
import unittest
from unittest.mock import patch, Mock

try:
    from PySide6.QtCore import QEventLoop, QTimer, Qt
    from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_collection_dialog import CollectionDialog, APPROVE, PROPOSAL
    from character_profiles import load_profile, save_profile
    from character_text_transfer import apply_transfer, read_bundle
    from character_texts import inventory_from_bytes
    from character_texts_dialog import CharacterTextsDialog
from test_character_collection import Fixture, ADDON, SOURCE, fake_response


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class CollectionDialogTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.directory = self.root / "profiles"
        save_profile(self.character, self.profile, load_profile(self.character, self.directory), self.directory)

    def dialog(self, *, profile=True, snapshot=SOURCE):
        dlg = CollectionDialog(self.character, ADDON, snapshot,
                               profile_directory=self.directory if profile else self.root / "empty")
        self.addCleanup(dlg.deleteLater)
        dlg.key.setText("fake-key")
        dlg.variants.setValue(2)
        return dlg

    def choose(self, dlg, count):
        for i in range(count):
            dlg.pools.item(i, 0).setCheckState(Qt.Checked)

    def wait_worker(self, dlg):
        if dlg.worker is not None:
            loop = QEventLoop()
            dlg.worker.finished.connect(loop.quit)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
        self.assertIsNone(dlg.worker)

    def start_success(self, dlg, count=10):
        self.choose(dlg, count)
        with patch.object(dlg, "_preview", return_value=True) as preview,              patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=fake_response) as provider:
            dlg.start()
            self.wait_worker(dlg)
            self.assertEqual(provider.call_count, len(preview.call_args.args[0].requests))
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_default_missing_filter_and_selection_count(self):
        dlg = self.dialog()
        self.assertEqual(dlg.mode.currentData(), "missing")
        self.assertFalse(dlg.start_button.isEnabled())
        dlg.language.setCurrentIndex(dlg.language.findData("frFR"))
        dlg.select_visible()
        self.assertTrue(dlg.start_button.isEnabled())
        self.assertTrue(all(t.locale == "frFR" for t in dlg.selected()))
        count = len(dlg.selected())
        dlg.language.setCurrentIndex(dlg.language.findData("deDE"))
        self.assertEqual(len(dlg.selected()), count)
        self.assertIn(f"{count} Pools", dlg.count.text())
        self.assertFalse(dlg.fields["name"].isChecked())

    def test_consent_cancel_no_request(self):
        dlg = self.dialog()
        self.choose(dlg, 10)
        with patch.object(dlg, "_preview", return_value=False),              patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.start()
            provider.assert_not_called()
        self.assertIsNone(dlg.job)
        self.assertIsNone(dlg.worker)

    def test_idle_progress_and_single_request_consent(self):
        dlg = self.dialog()
        self.assertEqual(dlg.progress.text(), "Kein Lauf gestartet")
        self.choose(dlg, 1)
        self.assertIn("1 Anfrage", dlg.count.text())
        self.assertNotIn("1 Anfragen", dlg.count.text())
        self.assertEqual(dlg.progress.text(), "Kein Lauf gestartet")

        def reject_preview(dialog):
            buttons = [button.text() for button in dialog.findChildren(QPushButton)]
            self.assertIn("Eine Anfrage an OpenAI senden", buttons)
            self.assertIn("Abbrechen", buttons)
            self.assertTrue(any("Eine API-Anfrage" in label.text()
                                for label in dialog.findChildren(QLabel)))
            return QDialog.Rejected

        with patch.object(QDialog, "exec", reject_preview), \
                patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.start()
            provider.assert_not_called()
        self.assertEqual(dlg.progress.text(), "Kein Lauf gestartet")
        self.assertIsNone(dlg.job)

        # A confirmed fake run tracks real requests; resetting returns to idle.
        self.start_success(dlg, 1)
        self.assertEqual(dlg.progress.text(), "1/1 Anfrage")
        with patch.object(dlg, "_confirm", return_value=True):
            dlg.reset()
        self.assertEqual(dlg.progress.text(), "Kein Lauf gestartet")

    def test_capacity_warning_in_selection_and_consent(self):
        dlg = self.dialog()
        with patch("character_collection.MAX_TRANSFER_POOLS", len(dlg.collection.pools)):
            self.choose(dlg, 1)
            self.assertIn("nur exportierbar", dlg.hint.text())
            def inspect_preview(dialog):
                labels = [label.text() for label in dialog.findChildren(QLabel)]
                self.assertTrue(any("nur exportierbar" in label for label in labels))
                return QDialog.Rejected
            with patch.object(QDialog, "exec", inspect_preview), \
                 patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
                dlg.start()
                provider.assert_not_called()

    def test_success_only_explicitly_approved_and_manually_edited_export(self):
        dlg = self.dialog()
        self.start_success(dlg)
        self.assertEqual(len(dlg.drafts), 20)
        self.assertFalse(dlg.apply_button.isEnabled())
        dlg.review.item(0, APPROVE).setCheckState(Qt.Checked)
        dlg.review.item(0, PROPOSAL).setText("Manuell verbessert.")
        self.assertFalse(dlg.export_button.isEnabled())
        dlg.review.item(0, APPROVE).setCheckState(Qt.Checked)
        out = self.root / "draft.json"
        with patch("character_collection_dialog.QFileDialog.getSaveFileName", return_value=(str(out), "")):
            dlg.export_approved()
        self.assertEqual(len(read_bundle(out).pools), 1)
        self.assertEqual(read_bundle(out).pools[0].entries, ("Manuell verbessert.",))
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_reload_keeps_edited_drafts_and_unaffected_approvals(self):
        dlg = self.dialog()
        dlg.mode.setCurrentIndex(dlg.mode.findData("append"))
        coords = {("deDE", "HELLO", "gruppe"), ("deDE", "BYE", "gruppe")}
        for i, choice in enumerate(dlg.choices):
            if (choice.locale, choice.key, choice.context) in coords:
                dlg.pools.item(i, 0).setCheckState(Qt.Checked)
        with patch.object(dlg, "_preview", return_value=True), \
                patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=fake_response):
            dlg.start()
            self.wait_worker(dlg)
        key = ("deDE", "HELLO", "gruppe")
        row = next(i for i, d in enumerate(dlg.drafts) if d.identity == key)
        dlg.review.item(row, PROPOSAL).setText("Manuell verbessert.")
        dlg.mark_approvals(True)
        self.assertEqual(len(dlg.approved()), 4)
        dlg.review.setCurrentCell(row, PROPOSAL)
        changed = SOURCE.replace(b"Hallo euch.", b"Neue lokale Zeile.")
        self.path.write_bytes(changed)
        with patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.reload_saved_variables()
            provider.assert_not_called()
        self.assertEqual(len(dlg.drafts), 4)
        self.assertEqual(dlg.review.item(row, PROPOSAL).text(), "Manuell verbessert.")
        self.assertEqual(dlg.job.conflicts, {key})
        self.assertEqual(len(dlg.approved()), 2)
        self.assertTrue(all(d.identity != key for d in dlg.approved()))
        dlg.mark_approvals(True)
        self.assertEqual(len(dlg.approved()), 2)
        dlg.review.item(row, APPROVE).setCheckState(Qt.Checked)
        self.assertEqual(len(dlg.approved()), 2)
        self.assertTrue(dlg.review_conflict_button.isEnabled())
        dlg.copy_conflicts()
        self.assertIn("Manuell verbessert.", QApplication.clipboard().text())
        with patch.object(dlg, "_review_changed_target", return_value=False):
            dlg.review_conflict()
        self.assertEqual(dlg.job.conflicts, {key})
        with patch.object(dlg, "_review_changed_target", return_value=True):
            dlg.review_conflict()
        self.assertFalse(dlg.job.conflicts)
        self.assertEqual(len(dlg.approved()), 2)
        dlg.review.item(row, APPROVE).setCheckState(Qt.Checked)
        self.assertEqual(len(dlg.approved()), 3)
        self.assertEqual(self.path.read_bytes(), changed)

    def test_reload_before_run_preserves_only_unchanged_review_targets(self):
        dlg = self.dialog()
        dlg.mode.setCurrentIndex(dlg.mode.findData("revise"))
        self.choose(dlg, len(dlg.choices))
        self.assertEqual(len(dlg.selected()), 4)
        self.path.write_bytes(SOURCE.replace(b"Hallo euch.", b"Neue lokale Zeile."))
        with patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.reload_saved_variables()
            provider.assert_not_called()
        self.assertEqual(len(dlg.selected()), 3)
        self.assertIsNone(dlg.job)
        self.assertNotIn(("deDE", "HELLO", "gruppe"),
                         {(p.locale,p.key,p.context) for p in dlg.selected()})

    def test_stale_export_requires_reload_and_failed_reload_preserves_drafts(self):
        dlg = self.dialog()
        self.start_success(dlg, count=2)
        dlg.mark_approvals(True)
        self.path.write_bytes(b"not valid Lua")
        with patch.object(dlg, "_warn") as warn, \
                patch("character_collection_dialog.QFileDialog.getSaveFileName") as choose:
            dlg.export_approved()
            choose.assert_not_called()
            dlg.reload_saved_variables()
            self.assertEqual(warn.call_count, 2)
        self.assertEqual(len(dlg.approved()), 4)
        self.assertEqual(dlg.collection.snapshot, SOURCE)
        dlg.copy_drafts()
        self.assertIn(dlg.review.item(0, PROPOSAL).text(), QApplication.clipboard().text())
        self.path.write_bytes(SOURCE + b"\n")
        dlg.reload_saved_variables()
        self.assertEqual(dlg.collection.snapshot, SOURCE + b"\n")
        self.assertEqual(len(dlg.approved()), 4)
        out = self.root / "stale.json"
        def change_during_save(*args, **kwargs):
            self.path.write_bytes(SOURCE + b"\n\n")
            return str(out), ""
        with patch("character_collection_dialog.QFileDialog.getSaveFileName", side_effect=change_during_save), \
                patch.object(dlg, "_warn") as warn:
            dlg.export_approved()
            warn.assert_called_once()
        self.assertFalse(out.exists())
        self.assertEqual(len(dlg.approved()), 4)

    def test_failure_retains_only_completed_requests_and_review_enabled(self):
        dlg = self.dialog()
        self.choose(dlg, 17)
        count = []
        def provider(req):
            count.append(req)
            return fake_response(req) if len(count) == 1 else "{}"
        with patch.object(dlg, "_preview", return_value=True),              patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=provider):
            dlg.start()
            self.wait_worker(dlg)
        self.assertEqual(len(count), 2)
        self.assertEqual(dlg.outcome.status, "error")
        self.assertEqual(len(dlg.drafts), 16)
        dlg.mark_approvals(True)
        self.assertTrue(dlg.apply_button.isEnabled())

    def test_cancel_stops_current_and_remaining_requests(self):
        dlg = self.dialog()
        self.choose(dlg, 17)
        entered = Event()
        calls = []
        def provider(req):
            calls.append(req)
            if len(calls) == 1:
                return fake_response(req)
            entered.set()
            dlg.cancelled.wait(3)
            return fake_response(req)
        def cancel_when_running():
            if entered.is_set():
                self.assertFalse(dlg.reload_button.isEnabled())
                original = dlg.collection
                dlg.reload_saved_variables()
                self.assertIs(dlg.collection, original)
                dlg.cancel_run()
            elif dlg.worker is not None:
                QTimer.singleShot(10, cancel_when_running)
        with patch.object(dlg, "_preview", return_value=True),              patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=provider):
            dlg.start()
            QTimer.singleShot(10, cancel_when_running)
            self.wait_worker(dlg)
        self.assertEqual(dlg.outcome.status, "cancelled")
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(dlg.drafts), 16)

    def test_revision_mode_without_profile_applies_only_one_approved_line(self):
        dlg = self.dialog(profile=False)
        self.assertEqual(dlg.mode.currentData(), "revise")
        self.start_success(dlg, count=4)
        index = next(i for i,d in enumerate(dlg.drafts)
                     if d.identity == ("deDE","HELLO","ziel") and d.index == 0)
        dlg.review.item(index, APPROVE).setCheckState(Qt.Checked)
        with patch.object(dlg, "_confirm", return_value=True),              patch("character_collection_dialog.PoolReviewDialog") as review,              patch("character_text_edit.assert_wow_closed"):
            review.return_value.exec.return_value = QDialog.Accepted
            review.return_value.closed.isChecked.return_value = True
            dlg.apply_approved()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(dlg.backup.read_bytes(), SOURCE)
        result = next(p for p in inventory_from_bytes(self.path.read_bytes(),ADDON).pools
                      if (p.locale,p.key,p.context)==("deDE","HELLO","ziel"))
        self.assertEqual(result.entries, ("Neu: Hallo, %s.", "Noch ein Gruss, %s."))

    def test_replace_requires_explicit_confirmation(self):
        dlg = self.dialog()
        dlg.mode.setCurrentIndex(dlg.mode.findData("replace"))
        self.start_success(dlg, count=1)
        dlg.mark_approvals(True)
        with patch.object(dlg, "_confirm", return_value=False) as confirm,              patch("character_collection_dialog.PoolReviewDialog") as review:
            dlg.apply_approved()
            confirm.assert_called_once()
            review.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_stale_after_consent_prevents_requests_and_write(self):
        dlg = self.dialog()
        self.choose(dlg, 2)
        def changed(*_):
            self.path.write_bytes(SOURCE + b"\n")
            return True
        with patch.object(dlg, "_preview", side_effect=changed), patch.object(dlg, "_warn") as warn,              patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.start()
            provider.assert_not_called()
            warn.assert_called_once()
        self.assertIsNone(dlg.job)

    def test_no_savedvariables_only_export(self):
        self.path.unlink()
        dlg = self.dialog(snapshot=None)
        self.choose(dlg, 2)
        with patch.object(dlg, "_preview", return_value=True),              patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=fake_response):
            dlg.start()
            self.wait_worker(dlg)
        dlg.mark_approvals(True)
        self.assertFalse(dlg.apply_button.isEnabled())
        self.assertTrue(dlg.export_button.isEnabled())
        self.assertFalse(self.path.exists())

    def test_parent_scope_exact(self):
        parent = CharacterTextsDialog(self.character.client_root)
        self.addCleanup(parent.deleteLater)
        self.assertTrue(parent.collection_button.isEnabled())
        with patch("character_texts_dialog.CollectionDialog") as dialog:
            dialog.return_value.exec.return_value = QDialog.Rejected
            parent.open_collection_workshop()
            dialog.assert_called_once_with(self.character, ADDON, SOURCE, parent)
        with patch("character_texts_dialog.CollectionDialog") as dialog, \
                patch.object(parent, "load_inventory") as reload_parent:
            dialog.return_value.exec.return_value = QDialog.Rejected
            dialog.return_value.reloaded = True
            parent.open_collection_workshop()
            reload_parent.assert_called_once()

    def test_workspace_reopens_review_without_request_and_preserves_edits(self):
        dlg = self.dialog()
        self.start_success(dlg, count=10)
        dlg.review.item(0, PROPOSAL).setText("Manuell verbessert.")
        dlg.review.item(0, APPROVE).setCheckState(Qt.Checked)
        dlg.review.item(1, PROPOSAL).setText("Noch unfreigegeben.")
        dlg.reject()
        reopened = self.dialog()
        self.assertTrue(reopened.checkpoint_pending)
        self.choose(reopened, 1)
        self.assertFalse(reopened.start_button.isEnabled())
        with patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            reopened.start()
            reopened.restore_checkpoint()
            provider.assert_not_called()
        self.assertTrue(reopened.job.review_only)
        self.assertEqual(len(reopened.drafts), 20)
        self.assertEqual(reopened.progress.value(), 2)
        self.assertEqual(reopened.review.item(0, PROPOSAL).text(), "Manuell verbessert.")
        self.assertEqual(reopened.review.item(1, PROPOSAL).text(), "Noch unfreigegeben.")
        self.assertEqual(len(reopened.approved()), 1)
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertFalse(reopened.checkpoint_pending)
        with patch.object(reopened, "_confirm", return_value=True):
            reopened.reset()
        self.assertFalse(reopened.checkpoint_path.exists())
        self.assertIsNone(reopened.job)

    def test_workspace_restore_rechecks_conflicts_and_no_automatic_apply(self):
        dlg = self.dialog()
        dlg.mode.setCurrentIndex(dlg.mode.findData("append"))
        for i, t in enumerate(dlg.choices):
            if (t.locale, t.key, t.context) in (("deDE", "HELLO", "gruppe"), ("deDE", "BYE", "gruppe")):
                dlg.pools.item(i, 0).setCheckState(Qt.Checked)
        with patch.object(dlg, "_preview", return_value=True), \
                patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=fake_response):
            dlg.start()
            self.wait_worker(dlg)
        dlg.mark_approvals(True)
        dlg.reject()
        changed = SOURCE.replace(b"Hallo euch.", b"Geaendert.")
        self.path.write_bytes(changed)
        reopened = self.dialog(snapshot=changed)
        with patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            reopened.restore_checkpoint()
            provider.assert_not_called()
        self.assertEqual(reopened.job.conflicts, {("deDE", "HELLO", "gruppe")})
        self.assertEqual(len(reopened.approved()), 2)
        self.assertEqual(self.path.read_bytes(), changed)

    def test_existing_checkpoint_blocks_new_run_until_explicit_discard(self):
        dlg = self.dialog()
        self.start_success(dlg, count=1)
        dlg.reject()
        reopened = self.dialog()
        with patch.object(reopened, "_confirm", return_value=False):
            reopened.discard_checkpoint()
        self.assertTrue(reopened.checkpoint_pending)
        self.assertTrue(reopened.checkpoint_path.exists())
        with patch.object(reopened, "_confirm", return_value=True):
            reopened.discard_checkpoint()
        self.assertFalse(reopened.checkpoint_path.exists())
        self.choose(reopened, 1)
        self.assertTrue(reopened.start_button.isEnabled())

    def test_unreadable_checkpoint_can_be_discarded_but_not_restored(self):
        dlg = self.dialog()
        dlg.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        target = self.root / "linked-workspace"
        target.write_bytes(b"untouched")
        try:
            os.link(target, dlg.checkpoint_path)
        except OSError:
            self.skipTest("hard links unavailable")
        reopened = self.dialog()
        self.assertTrue(reopened.checkpoint_pending)
        self.assertFalse(reopened.restore_button.isEnabled())
        self.assertFalse(reopened.discard_checkpoint_button.isHidden())
        self.choose(reopened, 1)
        self.assertFalse(reopened.start_button.isEnabled())
        reopened.restore_checkpoint()
        self.assertIsNone(reopened.job)
        with patch.object(reopened, "_confirm", return_value=False):
            reopened.discard_checkpoint()
        self.assertTrue(reopened.checkpoint_path.exists())
        with patch.object(reopened, "_confirm", return_value=True):
            reopened.discard_checkpoint()
        self.assertEqual(target.read_bytes(), b"untouched")
        self.assertFalse(reopened.checkpoint_path.exists())
        self.assertTrue(reopened.start_button.isEnabled())

    def test_changed_unreadable_checkpoint_is_not_discarded(self):
        dlg = self.dialog()
        dlg.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        dlg.checkpoint_path.write_bytes(b"too large")
        with patch("character_workspace.MAX_WORKSPACE_BYTES", 1):
            reopened = self.dialog()
        reopened.checkpoint_path.write_bytes(b"new checkpoint")
        with patch.object(reopened, "_confirm", return_value=True), \
                patch.object(reopened, "_warn") as warn:
            reopened.discard_checkpoint()
        warn.assert_called_once()
        self.assertEqual(reopened.checkpoint_path.read_bytes(), b"new checkpoint")
        self.assertFalse(reopened.checkpoint_available)

    def test_oversized_checkpoint_can_be_discarded(self):
        dlg = self.dialog()
        dlg.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        dlg.checkpoint_path.write_bytes(b"too large")
        with patch("character_workspace.MAX_WORKSPACE_BYTES", 1):
            reopened = self.dialog()
        self.assertFalse(reopened.restore_button.isEnabled())
        with patch.object(reopened, "_confirm", return_value=True):
            reopened.discard_checkpoint()
        self.assertFalse(reopened.checkpoint_path.exists())
        self.assertTrue(reopened.checkpoint_available)

    def test_applied_transfer_waits_for_checkpoint_cleanup(self):
        dlg = self.dialog(profile=False)
        self.start_success(dlg, count=1)
        dlg.mark_approvals(True)
        dlg.show()
        with patch.object(dlg, "_confirm", return_value=True), \
                patch("character_collection_dialog.PoolReviewDialog") as review, \
                patch("character_text_edit.assert_wow_closed"), \
                patch("character_collection_dialog.write_checkpoint", side_effect=OSError("test")), \
                patch.object(dlg, "_warn") as warn, \
                patch("character_collection_dialog.apply_transfer", wraps=apply_transfer) as transfer:
            review.return_value.exec.return_value = QDialog.Accepted
            review.return_value.closed.isChecked.return_value = True
            dlg.apply_approved()
            self.assertIsNotNone(dlg.backup)
            self.assertTrue(dlg.isVisible())
            self.assertTrue(dlg.checkpoint_path.exists())
            dlg.apply_approved()
            dlg.close()
            self.assertTrue(dlg.isVisible())
            self.assertEqual(transfer.call_count, 1)
            self.assertEqual(warn.call_count, 2)
        dlg.checkpoint_path.unlink()
        dlg.reject()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertFalse(dlg.checkpoint_path.exists())

    def test_checkpoint_failure_before_first_request_blocks_run(self):
        dlg = self.dialog()
        self.choose(dlg, 1)
        with patch.object(dlg, "_preview", return_value=True), \
                patch("character_collection_dialog.write_checkpoint", side_effect=OSError("test")), \
                patch.object(dlg, "_warn") as warn, \
                patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.start()
            warn.assert_called_once()
            provider.assert_not_called()
        self.assertIsNone(dlg.job)
        self.assertIn("NICHT", dlg.checkpoint_label.text())

    def test_failed_autosave_does_not_silently_discard(self):
        dlg = self.dialog()
        self.start_success(dlg, count=1)
        with patch("character_collection_dialog.write_checkpoint", side_effect=OSError("test")), \
                patch.object(dlg, "_confirm", return_value=False) as confirm:
            dlg.review.item(0, PROPOSAL).setText("Noch nicht gespeichert.")
            dlg.reject()
            confirm.assert_called_once()
        self.assertIn("NICHT", dlg.checkpoint_label.text())
        self.assertEqual(dlg.review.item(0, PROPOSAL).text(), "Noch nicht gespeichert.")
        self.assertTrue(dlg.persist_checkpoint())
        self.assertNotIn("NICHT", dlg.checkpoint_label.text())

    def fail_after_one(self, dlg, count=17):
        self.choose(dlg, count)
        calls = []
        def provider(req):
            calls.append(req)
            return fake_response(req) if len(calls) == 1 else "{}"
        with patch.object(dlg, "_preview", return_value=True), \
                patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=provider):
            dlg.start()
            self.wait_worker(dlg)
        self.assertEqual(len(calls), 2)
        self.assertEqual(dlg.progress.value(), 1)
        self.assertEqual(len(dlg.drafts), 16)

    def test_resume_reopened_workspace_only_sends_missing_requests(self):
        dlg = self.dialog()
        self.fail_after_one(dlg)
        dlg.review.item(0, PROPOSAL).setText("Manuell verbessert.")
        dlg.review.item(0, APPROVE).setCheckState(Qt.Checked)
        dlg.reject()
        reopened = self.dialog()
        with patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=fake_response) as provider:
            reopened.restore_checkpoint()
            reopened.prepare_resume()
            provider.assert_not_called()
            self.assertTrue(reopened.resume_preparing)
            with patch.object(reopened, "_preview", return_value=False) as preview:
                reopened.start()
                self.assertEqual(len(preview.call_args.args[0].requests), 2)
                provider.assert_not_called()
            with patch.object(reopened, "_preview", return_value=True) as preview:
                reopened.start()
                self.wait_worker(reopened)
                sent = [call.args[0] for call in provider.call_args_list]
                self.assertEqual(sent, list(preview.call_args.args[0].requests))
                self.assertEqual([r.targets for r in sent], [r.targets for r in dlg.job.requests[1:]])
        self.assertEqual(reopened.progress.value(), 3)
        self.assertEqual(reopened.outcome.completed, 3)
        self.assertEqual(reopened.outcome.total, 3)
        self.assertEqual(len(reopened.drafts), 34)
        self.assertEqual(len(reopened.approved()), 1)
        self.assertEqual(reopened.review.item(0, PROPOSAL).text(), "Manuell verbessert.")
        self.assertFalse(reopened.resume_button.isEnabled())
        self.assertFalse(reopened.resume_preparing)
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertIsNone(reopened.run_guard)

    def test_resume_conflicting_pending_pool_is_blocked(self):
        dlg = self.dialog()
        self.choose(dlg, 1)
        with patch.object(dlg, "_preview", return_value=True), \
                patch("character_collection_dialog.OpenAIProvider.__call__", return_value="{}"):
            dlg.start()
            self.wait_worker(dlg)
        t = dlg.job.requests[0].targets[0]
        from character_text_transfer import Bundle, prepare_import, apply_transfer
        from character_texts import PersonalPool
        pool = PersonalPool(*t.identity, ("Nun vorhanden.",))
        with patch("character_text_edit.assert_wow_closed"):
            apply_transfer(prepare_import(self.character, ADDON, SOURCE, Bundle(ADDON, (pool,)), mode="missing"),
                           confirmed_closed=True)
        dlg.prepare_resume()
        with patch.object(dlg, "_warn") as warn, patch.object(dlg, "_preview") as preview, \
                patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.start()
            warn.assert_called_once()
            preview.assert_not_called()
            provider.assert_not_called()
        self.assertIn(t.identity, dlg.job.conflicts)
        self.assertEqual(dlg.progress.value(), 0)
        self.assertIsNone(dlg.worker)

    def test_resume_after_consent_snapshot_change_never_sends(self):
        dlg = self.dialog()
        self.fail_after_one(dlg)
        dlg.prepare_resume()
        def changed(*args):
            self.path.write_bytes(SOURCE + b"\n")
            return True
        with patch.object(dlg, "_preview", side_effect=changed), patch.object(dlg, "_warn") as warn, \
                patch("character_collection_dialog.OpenAIProvider.__call__") as provider:
            dlg.start()
            warn.assert_called_once()
            provider.assert_not_called()
        self.assertEqual(dlg.progress.value(), 1)
        self.assertEqual(len(dlg.drafts), 16)
        self.assertIsNone(dlg.run_guard)

    def test_checkpoint_error_stops_before_next_request(self):
        dlg = self.dialog()
        self.choose(dlg, 17)
        from character_workspace import write_checkpoint
        calls = []
        def save(path, raw, expected, **kwargs):
            if dlg.drafts:
                raise OSError("test storage error")
            return write_checkpoint(path, raw, expected, **kwargs)
        def provider(request):
            calls.append(request)
            return fake_response(request)
        with patch.object(dlg, "_preview", return_value=True), \
                patch("character_collection_dialog.write_checkpoint", side_effect=save), \
                patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=provider):
            dlg.start()
            self.wait_worker(dlg)
        self.assertEqual(len(calls), 1)
        self.assertEqual(dlg.outcome.status, "cancelled")
        self.assertEqual(len(dlg.drafts), 16)
        self.assertIn("NICHT", dlg.checkpoint_label.text())
        self.assertIsNone(dlg.run_guard)
        self.assertTrue(dlg.persist_checkpoint())
        dlg.prepare_resume()
        with patch.object(dlg, "_preview", return_value=True), \
                patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=fake_response) as provider:
            dlg.start()
            self.wait_worker(dlg)
            self.assertEqual(provider.call_count, 2)
        self.assertEqual(dlg.progress.value(), 3)

    def test_apply_partial_warns_about_remaining_requests(self):
        dlg = self.dialog()
        self.fail_after_one(dlg)
        dlg.mark_approvals(True)
        with patch.object(dlg, "_confirm", return_value=False) as confirm, \
                patch("character_collection_dialog.PoolReviewDialog") as review:
            dlg.apply_approved()
            self.assertIn("2 offene Anfragen", confirm.call_args.args[0])
            review.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SOURCE)
