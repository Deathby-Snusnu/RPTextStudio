"""Regression tests for the German application UI (not RP content locale)."""
import unittest

try:
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QInputDialog, QMessageBox
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_text_edit_dialog import PoolEditDialog
    from character_texts import PersonalPool
    from ui_language import create_qt_application, install_german_dialog_translator


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class GermanDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or create_qt_application([])
        cls.had_translator = hasattr(cls.app, "_rptextstudio_qt_translator")
        cls.translator = install_german_dialog_translator(cls.app)

    @classmethod
    def tearDownClass(cls):
        if not cls.had_translator:
            cls.app.removeTranslator(cls.translator)
            del cls.app._rptextstudio_qt_translator
            cls.translator.deleteLater()
        cls.app.processEvents()

    def assert_button_text(self, button, expected):
        self.assertIsNotNone(button)
        # Mnemonic markers vary between Qt platform themes.
        self.assertEqual(button.text().replace("&", ""), expected)

    def test_application_language_is_explicit_and_idempotent(self):
        self.assertIs(install_german_dialog_translator(self.app), self.translator)
        self.assertEqual(QCoreApplication.translate("QPlatformTheme", "Cancel"), "Abbrechen")
        self.assertFalse(self.translator.isEmpty())

    def test_standard_buttons(self):
        B = QDialogButtonBox.StandardButton
        labels = {
            B.Cancel: "Abbrechen", B.Yes: "Ja", B.No: "Nein",
            B.Save: "Speichern", B.Close: "Schließen", B.Discard: "Verwerfen",
            B.Ok: "OK",
        }
        box = QDialogButtonBox()
        for standard, expected in labels.items():
            with self.subTest(standard=standard):
                self.assert_button_text(box.addButton(standard), expected)

    def test_messagebox_default_and_button_roles_preserved(self):
        box = QMessageBox(QMessageBox.Icon.Question, "Prüfung", "Übernehmen?",
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        self.assert_button_text(box.button(QMessageBox.StandardButton.Yes), "Ja")
        self.assert_button_text(box.button(QMessageBox.StandardButton.No), "Nein")
        self.assertIs(box.defaultButton(), box.button(QMessageBox.StandardButton.No))

    def test_input_and_file_dialog_cancel(self):
        for dialog in (QInputDialog(), QFileDialog()):
            with self.subTest(dialog=type(dialog).__name__):
                if isinstance(dialog, QFileDialog):
                    dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
                else:
                    dialog.setInputMode(QInputDialog.InputMode.TextInput)
                try:
                    dialog.show()
                    self.app.processEvents()
                    box = dialog.findChild(QDialogButtonBox)
                    self.assertIsNotNone(box)
                    self.assert_button_text(
                        box.button(QDialogButtonBox.StandardButton.Cancel), "Abbrechen"
                    )
                finally:
                    dialog.close()
                    self.app.processEvents()

    def test_personal_text_editor_keeps_custom_label_and_cancel_rejects(self):
        # Reproduce the reported user-view dialog, without any disk write.
        for marker in ("Alpha", "Beta"):
            with self.subTest(marker=marker):
                pool = PersonalPool("deDE", "AGREE", "ziel", (f"{marker} grüßt %s",))
                dialog = PoolEditDialog(pool=pool, friendly=True)
                try:
                    box = dialog.findChild(QDialogButtonBox)
                    self.assert_button_text(box.button(QDialogButtonBox.StandardButton.Ok),
                                            "Änderungsvorschau…")
                    cancel = box.button(QDialogButtonBox.StandardButton.Cancel)
                    self.assert_button_text(cancel, "Abbrechen")
                    self.assertEqual(dialog.entries.toPlainText(), f"{marker} grüßt %s")
                    rejected = []
                    dialog.rejected.connect(lambda: rejected.append(True))
                    dialog.entries.setPlainText("Nicht übernehmen %s")
                    cancel.click()
                    self.assertEqual(rejected, [True])
                    self.assertEqual(dialog.result(), QDialog.DialogCode.Rejected)
                finally:
                    dialog.close()
