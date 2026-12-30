"""U02: character overview shares identity and existing audited profile/contact storage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch

from character_contacts import ContactBook, book_path, load_book, new_contact, save_book
from character_profiles import CharacterProfile, load_profile, profile_path, save_profile
from character_relationships import RelatedCharacter
from character_texts import Character
from view_mode import USER, EXPERT

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class CharacterOverviewTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.client = self.root / "WoW-Test"
        (self.client / "Interface" / "AddOns").mkdir(parents=True)
        (self.client / "Wow.exe").touch()
        self.first = self.create_character("A", "Realm1", "Biergar")
        self.second = self.create_character("B", "Realm2", "Biergar")
        # Isolate all local profile/relationship access to the fixture.
        for module in ("character_profiles", "character_contacts"):
            hook = patch(module + ".settings_path", return_value=self.root / "settings.json")
            hook.start()
            self.addCleanup(hook.stop)
        self.profile = CharacterProfile("Biergar Fassbart", race="Zwerg",
                                        character_class="Jäger", lore="<b>Kein HTML</b>",
                                        relationships="Familie Fassbart")
        save_profile(self.first, self.profile, load_profile(self.first))
        self.contact = new_contact(RelatedCharacter("Ragna", "Schwester"))
        save_book(self.first, ContactBook((self.contact,), (self.contact.id,)),
                  load_book(self.first), subject_name=self.profile.name)

    def create_character(self, account, realm, name):
        char = Character(self.client, account, realm, name)
        char.saved_variables.mkdir(parents=True)
        (char.saved_variables / "RPChatMod.lua").write_text(
            'RPChatMod_CharacterDB = { personalTextsByLocale = { deDE = { TEST = {"'
            + account + '"} } } }', encoding="utf-8")
        return char

    def page(self, section="characters"):
        from character_workspace_page import CharacterWorkspacePage
        page = CharacterWorkspacePage()
        self.addCleanup(page.close)
        page.set_section(section)
        self.assertTrue(page.open_client(self.client))
        return page

    def test_explicit_character_identity_and_local_only_overview(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch("character_texts_dialog.read_personal_bytes") as read:
            page = self.page()
            panel, overview = page.panel, page.panel.overview
            self.assertEqual(panel.character.currentIndex(), -1)
            self.assertFalse(overview.profile_button.isEnabled())
            panel.character.setCurrentIndex(0)
            self.assertEqual(overview.character(), self.first)
            self.assertEqual(overview.fields["name"].text(), "Biergar Fassbart")
            self.assertEqual(overview.fields["lore"].text(), "<b>Kein HTML</b>")
            self.assertIn("Ragna", overview.contacts.toPlainText())
            panel.character.setCurrentIndex(1)
            self.assertEqual(overview.character(), self.second)
            self.assertIn("Realm2", overview.identity.text())
            self.assertIn("Noch kein", overview.profile_status.text())
            self.assertEqual(overview.fields["lore"].text(), "—")
            self.assertEqual(overview.contacts.toPlainText(), "")
            page.refresh()
            self.assertEqual(panel.character.currentIndex(), 1)
            read.assert_not_called()
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_profile_and_contacts_open_existing_dialogs_with_exact_character(self):
        page = self.page()
        panel = page.panel
        panel.character.setCurrentIndex(0)
        overview = panel.overview
        with patch("character_overview.CharacterProfileDialog") as editor:
            editor.return_value.exec.return_value = QDialog.Rejected
            overview.profile_button.click()
            editor.assert_called_once_with(self.first, overview)
        with patch("character_overview.RelationshipDialog") as editor:
            editor.return_value.exec.return_value = QDialog.Rejected
            overview.contacts_button.click()
            editor.assert_called_once_with(self.first, self.profile, parent=overview, management_only=True)
        self.assertEqual(load_book(self.first, subject_name=self.profile.name).book.last_active,
                         (self.contact.id,))

    def test_corrupt_profile_and_contact_book_fail_closed_and_clear_values(self):
        page = self.page()
        panel = page.panel
        panel.character.setCurrentIndex(0)
        overview = panel.overview
        path = profile_path(self.first)
        original = path.read_bytes()
        path.write_bytes(b"broken profile")
        page.refresh()
        self.assertIn("nicht sicher lesbar", overview.profile_status.text())
        self.assertEqual(overview.fields["name"].text(), "—")
        self.assertFalse(overview.contacts_button.isEnabled())
        self.assertFalse(overview.profile_button.isEnabled())
        self.assertEqual(path.read_bytes(), b"broken profile")
        path.write_bytes(original)
        book = book_path(self.first)
        book.write_bytes(b"broken contacts")
        page.refresh()
        self.assertTrue(overview.profile_button.isEnabled())
        self.assertFalse(overview.contacts_button.isEnabled())
        self.assertIn("nicht sicher lesbar", overview.contacts_status.text())
        self.assertEqual(book.read_bytes(), b"broken contacts")
        self.assertEqual(overview.contacts.toPlainText(), "")

    def test_removed_character_does_not_select_another_profile(self):
        page = self.page()
        panel = page.panel
        panel.character.setCurrentIndex(0)
        self.assertEqual(panel.overview.character(), self.first)
        shutil.rmtree(self.first.saved_variables.parent)
        page.refresh()
        self.assertIsNone(panel.overview.character())
        self.assertFalse(panel.overview.profile_button.isEnabled())
        self.assertFalse(panel.overview.contacts_button.isEnabled())
        self.assertEqual(panel.character.count(), 1)

    def test_same_selector_and_text_editor_across_user_and_expert(self):
        from main import Studio
        settings = QSettings(str(self.root / "ui.ini"), QSettings.IniFormat)
        with patch("app_update_dialog.startup_check_supported", return_value=False):
            studio = Studio(ui_settings=settings)
        self.addCleanup(studio.close)
        studio.set_view_mode(USER)
        studio.open_characters()
        page = studio.personal_workspace
        self.assertTrue(page.open_client(self.client))
        panel = page.panel
        selector = panel.character
        selector.setCurrentIndex(1)
        self.assertTrue(studio.user_navigation.characters.isChecked())
        self.assertEqual(studio.project_status.text(), "Meine Charaktere")
        panel.overview.texts_button.click()
        self.assertTrue(studio.user_navigation.personal.isChecked())
        self.assertIs(panel.sections.currentWidget(), panel.texts_page)
        self.assertIs(page.panel, panel)
        self.assertIs(panel.character, selector)
        self.assertEqual(panel.character.currentIndex(), 1)
        panel.table.selectRow(0)
        self.assertEqual(panel.preview.toPlainText(), "B")
        studio.open_characters()
        self.assertIs(panel.sections.currentWidget(), panel.overview)
        self.assertEqual(panel.character.currentIndex(), 1)
        studio.set_view_mode(EXPERT)
        studio.open_personal_texts()
        self.assertEqual(page.section, "texts")
        self.assertIs(page.panel, panel)
        self.assertEqual(panel.character.currentIndex(), 1)
        self.assertIs(panel.sections.currentWidget(), panel.texts_page)

    def test_management_only_does_not_activate_or_rewrite_last_selection(self):
        from character_relationships_dialog import RelationshipDialog
        other_profile = CharacterProfile("Knisterix")
        path = self.root / "contact.json"
        from character_profiles import write_profile_file
        write_profile_file(path, other_profile)
        original = book_path(self.first).read_bytes()
        dialog = RelationshipDialog(self.first, self.profile, management_only=True)
        self.addCleanup(dialog.deleteLater)
        self.assertFalse(dialog.items)
        self.assertTrue(dialog.activate_button.isHidden())
        self.assertTrue(dialog.last_button.isHidden())
        self.assertTrue(dialog.add_button.isHidden())
        self.assertTrue(dialog.suggest_button.isHidden())
        dialog.load_last()
        self.assertFalse(dialog.items)
        with patch("character_relationships_dialog.QFileDialog.getOpenFileName", return_value=(str(path), "")):
            dialog.load_file()
        dialog.relation.setText("Freundin")
        self.assertTrue(dialog.save_button.isEnabled())
        self.assertFalse(dialog.add_button.isEnabled())
        dialog.save_current()
        self.assertEqual(book_path(self.first).read_bytes(), original)
        self.assertEqual(dialog.accept_button.text(), "Bezugspersonen speichern")
        dialog.accept_selection()
        self.assertEqual(dialog.result(), QDialog.Accepted)
        book = load_book(self.first, subject_name=self.profile.name).book
        self.assertEqual([c.related.name for c in book.contacts], ["Ragna", "Knisterix"])
        self.assertEqual(book.last_active, (self.contact.id,))
        self.assertFalse(dialog.items)

    def test_management_cancel_and_corrupt_book_preserve_bytes(self):
        from character_relationships_dialog import RelationshipDialog
        path = book_path(self.first)
        original = path.read_bytes()
        dialog = RelationshipDialog(self.first, self.profile, management_only=True)
        self.addCleanup(dialog.deleteLater)
        dialog.book_table.selectRow(0)
        with patch.object(dialog, "_confirm", return_value=True):
            dialog.delete_saved()
        self.assertEqual(dialog.records, [])
        dialog.reject()
        self.assertEqual(path.read_bytes(), original)
        path.write_bytes(b"invalid contact book")
        invalid = RelationshipDialog(self.first, self.profile, management_only=True)
        self.addCleanup(invalid.deleteLater)
        self.assertFalse(invalid.accept_button.isEnabled())
        with patch.object(invalid, "_warn") as warn:
            invalid.accept_selection()
            warn.assert_called_once()
        self.assertEqual(path.read_bytes(), b"invalid contact book")


if __name__ == "__main__":
    unittest.main()
