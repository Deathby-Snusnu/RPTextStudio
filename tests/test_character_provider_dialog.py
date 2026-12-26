"""Offscreen provider selection, exact consent and cancellation across dialogs."""
import json
from threading import Event
import unittest
from unittest.mock import patch

try:
    from PySide6.QtCore import QEventLoop, QTimer, Qt
    from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPlainTextEdit, QPushButton
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_collection_dialog import CollectionDialog
    from character_generation_dialog import GenerationDialog, preview_request
    from character_revision_dialog import RevisionDialog, SEND
    from character_provider_dialog import ProviderControl, preview_payload, consent_text
from character_generation import GenerationError
from character_generation_ollama import OllamaProvider
from character_generation_openai import OpenAIProvider
from character_profiles import load_profile, save_profile
from test_character_collection import ADDON, SOURCE, Fixture, fake_response


@unittest.skipIf(QApplication is None,"PySide6 unavailable")
class ProviderDialogTests(Fixture,unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.directory=self.root/"profiles"
        save_profile(self.character,self.profile,load_profile(self.character,self.directory),self.directory)

    def use_local(self, control):
        control.key.setText("test-private-key")
        control.kind.setCurrentIndex(control.kind.findData("ollama"))
        control.local_model.setText("test-local:7b")
        control.cloud_disabled.setChecked(True)

    def test_explicit_selection_confirmation_no_automatic_fallback(self):
        control=ProviderControl()
        self.addCleanup(control.deleteLater)
        control.key.setText("test-private-key")
        self.assertIsInstance(control.create(),OpenAIProvider)
        self.assertTrue(control.form.isRowVisible(control.key))
        self.assertFalse(control.form.isRowVisible(control.local_model))
        control.kind.setCurrentIndex(control.kind.findData("ollama"))
        self.assertFalse(control.form.isRowVisible(control.key))
        self.assertTrue(control.form.isRowVisible(control.local_model))
        control.local_model.setText("test-local:7b")
        with self.assertRaisesRegex(GenerationError,"bestätigen"):
            control.create()
        control.cloud_disabled.setChecked(True)
        control.port.setValue(19765)
        control.timeout.setValue(200)
        provider=control.create()
        self.assertIsInstance(provider,OllamaProvider)
        self.assertEqual(provider.endpoint,"http://127.0.0.1:19765/api/chat")
        self.assertEqual(provider.timeout,200)
        self.assertNotIn("test-private-key",repr(provider))
        control.kind.setCurrentIndex(control.kind.findData("openai"))
        control.kind.setCurrentIndex(control.kind.findData("ollama"))
        self.assertFalse(control.cloud_disabled.isChecked())

    def test_local_preview_displays_destination_data_and_no_secret(self):
        request=self.job(count=1).requests[0]
        provider=OllamaProvider("test-local:7b",port=11223)
        data=json.loads(preview_payload(provider,request))
        self.assertEqual(data["messages"][1]["content"],json.loads(request.input_json))
        self.assertIn(provider.endpoint,consent_text(provider))
        def inspect(dialog):
            labels=" ".join(x.text() for x in dialog.findChildren(QLabel))
            self.assertIn("127.0.0.1:11223",labels)
            self.assertIn("kann nicht prüfen",labels)
            self.assertIn("An Ollama senden",[x.text() for x in dialog.findChildren(QPushButton)])
            preview=dialog.findChild(QPlainTextEdit).toPlainText()
            self.assertNotIn("SECRET_",preview)
            self.assertNotIn("api_key",preview)
            self.assertEqual(json.loads(preview),data)
            return QDialog.Rejected
        with patch.object(QDialog,"exec",inspect):
            self.assertFalse(preview_request(None,request,provider))

    def make_dialogs(self):
        pool=next(p for p in self.collection.pools if p.key=="HELLO" and p.context=="ziel")
        dialogs=(
            GenerationDialog(self.character,ADDON,profile_directory=self.directory),
            RevisionDialog(self.character,ADDON,SOURCE,pool,profile_directory=self.directory),
            CollectionDialog(self.character,ADDON,SOURCE,profile_directory=self.directory),
        )
        for d in dialogs:
            self.addCleanup(d.deleteLater)
            self.use_local(d.provider_control)
            if isinstance(d,RevisionDialog):
                d.table.item(0,SEND).setCheckState(Qt.Checked)
            if isinstance(d,CollectionDialog):
                d.pools.item(0,0).setCheckState(Qt.Checked)
        return dialogs

    def wait(self,d):
        if d.worker is not None:
            loop=QEventLoop()
            d.worker.finished.connect(loop.quit)
            QTimer.singleShot(5000,loop.quit)
            loop.exec()
        self.assertIsNone(d.worker)

    def start(self,d):
        if isinstance(d,CollectionDialog):
            d.start()
        else:
            d.preview_and_request()

    def test_all_dialogs_dispatch_only_the_consented_provider(self):
        for d in self.make_dialogs():
            with self.subTest(dialog=type(d).__name__), \
                 patch.object(d,"_preview",return_value=False) as preview, \
                 patch.object(OllamaProvider,"__call__",side_effect=fake_response) as local, \
                 patch.object(OpenAIProvider,"__call__") as cloud:
                self.start(d)
                local.assert_not_called()
                cloud.assert_not_called()
                self.assertIsInstance(preview.call_args.args[1],OllamaProvider)
                preview.return_value=True
                self.start(d)
                self.wait(d)
                cloud.assert_not_called()
                self.assertTrue(local.called)
                self.assertIsInstance(preview.call_args.args[1],OllamaProvider)
                if isinstance(d,RevisionDialog):
                    self.assertTrue(d.proposed_indices)
                else:
                    self.assertTrue(d.drafts)
        self.assertEqual(self.path.read_bytes(),SOURCE)

    def test_cancel_single_pool_discards_unfinished_proposals(self):
        dialogs=self.make_dialogs()
        for d in dialogs[:2]:
            with self.subTest(dialog=type(d).__name__):
                entered=Event()
                def provider(req):
                    entered.set()
                    d.cancelled.wait(3)
                    return fake_response(req)
                def cancel():
                    if entered.is_set():
                        d.cancel_request()
                    elif d.worker is not None:
                        QTimer.singleShot(10,cancel)
                with patch.object(d,"_preview",return_value=True), \
                     patch.object(OllamaProvider,"__call__",side_effect=provider):
                    self.start(d)
                    QTimer.singleShot(10,cancel)
                    self.wait(d)
                self.assertTrue(entered.is_set())
                self.assertIn("abgebrochen",d.status.text())
                self.assertFalse(d.cancel_button.isEnabled())
                if isinstance(d,RevisionDialog):
                    self.assertFalse(d.proposed_indices)
                else:
                    self.assertFalse(d.drafts)

if __name__=="__main__":
    unittest.main()
