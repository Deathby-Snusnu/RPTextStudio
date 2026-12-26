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
from character_profiles import CharacterProfile, load_profile, save_profile, write_profile_file
from character_relationships import make_related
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


if __name__=="__main__":
    unittest.main()
