"""Portable, private template library and explicit draft application."""
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from character_profiles import (
    CharacterProfile, CharacterStyle, ProfileError, load_profile, save_profile,
    serialize_profile, parse_profile,
)
from character_texts import Character
from character_template_library import (
    BUILTIN_STYLES, MAX_TEMPLATES, MAX_TEMPLATE_BYTES, MAX_LIBRARY_BYTES,
    ProfileTemplate, StyleTemplate, apply_template, decode_library, encode_library,
    from_draft, library_path, load_library, name_key, parse_template,
    read_template_file, save_library, serialize_template, validate_entries,
    validate_template, write_template_file,
)

DRAFT = CharacterProfile(
    "Alda", race="Zwerg", character_class="Schurke", lore="Eigene Geschichte.",
    relationships="Eigene Beziehungen.", companions="Eigener Begleiter",
    music="Eigene Musikvorlieben", speech="Meine Stimme", avoid="Tabu",
    style=CharacterStyle(10, 20, 30, 40, 50, 60),
)
TEMPLATE = StyleTemplate("Eigener Stil", CharacterStyle(90, 80, 70, 60, 50, 40),
                         "Andere Stimme")
PROFILE = ProfileTemplate("Beispiel", CharacterProfile(
    "RP-Vorbild", race="Gnom", lore="Andere Geschichte", speech="Andere Stimme"))


class TemplateTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.directory = self.root / "profiles"
        self.char = Character(self.root / "client", "SECRET_ACCOUNT", "SECRET_REALM", "Alda")

    def test_style_only_and_optional_speech_preserve_all_other_fields(self):
        entry = from_draft("Kopie", DRAFT, style_only=True)
        self.assertEqual(entry, StyleTemplate("Kopie", DRAFT.style))
        with_speech = from_draft("Kopie", DRAFT, style_only=True, include_speech=True)
        self.assertEqual(with_speech.speech, DRAFT.speech)
        self.assertEqual(apply_template(DRAFT, TEMPLATE), replace(DRAFT, style=TEMPLATE.style))
        self.assertEqual(apply_template(DRAFT, TEMPLATE, include_speech=True),
                         replace(DRAFT, style=TEMPLATE.style, speech=TEMPLATE.speech))
        # Invalid unrelated profile fields do not prevent capturing just the sliders.
        self.assertEqual(from_draft("Kopie", replace(DRAFT, name=""), style_only=True), entry)

    def test_profile_copy_is_explicit_and_name_preservation_is_default(self):
        self.assertEqual(from_draft("A", DRAFT, style_only=False), ProfileTemplate("A", DRAFT))
        self.assertEqual(apply_template(DRAFT, PROFILE), replace(PROFILE.profile, name=DRAFT.name))
        self.assertEqual(apply_template(DRAFT, PROFILE, keep_name=False), PROFILE.profile)

    def test_builtins_valid_and_distinct_no_hardcoded_character(self):
        for style in BUILTIN_STYLES:
            validate_template(style)
            self.assertEqual(apply_template(DRAFT, style).name, DRAFT.name)
        self.assertEqual(len({name_key(e.name) for e in BUILTIN_STYLES}), len(BUILTIN_STYLES))
        self.assertTrue({"Rustikal", "Episch", "Sarkastisch", "Naturverbunden"}
                        <= {entry.name for entry in BUILTIN_STYLES})
        with self.assertRaises(ProfileError):
            validate_entries((replace(TEMPLATE, name="rustikal"),))

    def test_library_roundtrip_and_existing_profile_json_compatibility(self):
        entries = (TEMPLATE, PROFILE)
        self.assertEqual(decode_library(encode_library(entries)), entries)
        self.assertEqual(parse_template(serialize_template(TEMPLATE)), TEMPLATE)
        self.assertEqual(parse_template(serialize_profile(DRAFT)).profile, DRAFT)
        self.assertEqual(parse_profile(serialize_template(PROFILE)), PROFILE.profile)
        imported = parse_template(serialize_profile(replace(DRAFT, name="x"*120)))
        self.assertEqual(len(imported.name), 80)
        validate_template(imported)
        for token in (b"SECRET_ACCOUNT", b"SECRET_REALM", b"api_key", b"client_root"):
            self.assertNotIn(token, encode_library(entries))

    def test_reject_unknown_fields_duplicates_and_versions(self):
        data = json.loads(serialize_template(TEMPLATE))
        for bad in (
            {**data, "api_key": "secret"},
            {**data, "schema": True},
            {**data, "style": {**data["style"], "humor": True}},
            {**data, "style": {**data["style"], "dialect": 101}},
            {**data, "name": "\u200bBad"},
            {**data, "speech": "bad\x00"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ProfileError):
                parse_template(json.dumps(bad).encode())
        duplicate = serialize_template(TEMPLATE).replace(b'"schema": 1,', b'"schema": 1, "schema": 1,')
        with self.assertRaises(ProfileError):
            parse_template(duplicate)
        for blob in (b"x" * (MAX_TEMPLATE_BYTES+1), b"\xff", b"["*5000, b"{}"):
            with self.subTest(length=len(blob)), self.assertRaises(ProfileError):
                parse_template(blob)
        with self.assertRaises(ProfileError):
            decode_library(b"x" * (MAX_LIBRARY_BYTES+1))
        data = json.loads(encode_library((PROFILE,)))
        data["entries"][0]["profile"]["api_key"] = "secret"
        with self.assertRaises(ProfileError):
            decode_library(json.dumps(data).encode())

    def test_library_names_limits_no_implicit_overwrite(self):
        for name in ("", "  ", " a", "a\n", "a"*81):
            with self.subTest(name=name), self.assertRaises(ProfileError):
                validate_template(replace(TEMPLATE, name=name))
        with self.assertRaises(ProfileError):
            validate_entries((TEMPLATE, replace(PROFILE, name=TEMPLATE.name.upper())))
        with self.assertRaises(ProfileError):
            validate_entries(tuple(replace(TEMPLATE, name=f"x{i}") for i in range(MAX_TEMPLATES+1)))

    def test_stale_snapshot_and_corrupt_file_never_overwritten(self):
        self.assertIsNone(load_library(self.directory).raw)
        self.assertFalse(self.directory.exists())
        empty = load_library(self.directory)
        first = save_library((TEMPLATE,), empty, self.directory)
        self.assertEqual(load_library(self.directory), first)
        second = save_library((TEMPLATE, PROFILE), first, self.directory)
        with self.assertRaises(ProfileError):
            save_library((), first, self.directory)
        self.assertEqual(load_library(self.directory), second)
        path = library_path(self.directory)
        path.write_bytes(b"not JSON")
        with self.assertRaises(ProfileError):
            load_library(self.directory)
        with self.assertRaises(ProfileError):
            save_library((), second, self.directory)
        self.assertEqual(path.read_bytes(), b"not JSON")
        self.assertFalse(list(self.directory.glob(".template-*.tmp")))

    def test_library_never_modifies_profile_or_game_and_is_shared(self):
        original = save_profile(self.char, DRAFT, load_profile(self.char, self.directory), self.directory)
        self.char.saved_variables.mkdir(parents=True)
        game = self.char.saved_variables / "SchurkenRP.lua"
        game.write_bytes(b"SchurkenRP_CharacterDB = {}")
        entry = from_draft("Charakter A", DRAFT, style_only=False)
        snapshot = save_library((entry,), load_library(self.directory), self.directory)
        new_char = replace(self.char, name="B")
        self.assertIsNone(load_profile(new_char, self.directory).profile)
        new_draft = apply_template(CharacterProfile("B"), snapshot.entries[0])
        self.assertEqual(new_draft.name, "B")
        self.assertEqual(new_draft.lore, DRAFT.lore)
        self.assertEqual(load_profile(self.char, self.directory), original)
        self.assertEqual(game.read_bytes(), b"SchurkenRP_CharacterDB = {}")
        save_library((), snapshot, self.directory)
        self.assertEqual(load_profile(self.char, self.directory), original)

    def test_explicit_export_import_and_no_overwrite(self):
        path = self.root / "style.json"
        write_template_file(path, TEMPLATE)
        self.assertEqual(read_template_file(path), TEMPLATE)
        with self.assertRaises(OSError):
            write_template_file(path, PROFILE)
        self.assertEqual(read_template_file(path), TEMPLATE)
        with self.assertRaises(ProfileError):
            read_template_file(self.root / "x.lua")
        self.assertFalse(self.directory.exists())

    def test_linked_files_refused(self):
        import os
        source = self.root / "style.json"
        write_template_file(source, TEMPLATE)
        link = self.root / "linked.json"
        try:
            os.link(source, link)
        except OSError:
            self.skipTest("Hardlinks not available")
        with self.assertRaises(ProfileError):
            read_template_file(link)
        self.directory.mkdir()
        target = library_path(self.directory)
        os.link(source, target)
        with self.assertRaises(ProfileError):
            load_library(self.directory)
        self.assertEqual(source.read_bytes(), serialize_template(TEMPLATE))


try:
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_template_library_dialog import TemplateLibraryDialog
    from character_profiles_dialog import CharacterProfileDialog


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class LibraryDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.directory = self.root / "profiles"
        self.char = Character(self.root / "client", "A", "Realm", "Alda")

    def dialog(self, entries=()):
        if entries:
            save_library(entries, load_library(self.directory), self.directory)
        dlg = TemplateLibraryDialog(DRAFT, directory=self.directory)
        self.addCleanup(dlg.deleteLater)
        return dlg

    def select(self, dlg, name):
        dlg.items.setCurrentRow(next(i for i, (entry, _) in enumerate(dlg.visible) if entry.name == name))

    def test_builtin_apply_and_preview_do_not_save(self):
        dlg = self.dialog()
        self.select(dlg, "Rustikal")
        self.assertFalse(dlg.delete_button.isEnabled())
        self.assertFalse(dlg.include_speech.isChecked())
        dlg.apply_entry()
        rustikal = next(e for e in BUILTIN_STYLES if e.name == "Rustikal")
        self.assertEqual(dlg.result_profile, replace(DRAFT, style=rustikal.style))
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertFalse(self.directory.exists())

    def test_profile_filter_confirmation_and_name(self):
        dlg = self.dialog((TEMPLATE, PROFILE))
        dlg.kind.setCurrentIndex(dlg.kind.findData("profile"))
        self.assertEqual(len(dlg.visible), 1)
        self.select(dlg, PROFILE.name)
        self.assertTrue(dlg.keep_name.isChecked())
        with patch.object(dlg, "confirmed", return_value=False):
            dlg.apply_entry()
        self.assertIsNone(dlg.result_profile)
        with patch.object(dlg, "confirmed", return_value=True):
            dlg.apply_entry()
        self.assertEqual(dlg.result_profile, replace(PROFILE.profile, name=DRAFT.name))
        self.assertIsNone(load_profile(self.char, self.directory).profile)

    def test_capture_replace_and_delete_confirmation(self):
        dlg = self.dialog()
        with patch("character_template_library_dialog.QInputDialog.getText", return_value=("Neuer Stil", True)):
            dlg.capture(True)
        self.assertEqual(load_library(self.directory).entries, (StyleTemplate("Neuer Stil", DRAFT.style),))
        with patch.object(dlg, "confirmed", return_value=False):
            dlg.store_entry(replace(TEMPLATE, name="Neuer Stil"))
        self.assertEqual(load_library(self.directory).entries[0].style, DRAFT.style)
        with patch.object(dlg, "confirmed", return_value=True):
            dlg.store_entry(replace(TEMPLATE, name="Neuer Stil"))
        self.select(dlg, "Neuer Stil")
        self.assertEqual(load_library(self.directory).entries[0].style, TEMPLATE.style)
        with patch.object(dlg, "confirmed", return_value=False):
            dlg.delete_entry()
        self.assertEqual(len(load_library(self.directory).entries), 1)
        with patch.object(dlg, "confirmed", return_value=True):
            dlg.delete_entry()
        self.assertEqual(load_library(self.directory).entries, ())

    def test_profile_editor_applies_as_draft_only(self):
        save_profile(self.char, DRAFT, load_profile(self.char, self.directory), self.directory)
        dlg = CharacterProfileDialog(self.char, directory=self.directory)
        self.addCleanup(dlg.deleteLater)
        result = replace(DRAFT, style=TEMPLATE.style)
        with patch("character_profiles_dialog.TemplateLibraryDialog") as opened:
            opened.return_value.exec.return_value = QDialog.Accepted
            opened.return_value.result_profile = result
            dlg.open_library()
        self.assertEqual(dlg.draft(), result)
        self.assertEqual(load_profile(self.char, self.directory).profile, DRAFT)
        dlg.accept()
        self.assertEqual(load_profile(self.char, self.directory).profile, result)

    def test_stale_library_dialog_cannot_replace_external_change(self):
        dlg = self.dialog()
        save_library((PROFILE,), load_library(self.directory), self.directory)
        with self.assertRaises(ProfileError):
            dlg.store_entry(TEMPLATE)
        self.assertEqual(load_library(self.directory).entries, (PROFILE,))
        dlg.reload()
        dlg.store_entry(TEMPLATE)
        self.assertEqual(load_library(self.directory).entries, (PROFILE, TEMPLATE))


if __name__ == "__main__":
    unittest.main()
