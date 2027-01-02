"""Local view preference and Windows Qt integration of the first UX slice."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from view_mode import EXPERT, KEY, USER, read_mode, valid_mode, write_mode


class Settings:
    def __init__(self, value=None):
        self.data = {} if value is None else {KEY: value}
        self.synced = 0

    def value(self, key, default):
        return self.data.get(key, default)

    def setValue(self, key, value):
        self.data[key] = value

    def sync(self):
        self.synced += 1


class ViewPreferenceTests(unittest.TestCase):
    def test_missing_preference_opens_user_view_without_writing(self):
        for data in ({}, {"updates/check_on_start": False}):
            with self.subTest(data=data):
                settings = Settings()
                settings.data.update(data)
                self.assertEqual(read_mode(settings), USER)
                self.assertEqual(settings.data, data)
                self.assertEqual(settings.synced, 0)

    def test_invalid_stored_preferences_keep_existing_editor(self):
        for value in (None, "unsupported", "", 42, [USER], True):
            with self.subTest(value=value):
                settings = Settings()
                settings.data[KEY] = value
                original = dict(settings.data)
                self.assertEqual(read_mode(settings), EXPERT)
                self.assertEqual(settings.data, original)
                self.assertEqual(settings.synced, 0)

    def test_both_modes_round_trip_without_other_setting_changes(self):
        settings = Settings()
        settings.data["updates/check_on_start"] = False
        for i, mode in enumerate((USER, EXPERT), 1):
            self.assertTrue(valid_mode(mode))
            write_mode(settings, mode)
            self.assertEqual(read_mode(settings), mode)
            self.assertEqual(settings.synced, i)
        self.assertEqual(settings.data, {KEY: EXPERT, "updates/check_on_start": False})

    def test_invalid_mode_is_not_saved(self):
        settings = Settings(USER)
        for mode in (None, "other", 1, [EXPERT]):
            with self.assertRaises(ValueError):
                write_mode(settings, mode)
        self.assertEqual(settings.data, {KEY: USER})
        self.assertEqual(settings.synced, 0)


try:
    from PySide6.QtCore import QSettings, qInstallMessageHandler
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class ViewModeGuiTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "ui.ini"
        self.settings = QSettings(str(self.path), QSettings.IniFormat)
        self.startup = patch("app_update_dialog.startup_check_supported", return_value=False)
        self.startup.start()
        self.addCleanup(self.startup.stop)

    def create(self, settings=None):
        from main import Studio
        studio = Studio(ui_settings=self.settings if settings is None else settings)
        self.addCleanup(self.close_studio, studio)
        return studio

    def close_studio(self, studio):
        studio.changes = {}
        studio.links_dirty = False
        studio.close()
        self.app.processEvents()

    def test_default_and_saved_mode_on_reopen(self):
        studio = self.create()
        self.assertEqual(studio.view_mode, USER)
        self.assertIs(studio.workspace_stack.currentWidget(), studio.user_home)
        self.assertTrue(studio.mode_actions[USER].isChecked())
        self.assertIsNone(studio.personal_workspace.panel)
        self.assertIsNone(studio.user_addons_panel)
        self.assertTrue(all(not action.isEnabled() for action in studio.source_actions))
        self.assertFalse(self.settings.contains(KEY))
        studio.mode_combo.setCurrentIndex(studio.mode_combo.findData(EXPERT))
        self.assertEqual(studio.view_mode, EXPERT)
        self.assertIs(studio.workspaces.currentWidget(), studio.expert_workspace)
        self.assertEqual(read_mode(self.settings), EXPERT)
        reopened = self.create(QSettings(str(self.path), QSettings.IniFormat))
        self.assertEqual(reopened.view_mode, EXPERT)
        self.assertIs(reopened.workspaces.currentWidget(), reopened.expert_workspace)
        self.assertTrue(all(action.isEnabled() for action in reopened.source_actions))
        reopened.mode_actions[USER].trigger()
        user_again = self.create(QSettings(str(self.path), QSettings.IniFormat))
        self.assertEqual(user_again.view_mode, USER)
        self.assertIs(user_again.workspace_stack.currentWidget(), user_again.user_home)
        self.assertTrue(all(not action.isEnabled() for action in user_again.source_actions))

    def test_invalid_stored_mode_is_not_overwritten_on_start(self):
        self.settings.setValue(KEY, "unsupported")
        self.settings.sync()
        studio = self.create()
        self.assertEqual(studio.view_mode, EXPERT)
        self.assertEqual(self.settings.value(KEY), "unsupported")

    def test_project_argument_temporarily_opens_expert_view(self):
        import main
        from contextlib import nullcontext

        # A fresh profile and an existing explicit preference both keep their
        # setting untouched, even when starting with a project directory.
        for explicit in (False, True):
            with self.subTest(explicit=explicit):
                settings = QSettings(str(Path(self.temp.name) / f"cli-{explicit}.ini"),
                                     QSettings.IniFormat)
                if explicit:
                    write_mode(settings, USER)
                studio = self.create(settings)
                self.assertEqual(studio.view_mode, USER)
                app = Mock()
                app.exec.return_value = 0

                def verify_load(path):
                    self.assertEqual(path, Path(self.temp.name))
                    self.assertEqual(studio.view_mode, EXPERT)
                    self.assertIs(studio.workspaces.currentWidget(), studio.expert_workspace)
                    self.assertTrue(all(action.isEnabled() for action in studio.source_actions))

                with patch.object(main, "Studio", return_value=studio), \
                        patch.object(main, "running_app_mutex", return_value=nullcontext()), \
                        patch.object(studio, "load", side_effect=verify_load) as load:
                    self.assertEqual(main.run_studio(app, ["rptextstudio", self.temp.name]), 0)
                    load.assert_called_once_with(Path(self.temp.name))
                self.assertEqual(read_mode(settings), USER)
                self.assertEqual(settings.contains(KEY), explicit)

    def test_switching_preserves_same_widgets_drafts_and_tab(self):
        studio = self.create()
        studio.set_view_mode(EXPERT, persist=False)
        editor, workspace = studio.editor, studio.personal_workspace
        path = Path(self.temp.name) / "example.lua"
        path.write_text("original", encoding="utf-8")
        studio.changes = {path: {("TEST",): ["draft"]}}
        studio.links_dirty = True
        studio.update_status()
        with patch.object(studio, "maybe_save") as save, patch.object(studio, "save_all") as write:
            studio.mode_actions[USER].trigger()
            self.assertFalse(studio.workspaces.isTabVisible(0))
            self.assertFalse(studio.workspaces.isTabEnabled(0))
            self.assertTrue(all(not a.isEnabled() and not a.isVisible() for a in studio.source_actions))
            self.assertIn("Quelltexte:", studio.dirty_status.text())
            self.assertTrue(studio.isWindowModified())
            studio.user_home.character_button.click()
            self.assertIs(studio.workspace_stack.currentWidget(), studio.workspaces)
            self.assertIs(studio.workspaces.currentWidget(), workspace)
            self.assertTrue(studio.user_navigation.characters.isChecked())
            self.assertEqual(studio.personal_workspace.section, "characters")
            studio.user_navigation.personal.click()
            self.assertTrue(studio.user_navigation.personal.isChecked())
            self.assertEqual(studio.personal_workspace.section, "texts")
            studio.user_navigation.home.click()
            self.assertIs(studio.workspace_stack.currentWidget(), studio.user_home)
            studio.mode_actions[EXPERT].trigger()
            self.assertTrue(studio.workspaces.isTabVisible(0))
            self.assertTrue(studio.workspaces.isTabEnabled(0))
            self.assertIs(studio.workspaces.currentWidget(), studio.expert_workspace)
            self.assertTrue(all(a.isEnabled() and a.isVisible() for a in studio.source_actions))
            save.assert_not_called()
            write.assert_not_called()
        self.assertIs(studio.editor, editor)
        self.assertIs(studio.personal_workspace, workspace)
        self.assertEqual(studio.changes[path][("TEST",)], ["draft"])
        self.assertTrue(studio.links_dirty)
        self.assertEqual(path.read_text(encoding="utf-8"), "original")

    def test_modified_title_uses_qt_marker_without_warning(self):
        from app_build_info import window_title

        messages = []
        previous = qInstallMessageHandler(lambda _type, _context, message: messages.append(message))
        try:
            studio = self.create()
            expected_title = window_title() + " [*]"
            self.assertEqual(studio.windowTitle(), expected_title)
            self.assertFalse(studio.isWindowModified())
            path = Path(self.temp.name) / "example.lua"
            for pool_dirty, links_dirty in ((True, False), (False, True), (True, True), (False, False)):
                with self.subTest(pool_dirty=pool_dirty, links_dirty=links_dirty):
                    studio.changes = {path: {("TEST",): ["draft"]}} if pool_dirty else {}
                    studio.links_dirty = links_dirty
                    for mode in (USER, EXPERT):
                        studio.set_view_mode(mode)
                        studio.update_status()
                        self.app.processEvents()
                        self.assertEqual(studio.windowTitle(), expected_title)
                        self.assertEqual(studio.isWindowModified(), pool_dirty or links_dirty)
        finally:
            qInstallMessageHandler(previous)
        self.assertFalse([message for message in messages if "setWindowModified" in message and "placeholder" in message], messages)

    def test_user_buttons_reuse_existing_handlers_only_on_click(self):
        studio = self.create()
        studio.set_view_mode(EXPERT, persist=False)
        with patch.object(studio, "open_user_addon_manager") as addons, \
             patch.object(studio, "open_ai_settings") as ai, \
             patch.object(studio.personal_workspace, "choose_installation") as choose:
            studio.set_view_mode(USER)
            addons.assert_not_called(); ai.assert_not_called(); choose.assert_not_called()
            studio.user_home.addons_button.click()
            studio.user_home.ai_button.click()
            studio.user_home.installation_button.click()
            addons.assert_called_once(); ai.assert_called_once(); choose.assert_called_once()
            self.assertIs(studio.workspace_stack.currentWidget(), studio.workspaces)
            self.assertIs(studio.workspaces.currentWidget(), studio.personal_workspace)

    def show_focus(self, window, widget):
        window.show()
        window.activateWindow()
        self.app.processEvents()
        widget.setFocus()
        self.app.processEvents()
        self.assertTrue(widget.hasFocus())

    def test_space_activates_focused_user_button(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QSignalSpy, QTest

        studio = self.create()
        studio.set_view_mode(USER)
        button = studio.user_navigation.personal
        self.show_focus(studio, button)
        spy = QSignalSpy(button.clicked)
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            QTest.keyClick(button, key)
        self.assertEqual(spy.count(), 0)
        QTest.keyClick(button, Qt.Key.Key_Space)
        self.assertEqual(spy.count(), 1)
        self.assertEqual(studio.personal_workspace.section, "texts")

    def test_native_enter_text_expert_and_modal_dialog_behavior(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QSignalSpy, QTest
        from PySide6.QtWidgets import QDialog, QPlainTextEdit, QPushButton, QVBoxLayout

        studio = self.create()
        studio.set_view_mode(USER)
        editor = QPlainTextEdit(studio.user_home.widget())
        studio.user_home.widget().layout().addWidget(editor)
        self.show_focus(studio, editor)
        nav_spy = QSignalSpy(studio.user_navigation.personal.clicked)
        QTest.keyClicks(editor, "RP")
        QTest.keyClick(editor, Qt.Key.Key_Return)
        self.assertEqual(editor.toPlainText(), "RP\n")
        self.assertEqual(nav_spy.count(), 0)

        dialog = QDialog(studio)
        self.addCleanup(dialog.close)
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit(dialog)
        default = QPushButton("Bestätigen", dialog)
        layout.addWidget(text)
        layout.addWidget(default)
        default.setDefault(True)
        dialog_spy = QSignalSpy(default.clicked)
        self.show_focus(dialog, text)
        QTest.keyClick(text, Qt.Key.Key_Return)
        self.assertEqual(text.toPlainText(), "\n")
        self.assertEqual(dialog_spy.count(), 0)
        self.show_focus(dialog, default)
        QTest.keyPress(default, Qt.Key.Key_Return)
        self.assertEqual(dialog_spy.count(), 1)
        QTest.keyRelease(default, Qt.Key.Key_Return)
        self.assertEqual(dialog_spy.count(), 1)
        dialog.close()

        studio.set_view_mode(EXPERT)
        button = QPushButton("Expertentest", studio.expert_scroll.widget())
        studio.expert_scroll.widget().layout().addWidget(button)
        self.show_focus(studio, button)
        expert_spy = QSignalSpy(button.clicked)
        QTest.keyClick(button, Qt.Key.Key_Return)
        self.assertEqual(expert_spy.count(), 0)
        self.assertEqual(nav_spy.count(), 0)

    def test_expert_personal_tab_restored_and_temporary_override_not_persisted(self):
        studio = self.create()
        studio.set_view_mode(EXPERT, persist=False)
        studio.open_personal_texts()
        studio.set_view_mode(USER)
        studio.set_view_mode(EXPERT, persist=False)
        self.assertEqual(read_mode(self.settings), USER)
        self.assertIs(studio.workspaces.currentWidget(), studio.personal_workspace)
        self.assertTrue(all(not a.isEnabled() for a in studio.source_actions))
        studio.workspaces.setCurrentIndex(0)
        self.assertTrue(all(a.isEnabled() for a in studio.source_actions))
