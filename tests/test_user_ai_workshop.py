"""Offscreen U04 navigation, prefilled choices, and consent regression tests."""
import shutil
import unittest
from unittest.mock import patch

from test_character_collection import Fixture, ADDON, SOURCE
from character_texts import Character
from character_profiles import load_profile, save_profile
from character_workspace import workspace_path

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserAIWorkshopTests(Fixture, unittest.TestCase):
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
        save_profile(self.character, self.profile, load_profile(self.character))

    def studio(self):
        from main import Studio
        from view_mode import USER
        studio = Studio(ui_settings=QSettings(str(self.root / "ui.ini"), QSettings.IniFormat))
        studio.set_view_mode(USER)
        self.addCleanup(studio.close)
        return studio

    def panel(self):
        studio = self.studio()
        studio.user_home.workshop_button.click()
        self.assertEqual(studio.personal_workspace.section, "ai")
        self.assertTrue(studio.personal_workspace.open_client(self.character.client_root))
        panel = studio.personal_workspace.panel
        return studio, panel, panel.workshop

    def select(self, panel):
        panel.character.setCurrentIndex(panel.characters.index(self.character))
        self.assertEqual(panel.addon.currentText(), ADDON)

    def test_navigation_shared_scope_and_no_request_or_checkpoint(self):
        from view_mode import EXPERT
        with patch("character_generation_dialog.ProviderControl") as provider, \
                patch("character_texts_dialog.CollectionDialog") as collection:
            studio, panel, page = self.panel()
            self.assertTrue(studio.user_navigation.workshop.isChecked())
            self.assertEqual(panel.character.currentIndex(), -1)
            self.assertTrue(all(not b.isEnabled() for b in page.task_buttons.values()))
            self.select(panel)
            self.assertTrue(page.task_buttons["generate"].isEnabled())
            self.assertTrue(page.task_buttons["missing"].isEnabled())
            self.assertTrue(page.task_buttons["revise"].isEnabled())
            self.assertIn("KI-Textwerkstatt", studio.project_status.text())
            selector, addon = panel.character, panel.addon
            studio.user_navigation.personal.click()
            self.assertIs(panel.character, selector)
            self.assertIs(panel.addon, addon)
            self.assertEqual(panel.addon.currentText(), ADDON)
            studio.user_navigation.workshop.click()
            self.assertIs(panel.sections.currentWidget(), page)
            studio.set_view_mode(EXPERT)
            studio.open_personal_texts()
            self.assertIs(panel.sections.currentWidget(), panel.texts_page)
            self.assertFalse(panel.generate_button.isHidden())
            provider.assert_not_called()
            collection.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertFalse(workspace_path(self.character, ADDON).exists())

    def test_tasks_delegate_exact_target_language_and_goal_without_sending(self):
        _, panel, page = self.panel()
        self.select(panel)
        page.language.setCurrentIndex(page.language.findData("enUS"))
        with patch("character_texts_dialog.GenerationDialog") as generation, \
                patch("character_texts_dialog.CollectionDialog") as collection:
            collection.return_value.exec.return_value = QDialog.Rejected
            page.task_buttons["generate"].click()
            generation.assert_called_once_with(self.character, ADDON, panel, initial_locale="enUS")
            for mode in ("missing", "append"):
                page.task_buttons[mode].click()
                collection.assert_called_with(self.character, ADDON, SOURCE, panel,
                                              initial_mode=mode, initial_locale="enUS")
            page.goal.setCurrentIndex(page.goal.findData("concise"))
            page.task_buttons["revise"].click()
            collection.assert_called_with(self.character, ADDON, SOURCE, panel,
                                          initial_mode="revise", initial_locale="enUS", initial_goal="concise")
            page.task_buttons["collection"].click()
            collection.assert_called_with(self.character, ADDON, SOURCE, panel)
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_checkpoint_and_disappearing_character_do_not_redirect_tasks(self):
        _, panel, page = self.panel()
        self.select(panel)
        path = workspace_path(self.character, ADDON)
        path.parent.mkdir()
        path.write_bytes(b"unvalidated checkpoint")
        panel.reload()
        self.assertTrue(page.task_buttons["collection"].isEnabled())
        self.assertIn("Arbeitsstand", page.task_buttons["collection"].text())
        for mode in ("missing", "append", "revise"):
            self.assertFalse(page.task_buttons[mode].isEnabled())
        with patch("character_texts_dialog.CollectionDialog") as collection:
            page.launch("missing")
            collection.assert_not_called()
        other = Character(self.character.client_root, "Other", "Realm", "Alda")
        other.saved_variables.mkdir(parents=True)
        other_path = other.saved_variables / (ADDON + ".lua")
        other_path.write_bytes(SOURCE)
        shutil.rmtree(self.character.saved_variables.parent)
        panel.reload()
        self.assertEqual(panel.character.currentIndex(), -1)
        self.assertEqual(panel.addon.currentIndex(), -1)
        self.assertTrue(all(not b.isEnabled() for b in page.task_buttons.values()))
        self.assertEqual(other_path.read_bytes(), SOURCE)
        self.assertEqual(path.read_bytes(), b"unvalidated checkpoint")

    def test_single_draft_requires_explicit_pool_after_language_change(self):
        from character_generation_dialog import GenerationDialog
        dlg = GenerationDialog(self.character, ADDON, initial_locale="frFR",
                               profile_directory=self.directory)
        self.addCleanup(dlg.close)
        self.assertEqual(dlg.locale.currentText(), "frFR")
        self.assertGreater(dlg.pool.count(), 0)
        self.assertEqual(dlg.pool.currentIndex(), -1)
        self.assertFalse(dlg.preview_button.isEnabled())
        with patch.object(dlg.provider_control, "create") as provider, \
                patch.object(dlg, "_preview") as preview:
            dlg.preview_and_request()
            provider.assert_not_called()
            preview.assert_not_called()
        dlg.pool.setCurrentIndex(0)
        self.assertTrue(dlg.preview_button.isEnabled())
        dlg.locale.setCurrentText("deDE")
        self.assertEqual(dlg.pool.currentIndex(), -1)
        self.assertFalse(dlg.preview_button.isEnabled())
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_collection_presets_keep_no_selection_consent_or_mutation(self):
        from character_collection_dialog import CollectionDialog
        from character_collection import identity
        for mode in ("missing", "append", "revise"):
            with self.subTest(mode=mode), \
                    patch("character_collection_dialog.preview_job") as preview:
                options = {"initial_goal": "variety"} if mode == "revise" else {}
                dlg = CollectionDialog(self.character, ADDON, SOURCE, initial_mode=mode,
                                       initial_locale="enUS", profile_directory=self.directory,
                                       **options)
                self.addCleanup(dlg.close)
                self.assertEqual(dlg.mode.currentData(), mode)
                self.assertEqual(dlg.language.currentData(), "enUS")
                self.assertEqual(dlg.selected(), ())
                self.assertFalse(dlg.start_button.isEnabled())
                if mode == "revise":
                    self.assertEqual(dlg.goal.currentData(), "variety")
                    self.assertEqual({identity(p) for p in dlg.choices},
                                     {identity(p) for p in self.collection.pools})
                if mode == "missing":
                    self.assertTrue(set(map(identity, dlg.choices)).isdisjoint(
                        set(map(identity, self.collection.pools))))
                self.assertTrue(all(dlg.pools.isRowHidden(i) == (p.locale != "enUS")
                                    for i, p in enumerate(dlg.choices)))
                preview.assert_not_called()
                self.assertIsNone(dlg.worker)
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertFalse(workspace_path(self.character, ADDON, self.directory / "workspaces").exists())
