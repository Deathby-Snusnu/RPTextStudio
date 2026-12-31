"""Offscreen U06: shared scope, read-only scenario preview and stale-data handling."""
import shutil
import unittest
from unittest.mock import patch

from character_simulator import PERSONAL, STANDARD, WEIGHTED
from test_character_comparison import ADDON, SAVED, SOURCE, Fixture

try:
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserSimulatorTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.app = QApplication.instance() or QApplication([])
        (self.root / "Wow.exe").touch()
        (self.source.parents[2] / (ADDON + ".toc")).write_text("## Version: 0.7.9\n", encoding="utf-8")
        mock = patch("app_update_dialog.startup_check_supported", return_value=False)
        mock.start()
        self.addCleanup(mock.stop)

    def panel(self):
        from main import Studio
        from view_mode import USER
        studio = Studio(ui_settings=QSettings(str(self.root / "ui.ini"), QSettings.IniFormat))
        studio.set_view_mode(USER)
        self.addCleanup(studio.close)
        studio.user_home.simulator_button.click()
        self.assertTrue(studio.user_navigation.simulator.isChecked())
        self.assertEqual(studio.personal_workspace.section, "simulator")
        self.assertTrue(studio.personal_workspace.open_client(self.root))
        panel = studio.personal_workspace.panel
        return studio, panel, panel.simulator_page

    def choose(self, panel, page, key="AGREE", context="ziel"):
        panel.character.setCurrentIndex(panel.characters.index(self.char))
        self.assertEqual(panel.addon.currentText(), ADDON)
        index = next(i for i, row in enumerate(page.visible) if (row.key, row.context) == (key, context))
        page.table.selectRow(index)
        return index

    def test_navigation_explicit_pool_literal_preview_and_no_mutation(self):
        from view_mode import EXPERT
        with patch("character_texts_dialog.GenerationDialog") as generation, \
                patch("character_texts_dialog.CollectionDialog") as collection:
            studio, panel, page = self.panel()
            self.assertEqual(panel.character.currentIndex(), -1)
            self.assertFalse(page.sample_button.isEnabled())
            index = self.choose(panel, page)
            self.assertTrue(page.output.isReadOnly())
            self.assertEqual(page.table.item(index, 0).data(Qt.UserRole), "AGREE")
            self.assertFalse(page.pet_name.isEnabled())
            self.assertEqual(page.output.toPlainText(), "")
            page.variant.setCurrentIndex(1)
            self.assertFalse(page.batch_button.isEnabled())
            page.sample_button.click()
            self.assertIn("Zielname", page.output.toPlainText())
            page.target_name.setText("Testgegner")
            self.assertEqual(page.output.toPlainText(), "")
            page.sample_button.click()
            self.assertIn("SameName: Mein Ziel Testgegner", page.output.toPlainText())
            selector, addon = panel.character, panel.addon
            studio.user_navigation.personal.click()
            studio.user_navigation.simulator.click()
            self.assertIs(panel.character, selector)
            self.assertIs(panel.addon, addon)
            self.assertIs(panel.sections.currentWidget(), page)
            studio.set_view_mode(EXPERT)
            studio.open_personal_texts()
            self.assertIs(panel.sections.currentWidget(), panel.texts_page)
            generation.assert_not_called()
            collection.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SAVED)
        self.assertEqual(self.other_path.read_bytes(), SAVED)
        self.assertEqual(self.source.read_text(encoding="utf-8"), SOURCE)

    def test_weighted_test_value_never_changes_saved_priority(self):
        _, panel, page = self.panel()
        self.choose(panel, page, context="gruppe")
        self.assertEqual(page.priority.value(), 40)
        page.mode.setCurrentIndex(page.mode.findData(WEIGHTED))
        self.assertTrue(page.priority.isEnabled())
        page.priority.setValue(0)
        page.batch_button.click()
        self.assertIn("0 persönlich, 10 Standard, 0 ohne Ausgabe", page.notice.text())
        self.assertNotIn("Persönlich · Variante", page.output.toPlainText())
        page.priority.setValue(100)
        page.batch_button.click()
        self.assertIn("10 persönlich, 0 Standard, 0 ohne Ausgabe", page.notice.text())
        self.assertEqual(self.path.read_bytes(), SAVED)

    def test_stale_source_requires_new_pool_selection(self):
        _, panel, page = self.panel()
        self.choose(panel, page, context="gruppe")
        page.mode.setCurrentIndex(page.mode.findData(STANDARD))
        page.variant.setCurrentIndex(2)
        changed = SOURCE.replace("Genau", "Geändert")
        self.source.write_text(changed, encoding="utf-8")
        page.sample_button.click()
        self.assertIn("geändert", page.notice.text())
        self.assertFalse(page.sample_button.isEnabled())
        self.assertEqual(page.output.toPlainText(), "")
        self.choose(panel, page, context="gruppe")
        page.variant.setCurrentIndex(2)
        page.sample_button.click()
        self.assertIn("Geändert", page.output.toPlainText())
        self.assertEqual(self.path.read_bytes(), SAVED)

    def test_language_filter_and_removed_character_no_retarget(self):
        _, panel, page = self.panel()
        self.choose(panel, page, context="gruppe")
        page.sample_button.click()
        self.assertNotEqual(page.output.toPlainText(), "")
        page.language.setCurrentIndex(page.language.findData("enUS"))
        self.assertEqual(page.output.toPlainText(), "")
        self.assertFalse(page.sample_button.isEnabled())
        self.assertEqual(page.table.rowCount(), 1)
        page.table.selectRow(0)
        page.variant.setCurrentIndex(1)
        page.sample_button.click()
        self.assertIn("SameName: Sure", page.output.toPlainText())
        shutil.rmtree(self.char.saved_variables.parent)
        panel.reload()
        self.assertEqual(panel.character.currentIndex(), -1)
        self.assertEqual(panel.addon.currentIndex(), -1)
        self.assertFalse(page.sample_button.isEnabled())
        self.assertEqual(page.table.rowCount(), 0)
        self.assertEqual(page.output.toPlainText(), "")
        self.assertEqual(self.other_path.read_bytes(), SAVED)

    def test_standard_preview_without_personal_file_and_no_weighted_claim(self):
        self.path.unlink()
        _, panel, page = self.panel()
        self.choose(panel, page, context="gruppe")
        page.mode.setCurrentIndex(page.mode.findData(WEIGHTED))
        self.assertFalse(page.sample_button.isEnabled())
        page.mode.setCurrentIndex(page.mode.findData(STANDARD))
        page.variant.setCurrentIndex(1)
        page.sample_button.click()
        self.assertIn("SameName: Ja", page.output.toPlainText())
        self.assertFalse(self.path.exists())
