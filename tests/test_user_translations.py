"""Qt U05 tests: exact scope and direction, local-only inspection, existing consent."""
import shutil
import unittest
from unittest.mock import patch

from character_generation import GenerationError
from character_texts import Character
from character_translation_overview import ELIGIBLE, PRESENT
from character_workspace import workspace_path
from test_character_collection import ADDON, SOURCE, Fixture
from test_character_translation import translation_response

try:
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserTranslationTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.app = QApplication.instance() or QApplication([])
        (self.character.client_root / "Wow.exe").touch()
        self.directory = self.root / "profiles"
        for target, result in (("character_profiles.profile_directory", self.directory),
                               ("character_workspace.settings_path", self.root / "settings.json"),
                               ("app_update_dialog.startup_check_supported", False)):
            mock = patch(target, return_value=result)
            mock.start()
            self.addCleanup(mock.stop)

    def studio(self):
        from main import Studio
        from view_mode import USER
        studio = Studio(ui_settings=QSettings(str(self.root / "ui.ini"), QSettings.IniFormat))
        studio.set_view_mode(USER)
        self.addCleanup(studio.close)
        return studio

    def panel(self):
        studio = self.studio()
        studio.user_home.translations_button.click()
        self.assertTrue(studio.user_navigation.translations.isChecked())
        self.assertEqual(studio.personal_workspace.section, "translations")
        self.assertTrue(studio.personal_workspace.open_client(self.character.client_root))
        panel = studio.personal_workspace.panel
        return studio, panel, panel.translation_page

    def select(self, panel):
        panel.character.setCurrentIndex(panel.characters.index(self.character))
        self.assertEqual(panel.addon.currentText(), ADDON)

    def test_navigation_matrix_previews_and_no_ki_request(self):
        from view_mode import EXPERT
        with patch("character_texts_dialog.CollectionDialog") as collection:
            studio, panel, page = self.panel()
            self.assertFalse(page.prepare_button.isEnabled())
            self.assertEqual(panel.character.currentIndex(), -1)
            self.select(panel)
            self.assertEqual(page.table.rowCount(), 3)
            self.assertTrue(page.prepare_button.isEnabled())
            self.assertIn("1 fehlende, übersetzbare", page.summary.text())
            index = next(i for i, row in enumerate(page.visible) if row.identity == ("HELLO", "ziel"))
            page.table.selectRow(index)
            self.assertTrue(all(preview.isReadOnly() for preview in page.previews))
            self.assertEqual(page.table.item(index, 0).data(Qt.UserRole), "HELLO")
            self.assertEqual(page.previews[0].toPlainText(), "Hallo, %s.\nNoch ein Gruss, %s.")
            self.assertEqual(page.previews[1].toPlainText(), "")
            page.status_filter.setCurrentIndex(page.status_filter.findData(PRESENT))
            self.assertEqual(page.table.rowCount(), 1)
            page.table.selectRow(0)
            self.assertEqual(page.previews[1].toPlainText(), "Hello.")
            page.status_filter.setCurrentIndex(0)
            page.search.setText("my action")
            self.assertEqual(page.table.rowCount(), 1)
            self.assertEqual(page.table.item(0, 0).toolTip(), "MY_ACTION")
            selector, addon = panel.character, panel.addon
            studio.user_navigation.personal.click()
            studio.user_navigation.translations.click()
            self.assertIs(panel.character, selector)
            self.assertIs(panel.addon, addon)
            self.assertIs(panel.sections.currentWidget(), page)
            studio.set_view_mode(EXPERT)
            studio.open_personal_texts()
            self.assertIs(panel.sections.currentWidget(), panel.texts_page)
            self.assertFalse(panel.collection_button.isHidden())
            collection.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertFalse(workspace_path(self.character, ADDON).exists())
        self.assertFalse(self.directory.exists())

    def test_exact_direction_preparation_and_no_identical_languages(self):
        _, panel, page = self.panel()
        self.select(panel)
        page.source.setCurrentIndex(page.source.findData("enUS"))
        self.assertFalse(page.prepare_button.isEnabled())
        self.assertIn("unterschiedliche", page.summary.text())
        page.destination.setCurrentIndex(page.destination.findData("frFR"))
        self.assertTrue(page.prepare_button.isEnabled())
        self.assertEqual({r.identity for r in page.rows if r.status == ELIGIBLE}, {("HELLO", "gruppe")})
        with patch("character_texts_dialog.CollectionDialog") as dialog:
            dialog.return_value.exec.return_value = QDialog.Rejected
            page.prepare_button.click()
            dialog.assert_called_once_with(self.character, ADDON, SOURCE, panel,
                                           initial_mode="translate", initial_locale="frFR",
                                           initial_source_locale="enUS")
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_changed_local_inventory_requires_another_explicit_click(self):
        _, panel, page = self.panel()
        self.select(panel)
        changed = SOURCE.replace(b"Hallo euch.", b"Neuer Gruss.")
        self.path.write_bytes(changed)
        with patch("character_texts_dialog.CollectionDialog") as dialog:
            dialog.return_value.exec.return_value = QDialog.Rejected
            page.prepare_button.click()
            dialog.assert_not_called()
            self.assertIn("geändert", page.notice.text())
            page.prepare_button.click()
            dialog.assert_called_once_with(self.character, ADDON, changed, panel,
                                           initial_mode="translate", initial_locale="enUS",
                                           initial_source_locale="deDE")
        self.assertEqual(self.path.read_bytes(), changed)

    def test_checkpoint_and_disappearing_character_keep_scope(self):
        _, panel, page = self.panel()
        self.select(panel)
        path = workspace_path(self.character, ADDON)
        path.parent.mkdir()
        path.write_bytes(b"not yet validated")
        panel.reload()
        self.assertFalse(page.prepare_button.isEnabled())
        self.assertTrue(page.checkpoint_button.isEnabled())
        self.assertFalse(page.checkpoint_button.isHidden())
        with patch("character_texts_dialog.CollectionDialog") as dialog:
            dialog.return_value.exec.return_value = QDialog.Rejected
            page.checkpoint_button.click()
            dialog.assert_called_once_with(self.character, ADDON, SOURCE, panel)
        self.assertEqual(path.read_bytes(), b"not yet validated")
        other = Character(self.character.client_root, "Other", "Realm", self.character.name)
        other.saved_variables.mkdir(parents=True)
        other_path = other.saved_variables / (ADDON + ".lua")
        other_path.write_bytes(SOURCE)
        shutil.rmtree(self.character.saved_variables.parent)
        panel.reload()
        self.assertEqual(panel.character.currentIndex(), -1)
        self.assertEqual(panel.addon.currentIndex(), -1)
        self.assertFalse(page.prepare_button.isEnabled())
        self.assertFalse(page.checkpoint_button.isEnabled())
        self.assertEqual(page.table.rowCount(), 0)
        self.assertEqual(other_path.read_bytes(), SOURCE)

    def test_collection_exact_source_and_target_are_presets_only(self):
        from character_collection_dialog import CollectionDialog
        for kwargs in ({"initial_mode": "translate", "initial_locale": "enUS", "initial_source_locale": "enUS"},
                       {"initial_mode": "translate", "initial_source_locale": "invalid"},
                       {"initial_mode": "missing", "initial_source_locale": "enUS"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(GenerationError):
                CollectionDialog(self.character, ADDON, SOURCE, **kwargs)
        dlg = CollectionDialog(self.character, ADDON, SOURCE, profile_directory=self.directory,
                               initial_mode="translate", initial_locale="frFR", initial_source_locale="enUS")
        self.addCleanup(dlg.close)
        self.assertEqual(dlg.source_language.currentData(), "enUS")
        self.assertEqual(dlg.language.currentData(), "frFR")
        self.assertEqual(dlg.selected(), ())
        self.assertFalse(dlg.start_button.isEnabled())
        dlg.key.setText("fake-key")
        dlg.select_visible()
        self.assertTrue(dlg.start_button.isEnabled())
        with patch.object(dlg, "_preview", return_value=False) as preview, \
                patch("character_collection_dialog.OpenAIProvider.__call__", side_effect=translation_response) as provider:
            dlg.start()
            provider.assert_not_called()
            requests = preview.call_args.args[0].requests
            self.assertEqual(len(requests), 1)
            self.assertEqual((requests[0].source_locale, requests[0].locale), ("enUS", "frFR"))
        self.assertIsNone(dlg.worker)
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertFalse(workspace_path(self.character, ADDON, self.directory / "workspaces").exists())
