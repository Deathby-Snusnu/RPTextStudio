"""Explicit local/file selection and preview integration in all workshop dialogs."""
import json
from unittest.mock import patch
import unittest

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_collection_dialog import CollectionDialog
    from character_generation_dialog import GenerationDialog
    from character_revision_dialog import RevisionDialog, SEND
    from character_relationships_dialog import RelationshipControl, RelationshipDialog
from character_profiles import CharacterProfile, load_profile, save_profile, write_profile_file, remove_profile
from character_relationships import RelatedCharacter, make_related
from character_contacts import ContactBook, book_path, load_book, new_contact, save_book
from character_texts import Character
from test_character_collection import ADDON, SOURCE, Fixture


@unittest.skipIf(QApplication is None,"PySide6 unavailable")
class RelationshipDialogTests(Fixture,unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.directory=self.root/"profiles"
        self.other=Character(self.character.client_root,"OTHER_ACCOUNT","OTHER_REALM","Mira")
        self.other.saved_variables.mkdir(parents=True)
        self.contact=CharacterProfile("Mira RP",race="Zwerg",lore="PRIVATE LORE", personality="Besonnen",
                                      relationships="PRIVATE RELATION")
        save_profile(self.other,self.contact,load_profile(self.other,self.directory),self.directory)
        save_profile(self.character,self.profile,load_profile(self.character,self.directory),self.directory)

    def dialog(self,selected=()):
        d=RelationshipDialog(self.character,self.profile,selected,profile_directory=self.directory)
        self.addCleanup(d.deleteLater)
        return d

    def test_no_profile_read_until_explicit_load_and_self_excluded(self):
        with patch("character_relationships_dialog.load_profile",wraps=load_profile) as read:
            d=self.dialog()
            read.assert_not_called()
            self.assertEqual(d.source.count(),1)
            self.assertEqual(d.source.currentData(),self.other)
            self.assertFalse(d.items)
            d.load_local()
            read.assert_called_once_with(self.other,self.directory)
        self.assertEqual(d.loaded,self.contact)
        self.assertFalse(any(box.isChecked() for box in d.fields.values()))
        self.assertFalse(d.add_button.isEnabled())
        d.relation.setText("Schwester")
        d.fields["race"].setChecked(True)
        self.assertIn("Zwerg",d.preview.toPlainText())
        self.assertNotIn("PRIVATE",d.preview.toPlainText())
        self.assertTrue(d.add_button.isEnabled())
        d.add_current()
        self.assertEqual(d.items,[make_related(self.contact,"Schwester",("race",))])
        self.assertIsNone(d.loaded)
        self.assertEqual(load_profile(self.other,self.directory).profile,self.contact)
        self.assertEqual(self.path.read_bytes(),SOURCE)

    def test_portable_file_and_remove(self):
        d=self.dialog()
        path=self.root/"portable.json"
        write_profile_file(path,self.contact)
        with patch("character_relationships_dialog.QFileDialog.getOpenFileName",return_value=(str(path),"")):
            d.load_file()
        d.relation.setText("Gilde")
        d.add_current()
        d.table.selectRow(0)
        d.remove_selected()
        self.assertEqual(d.items,[])
        self.assertEqual(self.contact,load_profile(self.other,self.directory).profile)

    def test_duplicate_and_self_name_blocked(self):
        d=self.dialog((make_related(self.contact,"Verwandt"),))
        d.load_local()
        d.relation.setText("Schwester")
        self.assertFalse(d.add_button.isEnabled())
        d.set_loaded(self.profile)
        d.relation.setText("Selbst")
        self.assertFalse(d.add_button.isEnabled())

    def test_book_load_rejects_main_profile_rp_name(self):
        record = new_contact(RelatedCharacter(self.profile.name, "Selbst"))
        save_book(self.character, ContactBook((record,)), load_book(self.character, self.directory),
                  self.directory, subject_name="Anderer")
        d = self.dialog()
        self.assertIsNone(d.snapshot)
        self.assertFalse(d.records)

    def test_cancel_does_not_change_parent_selection(self):
        c=RelationshipControl(self.character,self.profile,profile_directory=self.directory)
        self.addCleanup(c.deleteLater)
        with patch("character_relationships_dialog.RelationshipDialog") as modal:
            modal.return_value.items=[make_related(self.contact,"Freundin")]
            modal.return_value.exec.return_value=QDialog.Rejected
            c.choose()
            self.assertEqual(c.selected,())
            modal.return_value.exec.return_value=QDialog.Accepted
            c.choose()
            self.assertEqual(c.selected,tuple(modal.return_value.items))
        self.assertIn("1/4",c.button.text())
        c.clear()
        self.assertFalse(c.selected)

    def test_all_dialogs_pass_exact_selected_context_to_preview_not_provider_without_consent(self):
        pool=next(p for p in self.collection.pools if p.key=="HELLO" and p.context=="ziel")
        relation=make_related(self.contact,"Schwester",("race",))
        dialogs=(
            (GenerationDialog(self.character,ADDON,profile_directory=self.directory),
             "character_generation_dialog",lambda d:d.preview_and_request()),
            (RevisionDialog(self.character,ADDON,SOURCE,pool,profile_directory=self.directory),
             "character_revision_dialog",lambda d:d.preview_and_request()),
            (CollectionDialog(self.character,ADDON,SOURCE,profile_directory=self.directory),
             "character_collection_dialog",lambda d:d.start()),
        )
        for d,module,start in dialogs:
            self.addCleanup(d.deleteLater)
            self.assertFalse(d.relationships.selected)
            d.relationships.selected=(relation,)
            d.key.setText("fake-key")
            if isinstance(d,RevisionDialog):
                d.table.item(0,SEND).setCheckState(Qt.Checked)
            if isinstance(d,CollectionDialog):
                d.pools.item(0,0).setCheckState(Qt.Checked)
            with patch.object(d,"_preview",return_value=False) as preview, \
                 patch(module+".OpenAIProvider.__call__") as provider:
                start(d)
                provider.assert_not_called()
                request=preview.call_args.args[0]
                if isinstance(d,CollectionDialog):
                    request=request.requests[0]
                data=json.loads(request.input_json)
                self.assertEqual(data["related_characters"],[{"name":"Mira RP",
                    "relationship_to_main_character":"Schwester","profile":{"race":"Zwerg"}}])
                for secret in ("PRIVATE", "OTHER_ACCOUNT", "OTHER_REALM",str(self.root)):
                    self.assertNotIn(secret,request.input_json)


    def test_many_saved_contacts_and_explicit_reusable_selection(self):
        d = self.dialog()
        for i in range(7):
            d.set_loaded(CharacterProfile(f"Kontakt {i}", race="Zwerg"))
            d.relation.setText(f"Vertrauter {i}")
            d.fields["race"].setChecked(True)
            self.assertTrue(d.save_button.isEnabled())
            if i < 4:
                self.assertTrue(d.add_button.isEnabled())
                d.add_current()
            else:
                self.assertFalse(d.add_button.isEnabled())
                d.save_current()
        self.assertEqual(len(d.records), 7)
        self.assertEqual(len(d.items), 4)
        self.assertFalse(book_path(self.character, self.directory).exists())
        d.accept_selection()
        self.assertEqual(d.result(), QDialog.Accepted)
        saved = load_book(self.character, self.directory).book
        self.assertEqual(len(saved.contacts), 7)
        self.assertEqual(len(saved.last_active), 4)
        control = RelationshipControl(self.character, self.profile, profile_directory=self.directory)
        self.addCleanup(control.deleteLater)
        self.assertEqual(control.selected, ())

        reopened = self.dialog()
        self.assertEqual(reopened.items, [])
        self.assertEqual(reopened.book_table.rowCount(), 7)
        reopened.load_last()
        self.assertEqual([x.name for x in reopened.items], [f"Kontakt {i}" for i in range(4)])
        reopened.search.setText("Vertrauter 6")
        self.assertEqual(reopened.book_table.rowCount(), 1)
        reopened.book_table.selectRow(0)
        self.assertFalse(reopened.activate_button.isEnabled())
        with patch.object(reopened, "_warn") as warn:
            reopened.activate_saved()
            warn.assert_called_once()
        reopened.table.selectRow(0)
        reopened.remove_selected()
        self.assertEqual(len(reopened.records), 7)
        self.assertTrue(reopened.activate_button.isEnabled())
        reopened.activate_saved()
        self.assertEqual(len(reopened.items), 4)
        self.assertIn("Kontakt 6", [x.name for x in reopened.items])
        reopened.accept_selection()
        self.assertEqual(reopened.result(), QDialog.Accepted)
        rec = load_book(self.character, self.directory).book
        self.assertEqual(len(rec.contacts), 7)
        self.assertEqual(rec.last_active[-1], rec.contacts[6].id)
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_cancel_staged_book_changes_and_delete_only_on_accept(self):
        d = self.dialog()
        d.load_local()
        d.relation.setText("Sturer Freund")
        d.save_current()
        d.reject()
        self.assertEqual(load_book(self.character, self.directory).book.contacts, ())
        d = self.dialog()
        d.load_local()
        d.relation.setText("Sturer Freund")
        d.save_current()
        d.accept_selection()
        saved = load_book(self.character, self.directory)
        d = self.dialog()
        d.book_table.selectRow(0)
        with patch.object(d, "_confirm", return_value=True):
            d.delete_saved()
        self.assertEqual(len(d.records), 0)
        d.reject()
        self.assertEqual(load_book(self.character, self.directory), saved)
        d = self.dialog()
        d.book_table.selectRow(0)
        with patch.object(d, "_confirm", return_value=True):
            d.delete_saved()
        d.accept_selection()
        self.assertEqual(d.result(), QDialog.Accepted)
        self.assertFalse(book_path(self.character, self.directory).exists())

    def test_edit_and_refresh_local_snapshot_never_silently_change_fields(self):
        d = self.dialog()
        d.load_local()
        d.relation.setText("Schwester und Rivalin")
        d.fields["race"].setChecked(True)
        d.add_current()
        d.accept_selection()
        saved = load_book(self.character, self.directory).book
        updated = CharacterProfile("Mira RP", race="Gnom", personality="Heiter", lore="NEUE LORE")
        save_profile(self.other, updated, load_profile(self.other, self.directory), self.directory)
        d = self.dialog()
        d.book_table.selectRow(0)
        with patch.object(d, "_confirm", return_value=False) as confirm:
            d.activate_saved()
            confirm.assert_called_once()
        self.assertFalse(d.items)
        with patch.object(d, "_confirm", return_value=True):
            d.activate_saved()
        self.assertEqual(d.items[0].fields, (("race", "Zwerg"),))
        d.edit_saved()
        self.assertEqual(d.relation.text(), "Schwester und Rivalin")
        self.assertTrue(d.fields["race"].isChecked())
        self.assertFalse(d.fields["lore"].isEnabled())
        d.refresh_source()
        self.assertEqual(d.relation.text(), "Schwester und Rivalin")
        self.assertTrue(d.fields["race"].isChecked())
        self.assertTrue(d.fields["lore"].isEnabled())
        self.assertFalse(d.fields["lore"].isChecked())
        self.assertIn("Gnom", d.preview.toPlainText())
        self.assertNotIn("NEUE LORE", d.preview.toPlainText())
        d.relation.setText("Beste Freundin")
        d.add_current()
        d.accept_selection()
        result = load_book(self.character, self.directory).book
        self.assertEqual(result.contacts[0].id, saved.contacts[0].id)
        self.assertEqual(result.contacts[0].related.relationship, "Beste Freundin")
        self.assertEqual(result.contacts[0].related.fields, (("race", "Gnom"),))
        self.assertEqual(result.last_active, (saved.contacts[0].id,))
        # Missing profile: the local copy is retained; use requires a decision.
        remove_profile(self.other, load_profile(self.other, self.directory), self.directory)
        d = self.dialog()
        with patch.object(d, "_confirm", return_value=False) as confirm:
            d.load_last()
            confirm.assert_called_once()
        self.assertEqual(d.items, [])
        self.assertEqual(load_book(self.character, self.directory).book, result)

    def test_stale_dialog_cannot_replace_newer_contact_book(self):
        first, second = self.dialog(), self.dialog()
        first.load_local()
        first.relation.setText("Erste Beziehung")
        first.save_current()
        second.load_local()
        second.relation.setText("Zweite Beziehung")
        second.save_current()
        first.accept_selection()
        expected = load_book(self.character, self.directory)
        with patch.object(second, "_warn") as warn:
            second.accept_selection()
            warn.assert_called_once()
        self.assertNotEqual(second.result(), QDialog.Accepted)
        self.assertEqual(load_book(self.character, self.directory), expected)

    def test_reopened_active_selection_checks_snapshot_before_accepting(self):
        d = self.dialog()
        d.load_local()
        d.relation.setText("Schwester")
        d.fields["race"].setChecked(True)
        d.add_current()
        d.accept_selection()
        selected = tuple(d.items)
        saved = load_book(self.character, self.directory)
        updated = CharacterProfile("Mira RP", race="Gnom")
        save_profile(self.other, updated, load_profile(self.other, self.directory), self.directory)

        reopened = self.dialog(selected)
        with patch.object(reopened, "_confirm", return_value=False) as confirm:
            reopened.accept_selection()
            confirm.assert_called_once()
        self.assertNotEqual(reopened.result(), QDialog.Accepted)
        self.assertEqual(load_book(self.character, self.directory), saved)
        with patch.object(reopened, "_confirm", return_value=True) as confirm:
            reopened.accept_selection()
            confirm.assert_called_once()
        self.assertEqual(reopened.result(), QDialog.Accepted)
        self.assertEqual(tuple(reopened.items), selected)

    def test_corrupt_book_preserves_file_and_allows_explicit_temporary_selection(self):
        path = book_path(self.character, self.directory)
        path.parent.mkdir(parents=True)
        path.write_bytes(b"bad")
        d = self.dialog()
        self.assertIsNone(d.snapshot)
        d.load_local()
        d.relation.setText("Temporär")
        self.assertFalse(d.save_button.isEnabled())
        self.assertTrue(d.add_button.isEnabled())
        d.add_current()
        self.assertEqual(len(d.items), 1)
        with patch.object(d, "_confirm", return_value=True):
            d.accept_selection()
        self.assertEqual(d.result(), QDialog.Accepted)
        self.assertEqual(path.read_bytes(), b"bad")

    def test_book_only_edit_preserves_last_selection_without_activating_it(self):
        d = self.dialog()
        d.load_local()
        d.relation.setText("Freund")
        d.add_current()
        d.accept_selection()
        previous = load_book(self.character, self.directory).book
        d = self.dialog()
        d.book_table.selectRow(0)
        d.edit_saved()
        d.relation.setText("Guter Freund")
        d.save_current()
        self.assertFalse(d.items)
        d.accept_selection()
        result = load_book(self.character, self.directory).book
        self.assertEqual(result.last_active, previous.last_active)
        self.assertEqual(result.contacts[0].related.relationship, "Guter Freund")
        reopened = self.dialog()
        self.assertFalse(reopened.items)
        reopened.load_last()
        self.assertEqual(reopened.items[0].relationship, "Guter Freund")


if __name__=="__main__":
    unittest.main()
