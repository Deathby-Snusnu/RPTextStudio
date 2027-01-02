"""Cross-page U01–U08 smoke test with disposable synthetic client data.

Optional RPTEXTSTUDIO_UX_CAPTURE_DIR writes Qt widget screenshots at two
verified viewport sizes and a font/geometry manifest. No installed client,
account, API key, external link, request or real SavedVariables are needed.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import shutil
import unittest
from unittest.mock import patch

from ai_provider_settings import ProviderPreferences
from character_profiles import CharacterProfile, load_profile, save_profile
from character_contacts import ContactBook, load_book, new_contact, save_book
from character_relationships import RelatedCharacter
from character_texts import discover_characters, inventory_from_bytes
from dev_ux_fixture import ADDON, character_data, create_ux_fixture
from character_text_transfer import export_bundle, parse_bundle
from character_workspace import workspace_path
from view_mode import EXPERT, USER
from wow_detection import inspect_client

try:
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtGui import QFontInfo, QRawFont
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton, QScrollArea, QVBoxLayout, QWidget
except ImportError:
    QApplication = None


class AcceptanceFixtureTests(unittest.TestCase):
    def test_synthetic_data_strictly_parseable_and_distinct(self):
        for marker in ("Alpha", "Beta", "Gamma", "Delta", "Frueher"):
            raw = character_data(marker)
            inventory = inventory_from_bytes(raw, ADDON)
            self.assertTrue(inventory.present)
            self.assertFalse(inventory.warnings)
            bundle = parse_bundle(export_bundle(raw, ADDON))
            self.assertEqual(len(bundle.pools), 4)
            self.assertTrue(all(marker in entry for pool in bundle.pools for entry in pool.entries))
        self.assertNotEqual(character_data("Alpha"), character_data("Beta"))

    def test_manual_fixture_is_new_verified_and_never_overwritten(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "test-clients"
            fixture = create_ux_fixture(root)
            for client, expected in ((fixture.client_a, (fixture.first, fixture.second)),
                                     (fixture.client_b, (fixture.third, fixture.fourth))):
                candidate = inspect_client(client, "synthetische Abnahme")
                self.assertIsNotNone(candidate)
                self.assertTrue(candidate.verified)
                self.assertEqual((client / "Wow.exe").stat().st_size, 0)
                self.assertEqual(set(discover_characters(client)), set(expected))
            for character, marker in ((fixture.first, "Alpha"), (fixture.second, "Beta"),
                                      (fixture.third, "Gamma"), (fixture.fourth, "Delta")):
                self.assertEqual((character.saved_variables / f"{ADDON}.lua").read_bytes(),
                                 character_data(marker))
            self.assertEqual(fixture.backup.read_bytes(), character_data("Frueher"))
            # Repeated invocation on the same path must fail before any writes,
            # even after a manual edit was made in that test client.
            edited = fixture.first.saved_variables / f"{ADDON}.lua"
            edited.write_bytes(b"test edit")
            before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with self.assertRaises(FileExistsError):
                create_ux_fixture(root)
            after = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(before, after)


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class UserWorkspaceAcceptance(unittest.TestCase):
    def setUp(self):
        from ui_language import create_qt_application, install_german_dialog_translator
        self.app = QApplication.instance() or create_qt_application([])
        already_installed = hasattr(self.app, "_rptextstudio_qt_translator")
        translator = install_german_dialog_translator(self.app)
        if not already_installed:
            def remove_test_translator():
                self.app.removeTranslator(translator)
                del self.app._rptextstudio_qt_translator
                translator.deleteLater()
            self.addCleanup(remove_test_translator)
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.state = self.root / "local-state"
        self.state.mkdir()
        self.ui_settings = QSettings(str(self.root / "test-ui.ini"), QSettings.IniFormat)
        for module in ("character_profiles", "character_contacts", "character_workspace",
                       "wow_client_profiles", "wow_installations", "ai_provider_settings"):
            self.hook(module + ".settings_path", return_value=self.state / "installations.json")
        self.hook("app_update_dialog.startup_check_supported", return_value=False)
        self.hook("user_settings_status.read_preferences", return_value=ProviderPreferences())
        self.hook("user_addon_manager_gui.github_api_status",
                  return_value={"remaining": None, "limit": None, "cached": 0, "blocked_seconds": 0})
        self.network = self.hook("socket.socket.connect", side_effect=AssertionError("Unerwartete Netzwerkverbindung"))
        self.network_ex = self.hook("socket.socket.connect_ex", side_effect=AssertionError("Unerwartete Netzwerkverbindung"))
        self.web = self.hook("urllib.request.urlopen", side_effect=AssertionError("Unerwartete HTTP-Anfrage"))
        self.browser = self.hook("PySide6.QtGui.QDesktopServices.openUrl", return_value=False)
        self.update = self.hook("app_update_dialog.check_for_update", side_effect=AssertionError("Unerwartete Update-Abfrage"))
        self.generation = self.hook("character_texts_dialog.GenerationDialog", side_effect=AssertionError("Unerwarteter KI-Dialog"))
        self.collection = self.hook("character_texts_dialog.CollectionDialog", side_effect=AssertionError("Unerwarteter KI-Dialog"))
        fixture = create_ux_fixture(self.root / "test-clients")
        self.client_a, self.client_b = fixture.client_a, fixture.client_b
        self.first, self.second = fixture.first, fixture.second
        self.third, self.fourth = fixture.third, fixture.fourth
        self.backup = fixture.backup
        self.profile = CharacterProfile("Arko Testbart", race="Zwerg", character_class="Jäger",
                                        lore="Eine frei erfundene Testfigur für die UI-Abnahme.",
                                        personality="Gelassen, freundlich und neugierig.")
        save_profile(self.first, self.profile, load_profile(self.first))
        contact = new_contact(RelatedCharacter("Fiora Testfreundin", "Gemeinsame Reisen"))
        save_book(self.first, ContactBook((contact,), ()), load_book(self.first), subject_name=self.profile.name)
        candidates = [inspect_client(root, "synthetische Abnahme") for root in (self.client_a, self.client_b)]
        self.assertTrue(all(c is not None and c.verified for c in candidates))
        self.hook("user_addon_manager_gui.load_paths", return_value=[])
        self.hook("user_addon_manager_gui.discover_wow_installations", return_value=candidates)
        self.capture_dir = os.environ.get("RPTEXTSTUDIO_UX_CAPTURE_DIR")
        self.captures = []
        if self.capture_dir:
            # Offscreen on the previous Windows runner produced tofu boxes.
            # Do not publish a readable-looking manifest without real glyphs.
            sample = "RPTextStudio ÄÖÜäöüß éèàçœ…"
            raw = QRawFont.fromFont(self.app.font())
            self.assertTrue(raw.isValid(), "Keine gültige Qt-Vorschauschrift")
            glyphs = raw.glyphIndexesForString(sample)
            self.assertEqual(len(glyphs), len(sample))
            self.assertTrue(all(glyphs), "Vorschauschrift enthält fehlende Glyphen")
            self.font_family = QFontInfo(self.app.font()).family()
        self.before = self.fixture_bytes()

    def hook(self, target, **kwargs):
        p = patch(target, **kwargs)
        result = p.start()
        self.addCleanup(p.stop)
        return result

    def fixture_bytes(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for folder in (self.client_a, self.client_b, self.state)
                for p in folder.rglob("*") if p.is_file()}

    def studio(self):
        from main import Studio
        studio = Studio(ui_settings=self.ui_settings)
        # Windows otherwise limits resize tracking to the runner's desktop size.
        studio.setMaximumSize(4096, 4096)
        studio.app_updates.settings = self.ui_settings
        self.addCleanup(self.close_studio, studio)
        studio.show()
        self.app.processEvents()
        return studio

    def await_idle(self, panel):
        for _ in range(500):
            if not panel.navigation_blocked():
                return
            QTest.qWait(20)
        self.fail("Lokale AddOn-Prüfung wurde nicht innerhalb von 10 Sekunden abgeschlossen.")

    def close_studio(self, studio):
        panel = studio.user_addons_panel
        if panel is not None:
            self.await_idle(panel)
        studio.changes = {}
        studio.links_dirty = False
        studio.close()
        self.app.processEvents()

    @staticmethod
    def enclosing_scrolls(widget):
        parent = widget.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                yield parent
            parent = parent.parentWidget()

    def action_visible(self, widget):
        return widget.isVisible() and all(
            scroll.viewport().rect().contains(widget.rect().translated(
                widget.mapTo(scroll.viewport(), widget.rect().topLeft())))
            for scroll in self.enclosing_scrolls(widget))

    def verify_action_reachability(self, actions):
        results = []
        for action in actions:
            initial = self.action_visible(action)
            scrolls = list(self.enclosing_scrolls(action))
            offsets = [(s.horizontalScrollBar().value(), s.verticalScrollBar().value()) for s in scrolls]
            for scroll in scrolls:
                scroll.ensureWidgetVisible(action, 0, 0)
                self.app.processEvents()
            reached = self.action_visible(action)
            results.append({"label": action.text(), "initially_visible": initial, "scroll_reachable": reached})
            self.assertTrue(reached, f"Aktion nicht vollständig erreichbar: {action.text()}")
            for scroll, (x, y) in zip(scrolls, offsets):
                scroll.horizontalScrollBar().setValue(x)
                scroll.verticalScrollBar().setValue(y)
            self.app.processEvents()
        return results

    def capture(self, studio, name, actions=()):
        dest = Path(self.capture_dir) if self.capture_dir else None
        if dest is not None:
            dest.mkdir(parents=True, exist_ok=True)
        for width, height in ((1320, 800), (1024, 768)):
            with self.subTest(page=name, requested=f"{width}x{height}"):
                studio.resize(width, height)
                self.app.processEvents()
                QTest.qWait(20)
                # Must hold even without capture: no hidden editor may force
                # a larger window and invalidate the compact viewport test.
                self.assertEqual((studio.width(), studio.height()), (width, height),
                                 f"Mindestgröße für {name}: {studio.minimumSizeHint()}")
                visible_scrolls = [scroll for scroll in studio.findChildren(QScrollArea)
                                   if scroll.isVisible()]
                for scroll in visible_scrolls:
                    scroll.horizontalScrollBar().setValue(0)
                    scroll.verticalScrollBar().setValue(0)
                    self.assertGreater(scroll.viewport().width(), 0)
                    self.assertGreater(scroll.viewport().height(), 0)
                self.app.processEvents()
                action_checks = self.verify_action_reachability(actions)
                if dest is None:
                    continue
                pixmap = studio.grab()
                filename = f"{name}-{width}x{height}.png"
                target = dest / filename
                self.assertFalse(target.exists(), "Screenshot-Verzeichnis muss neu sein.")
                self.assertFalse(pixmap.isNull())
                dpr = pixmap.devicePixelRatio()
                self.assertAlmostEqual(pixmap.width(), width * dpr, delta=1)
                self.assertAlmostEqual(pixmap.height(), height * dpr, delta=1)
                self.assertTrue(pixmap.save(str(target), "PNG"))
                self.captures.append({"file": filename, "requested": [width, height],
                                      "actual_widget": [studio.width(), studio.height()],
                                      "image_pixels": [pixmap.width(), pixmap.height()],
                                      "device_pixel_ratio": dpr,
                                      "action_checks": action_checks,
                                      "scroll_ranges": [
                                          {"viewport": [scroll.viewport().width(), scroll.viewport().height()],
                                           "horizontal": scroll.horizontalScrollBar().maximum(),
                                           "vertical": scroll.verticalScrollBar().maximum()}
                                          for scroll in visible_scrolls]})
        studio.resize(1320, 800)
        self.app.processEvents()

    def test_inactive_workspace_does_not_inflate_active_page(self):
        from workspace_layout import ActivePageStack
        stack = ActivePageStack()
        self.addCleanup(stack.close)
        small, tall = QWidget(), QWidget()
        for page, height in ((small, 60), (tall, 900)):
            layout = QVBoxLayout(page)
            button = QPushButton("Testaktion")
            button.setMinimumHeight(height)
            layout.addWidget(button)
            stack.addWidget(page)
        stack.setCurrentWidget(small)
        self.assertIs(stack.currentWidget(), small)
        self.assertLess(stack.minimumSizeHint().height(), 200)
        self.assertLess(stack.layout().minimumSize().height(), 200)
        stack.setCurrentWidget(tall)
        self.assertGreaterEqual(stack.minimumSizeHint().height(), 900)
        stack.setCurrentWidget(small)
        self.assertLess(stack.layout().minimumSize().height(), 200)
        self.assertEqual(self.fixture_bytes(), self.before)
        self.assert_no_external_calls()

    def test_workspace_scroll_reaches_wide_and_tall_controls(self):
        from workspace_layout import scroll_body
        host = QWidget()
        self.addCleanup(host.close)
        scroll, body, layout = scroll_body(host)
        body.setMinimumSize(1500, 1100)
        layout.addStretch(1)
        button = QPushButton("Testaktion")
        layout.addWidget(button, 0, Qt.AlignRight)
        host.resize(640, 480)
        host.show()
        self.app.processEvents()
        self.assertEqual((host.width(), host.height()), (640, 480))
        self.assertGreater(scroll.horizontalScrollBar().maximum(), 0)
        self.assertGreater(scroll.verticalScrollBar().maximum(), 0)
        scroll.ensureWidgetVisible(button, 0, 0)
        self.app.processEvents()
        point = button.mapTo(scroll.viewport(), button.rect().center())
        self.assertTrue(scroll.viewport().rect().contains(point))
        self.assertEqual(self.fixture_bytes(), self.before)
        self.assert_no_external_calls()

    def write_manifest(self):
        if self.capture_dir:
            path = Path(self.capture_dir) / "manifest.json"
            self.assertFalse(path.exists())
            path.write_text(json.dumps({
                "kind": "Qt-source-preview",
                "platform": self.app.platformName(),
                "font_family": self.font_family,
                "glyph_check": "passed",
                "commit": os.environ.get("RPTEXTSTUDIO_UX_COMMIT", "local-not-recorded"),
                "synthetic_data_only": True, "manual_visual_acceptance": "pending",
                "captures": self.captures,
            }, indent=2) + "\n", encoding="utf-8")

    def assert_no_external_calls(self):
        for guard in (self.network, self.network_ex, self.web, self.browser, self.update, self.generation, self.collection):
            guard.assert_not_called()

    def test_u01_to_u08_shared_target_and_expert_draft(self):
        studio = self.studio()
        studio.set_view_mode(EXPERT, persist=False)
        editor = studio.editor
        draft_file = self.root / "fictitious-draft.lua"
        draft_file.write_text("Original", encoding="utf-8")
        studio.changes = {draft_file: {("TEST",): ["Ungespeicherter Entwurf"]}}
        studio.links_dirty = True
        studio.set_view_mode(USER)
        self.capture(studio, "00-startseite")
        self.assertIsNone(studio.personal_workspace.panel)
        studio.user_home.addons_button.click()
        addons = studio.user_addons_panel
        self.await_idle(addons)
        self.assertEqual(len(addons.candidates), 2)
        self.assertIsNone(addons.current_target())
        addons.installations.setCurrentIndex(next(i for i, c in enumerate(addons.candidates)
                                                   if c.client_root == self.client_a))
        self.await_idle(addons)
        self.assertEqual(addons.current_target(), self.client_a / "Interface" / "AddOns")
        self.assertEqual(addons.installed[ADDON].state, "Installiert")
        self.assertEqual(addons.installed[ADDON].version, "0.7.9")
        self.assertTrue(studio.user_navigation.addons.isChecked())
        self.capture(studio, "01-addons")

        addons.character_texts_button.click()
        panel = studio.personal_workspace.panel
        self.assertEqual(panel.client_root, self.client_a)
        self.assertEqual(panel.character.currentIndex(), -1)
        self.assertFalse(panel.overview.profile_button.isEnabled())
        panel.character.setCurrentIndex(panel.characters.index(self.first))
        self.assertTrue(studio.user_navigation.characters.isChecked())
        self.assertEqual(panel.overview.character(), self.first)
        self.assertEqual(panel.overview.fields["name"].text(), self.profile.name)
        self.assertIn("Fiora", panel.overview.contacts.toPlainText())
        self.capture(studio, "02-charaktere", (panel.overview.profile_button, panel.overview.contacts_button))

        studio.user_navigation.personal.click()
        selector = panel.character
        addon_selector = panel.addon
        self.assertEqual(panel.addon.currentText(), ADDON)
        self.assertEqual(panel.snapshot, character_data("Alpha"))
        panel.locale.setCurrentIndex(panel.locale.findData("deDE"))
        row = next(i for i, p in enumerate(panel.visible_pools) if (p.key, p.context) == ("AGREE", "ziel"))
        panel.table.selectRow(row)
        self.assertTrue(panel.edit_button.isEnabled())
        self.capture(studio, "03-rp-texte", (panel.add_button, panel.edit_button, panel.delete_button, panel.comparison_button, panel.more_button))

        studio.user_navigation.workshop.click()
        self.assertEqual(panel.workshop.state.character, self.first)
        self.assertTrue(panel.workshop.task_buttons["generate"].isEnabled())
        self.capture(studio, "04-ki-werkstatt", tuple(panel.workshop.task_buttons.values()))

        studio.user_navigation.translations.click()
        translations = panel.translation_page
        self.assertEqual(translations.state.character, self.first)
        self.assertGreater(translations.table.rowCount(), 0)
        translations.table.selectRow(0)
        self.assertEqual(translations.state.checkpoint, "absent")
        self.assertTrue(translations.checkpoint_button.isHidden())
        self.capture(studio, "05-uebersetzungen", (translations.prepare_button,))
        checkpoint = workspace_path(self.first, ADDON)
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        checkpoint.write_bytes(b"synthetic checkpoint")
        panel.reload()
        self.assertEqual(translations.state.checkpoint, "present")
        self.assertTrue(translations.checkpoint_button.isEnabled())
        self.assertFalse(translations.prepare_button.isEnabled())
        for width, height in ((1320, 800), (1024, 768)):
            with self.subTest(page="05-uebersetzungen-checkpoint", requested=f"{width}x{height}"):
                studio.resize(width, height)
                self.app.processEvents()
                self.assertEqual((studio.width(), studio.height()), (width, height))
                self.verify_action_reachability((translations.checkpoint_button,))
        checkpoint.unlink()
        panel.reload()

        studio.user_navigation.simulator.click()
        simulator = panel.simulator_page
        row = next(i for i, r in enumerate(simulator.visible) if (r.key, r.context) == ("AGREE", "ziel"))
        simulator.table.selectRow(row)
        simulator.target_name.setText("Testziel")
        simulator.variant.setCurrentIndex(1)
        simulator.sample_button.click()
        self.assertIn("Alpha grüßt Testziel", simulator.output.toPlainText())
        self.capture(studio, "06-simulator", (simulator.sample_button, simulator.batch_button, simulator.clear_button))

        studio.user_navigation.backup.click()
        backup = panel.backup_page
        self.assertEqual([x.name for x in backup.entries], [self.backup.name])
        self.assertFalse(backup.restore.isEnabled())
        backup.table.selectRow(0)
        self.assertTrue(backup.restore.isEnabled())
        self.capture(studio, "07-sichern", (backup.package_export, backup.package_import, backup.collection_export, backup.collection_import, backup.restore))

        studio.user_navigation.settings.click()
        self.assertTrue(studio.user_navigation.settings.isChecked())
        self.assertIn("2 zuletzt erkannte Charaktere", studio.user_settings.installation_status.text())
        self.capture(studio, "08-einstellungen")
        self.assertIs(panel.character, selector)
        self.assertIs(panel.addon, addon_selector)
        self.assertEqual(panel.characters[selector.currentIndex()], self.first)

        # Same in-game name, different account/realm: no stale data from Alpha.
        studio.user_navigation.characters.click()
        selector.setCurrentIndex(panel.characters.index(self.second))
        self.assertEqual(panel.overview.character(), self.second)
        self.assertNotEqual(panel.overview.fields["name"].text(), self.profile.name)
        studio.user_navigation.personal.click()
        self.assertEqual(panel.snapshot, character_data("Beta"))
        studio.user_navigation.simulator.click()
        self.assertEqual(simulator.target_name.text(), "")
        self.assertEqual(simulator.output.toPlainText(), "")
        studio.user_navigation.backup.click()
        self.assertEqual(backup.entries, ())
        self.assertFalse(backup.restore.isEnabled())

        # New client, identical account, realm and name: require explicit choice.
        studio.user_navigation.addons.click()
        addons.installations.setCurrentIndex(next(i for i, c in enumerate(addons.candidates)
                                                   if c.client_root == self.client_b))
        self.await_idle(addons)
        addons.character_texts_button.click()
        fresh = studio.personal_workspace.panel
        self.assertIsNot(fresh, panel)
        self.assertEqual(fresh.client_root, self.client_b)
        self.assertEqual(fresh.character.currentIndex(), -1)
        fresh.character.setCurrentIndex(fresh.characters.index(self.third))
        studio.user_navigation.personal.click()
        self.assertEqual(fresh.snapshot, character_data("Gamma"))
        studio.user_navigation.backup.click()
        self.assertEqual(fresh.backup_page.entries, ())
        studio.set_view_mode(EXPERT)
        self.assertIs(studio.editor, editor)
        self.assertEqual(studio.changes[draft_file][("TEST",)], ["Ungespeicherter Entwurf"])
        self.assertTrue(studio.links_dirty)
        self.assertEqual(draft_file.read_text(encoding="utf-8"), "Original")
        self.assertEqual(self.fixture_bytes(), self.before)
        self.assert_no_external_calls()
        self.write_manifest()

    def test_removed_character_no_retarget_across_all_personal_pages(self):
        studio = self.studio()
        studio.set_view_mode(USER)
        studio.open_characters()
        self.assertTrue(studio.personal_workspace.open_client(self.client_a))
        panel = studio.personal_workspace.panel
        panel.character.setCurrentIndex(panel.characters.index(self.first))
        studio.open_personal_texts()
        self.assertEqual(panel.snapshot, character_data("Alpha"))
        shutil.rmtree(self.first.saved_variables.parent)
        # Repeated entry must not silently target the remaining same-name character.
        for name in ("personal", "workshop", "translations", "simulator", "backup", "characters"):
            with self.subTest(page=name):
                getattr(studio.user_navigation, name).click()
                self.assertEqual(panel.character.currentIndex(), -1)
                self.assertIsNone(panel.snapshot)
        self.assertFalse(panel.overview.profile_button.isEnabled())
        studio.open_backup()
        self.assertFalse(panel.backup_page.package_import.isEnabled())
        self.assertFalse(panel.backup_page.restore.isEnabled())
        self.assertEqual((self.second.saved_variables / (ADDON + ".lua")).read_bytes(), character_data("Beta"))
        self.assert_no_external_calls()


if __name__ == "__main__":
    unittest.main()
