"""Local view preference and Windows Qt integration of the first UX slice."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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
    def test_missing_and_invalid_preferences_keep_existing_editor(self):
        for value in (None, "unsupported", "", 42, [USER], True):
            with self.subTest(value=value):
                settings = Settings(value)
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
        self.assertEqual(studio.view_mode, EXPERT)
        self.assertIs(studio.workspaces.currentWidget(), studio.expert_workspace)
        self.assertFalse(self.settings.contains(KEY))
        studio.mode_combo.setCurrentIndex(studio.mode_combo.findData(USER))
        self.assertEqual(studio.view_mode, USER)
        self.assertIs(studio.workspace_stack.currentWidget(), studio.user_home)
        self.assertTrue(studio.mode_actions[USER].isChecked())
        self.assertEqual(read_mode(self.settings), USER)
        reopened = self.create(QSettings(str(self.path), QSettings.IniFormat))
        self.assertEqual(reopened.view_mode, USER)
        self.assertIs(reopened.workspace_stack.currentWidget(), reopened.user_home)
        self.assertTrue(all(not action.isEnabled() for action in reopened.source_actions))

    def test_switching_preserves_same_widgets_drafts_and_tab(self):
        studio = self.create()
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

    def test_enter_activates_focused_user_button_once_on_release(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtTest import QSignalSpy, QTest

        studio = self.create()
        studio.set_view_mode(USER)
        button = studio.user_navigation.personal
        self.show_focus(studio, button)
        spy = QSignalSpy(button.clicked)
        QTest.keyPress(button, Qt.Key.Key_Return)
        self.assertEqual(spy.count(), 0)
        for kind in (QEvent.Type.KeyRelease, QEvent.Type.KeyPress):
            event = QKeyEvent(kind, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier,
                              "\r", True, 1)
            self.app.sendEvent(button, event)
        self.assertEqual(spy.count(), 0)
        QTest.keyRelease(button, Qt.Key.Key_Return)
        self.assertEqual(spy.count(), 1)
        self.assertEqual(studio.personal_workspace.section, "texts")

        self.show_focus(studio, button)
        QTest.keyClick(button, Qt.Key.Key_Enter, Qt.KeyboardModifier.KeypadModifier)
        self.assertEqual(spy.count(), 2)
        self.show_focus(studio, button)
        QTest.keyClick(button, Qt.Key.Key_Space)
        self.assertEqual(spy.count(), 3)

    def test_enter_ignores_disabled_button_and_focus_change(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QSignalSpy, QTest

        studio = self.create()
        studio.set_view_mode(USER)
        button = studio.user_navigation.personal
        other = studio.user_navigation.characters
        self.show_focus(studio, button)
        spy = QSignalSpy(button.clicked)
        other_spy = QSignalSpy(other.clicked)
        QTest.keyRelease(button, Qt.Key.Key_Return)
        QTest.keyPress(button, Qt.Key.Key_Return)
        self.show_focus(studio, other)
        QTest.keyRelease(other, Qt.Key.Key_Return)
        self.show_focus(studio, button)
        button.setEnabled(False)
        QTest.keyClick(button, Qt.Key.Key_Return)
        self.assertEqual(spy.count(), 0)
        self.assertEqual(other_spy.count(), 0)
        self.assertIs(studio.workspace_stack.currentWidget(), studio.user_home)

    def test_enter_preserves_text_expert_and_modal_dialog_behavior(self):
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
        studio.open_personal_texts()
        studio.set_view_mode(USER)
        studio.set_view_mode(EXPERT, persist=False)
        self.assertEqual(read_mode(self.settings), USER)
        self.assertIs(studio.workspaces.currentWidget(), studio.personal_workspace)
        self.assertTrue(all(not a.isEnabled() for a in studio.source_actions))
        studio.workspaces.setCurrentIndex(0)
        self.assertTrue(all(a.isEnabled() for a in studio.source_actions))
