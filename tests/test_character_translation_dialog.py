"""Offscreen UI tests for the source-anchored translation mode."""
import unittest
from unittest.mock import patch

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_collection_dialog import APPROVE, PROPOSAL, CollectionDialog
    from character_text_transfer import read_bundle
    from character_profiles import load_profile, save_profile
from test_character_collection import ADDON, SOURCE, Fixture
from test_character_translation import translation_response


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class TranslationDialogTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self, raw=SOURCE, profile=False):
        directory = self.root / "profiles"
        if profile:
            save_profile(self.character,self.profile,load_profile(self.character,directory),directory)
        dlg = CollectionDialog(self.character, ADDON, raw, profile_directory=directory)
        self.addCleanup(dlg.deleteLater)
        dlg.mode.setCurrentIndex(dlg.mode.findData("translate"))
        dlg.key.setText("fake-key")
        return dlg

    def wait(self, dlg):
        from PySide6.QtCore import QEventLoop, QTimer
        if dlg.worker is not None:
            loop = QEventLoop()
            dlg.worker.finished.connect(loop.quit)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
        self.assertIsNone(dlg.worker)

    def start(self, dlg, provider=translation_response, accept=True):
        with patch.object(dlg,"_preview",return_value=accept) as preview, \
             patch("character_collection_dialog.OpenAIProvider.__call__",side_effect=provider) as api:
            dlg.start()
            self.wait(dlg)
        return preview, api

    def test_source_locale_selection_and_existing_target_protection_without_profile(self):
        dlg = self.dialog()
        self.assertTrue(dlg.source_language.isEnabled())
        self.assertFalse(dlg.variants.isEnabled())
        self.assertEqual(len(dlg.choices),3)
        dlg.select_visible()
        self.assertTrue(dlg.start_button.isEnabled())
        dlg.source_language.setCurrentIndex(dlg.source_language.findData("enUS"))
        self.assertFalse(dlg.selected())
        self.assertEqual(len(dlg.choices),1)
        self.assertEqual(dlg.choices[0].locale,"frFR")
        dlg.select_visible()
        preview,api=self.start(dlg,accept=False)
        self.assertEqual(preview.call_args.args[0].requests[0].source_locale,"enUS")
        api.assert_not_called()
        self.assertIsNone(dlg.job)

    def test_single_line_approval_cannot_export_partial_pool(self):
        dlg = self.dialog()
        dlg.pools.item(0,0).setCheckState(Qt.Checked)
        self.start(dlg)
        self.assertEqual(len(dlg.drafts),2)
        dlg.review.item(0,APPROVE).setCheckState(Qt.Checked)
        self.assertFalse(dlg.export_button.isEnabled())
        self.assertFalse(dlg.apply_button.isEnabled())
        dlg.review.setCurrentCell(0,PROPOSAL)
        self.assertIn("deDE → enUS",dlg.originals_view.toPlainText())
        dlg.mark_pool(True)
        self.assertTrue(dlg.export_button.isEnabled())
        dlg.review.item(0,PROPOSAL).setText("Greetings, %s.")
        self.assertFalse(dlg.export_button.isEnabled())
        dlg.mark_pool(True)
        path=self.root/"translation.json"
        with patch("character_collection_dialog.QFileDialog.getSaveFileName",return_value=(str(path),"")):
            dlg.export_approved()
        self.assertEqual(read_bundle(path).pools[0].entries[0],"Greetings, %s.")
        self.assertEqual(read_bundle(path).pools[0].locale,"enUS")
        self.assertEqual(self.path.read_bytes(),SOURCE)
        dlg.mark_pool(False)
        self.assertFalse(dlg.apply_button.isEnabled())

    def test_bulk_approval_skips_incomplete_pools_after_failure(self):
        raw=SOURCE.replace(b'{"Hallo, %s.", "Noch ein Gruss, %s."}',
                           b'{' + b','.join(f'"Zeile {i}, %s."'.encode() for i in range(10)) + b'}')
        self.path.write_bytes(raw)
        dlg=self.dialog(raw)
        dlg.select_visible()
        calls=[]
        def provider(req):
            calls.append(req)
            return translation_response(req) if len(calls) <= 4 else "{}"
        self.start(dlg,provider)
        # enUS target complete, frFR group complete, frFR target incomplete.
        self.assertEqual(dlg.outcome.status,"error")
        self.assertEqual(len(dlg.drafts),19)
        dlg.mark_approvals(True)
        self.assertEqual(len(dlg.approved()),11)
        self.assertTrue(dlg.export_button.isEnabled())
        self.assertIn("2 vollständige Zielpools",dlg.save_hint.text())

    def test_target_filter_does_not_send_other_unselected_pools(self):
        dlg=self.dialog(profile=True)
        dlg.language.setCurrentIndex(dlg.language.findData("frFR"))
        dlg.select_visible()
        preview,api=self.start(dlg)
        reqs=preview.call_args.args[0].requests
        self.assertEqual({r.locale for r in reqs},{"frFR"})
        self.assertEqual(api.call_count,2)
        self.assertEqual({d.identity[0] for d in dlg.drafts},{"frFR"})

if __name__ == "__main__":
    unittest.main()
