"""Portable character packages: private scopes, bounded format, reviewed single-file writes."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import unittest
from unittest.mock import patch

from character_contacts import ContactBook, load_book, new_contact, save_book
from character_package import (
    AddonPackage, CharacterPackage, MAX_PACKAGE_BYTES, components, decode_package,
    encode_package, read_package, read_package_personal_bytes, scan_character, subset_package, write_package,
)
from character_package_import import (
    apply_contacts, apply_language, apply_profile, prepare_contacts, prepare_language, prepare_profile,
)
from character_profiles import CharacterProfile, CharacterStyle, ProfileError, load_profile, parse_profile, save_profile
from character_relationships import RelatedCharacter
from character_text_priority import prepare_priority, apply_priority
from character_text_transfer import Bundle, prepare_import, apply_transfer
from character_texts import Character, CharacterDataError, PersonalPool, inventory_from_bytes, read_personal_bytes

CHAT = "RPChatMod"
ROGUE = "SchurkenRP"
PROFILE = CharacterProfile("Alda RP", lore="Eigene Geschichte", style=CharacterStyle(12, 34, 56, 78, 90, 10))
CONTACT = RelatedCharacter("Bara RP", "Vertraute Freundin.", (("race", "Zwerg"),))
SOURCE_SAVED = b'''RPChatMod_CharacterDB = {
 personalTextChance = 40,
 outputLanguage = "enUS",
 personalTexts = { AGREE = {gruppe={"LegacySource"}} },
 personalTextsByLocale = {
  deDE = {AGREE={gruppe={"Ja", "Klar"},ziel={"%s, ja!"}}},
  enUS = {AGREE={gruppe={"Yes"}}},
  frFR = {AGREE={gruppe={"Oui"}}}
 }
}'''
TARGET_SAVED = b'''RPChatMod_CharacterDB = {
 personalTextChance = 10, outputLanguage = "deDE",
 personalTexts = { AGREE = {gruppe={"LegacyTarget"}} },
 personalTextsByLocale = {deDE = {AGREE={gruppe={"Eigener Text"}}}},
 arbitrarySetting = true
}'''


class Fixture:
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.directory = self.root / "profiles"
        self.char = Character(self.root / "client", "SECRET_ACCOUNT_A", "SECRET_REALM", "Alda")
        self.target = Character(self.char.client_root, "SECRET_ACCOUNT_B", "SECRET_REALM", "Bara")
        for char in (self.char, self.target):
            char.saved_variables.mkdir(parents=True)
        self.source = self.char.saved_variables / (CHAT + ".lua")
        self.dest = self.target.saved_variables / (CHAT + ".lua")
        self.source.write_bytes(SOURCE_SAVED)
        self.dest.write_bytes(TARGET_SAVED)
        self.rogue = self.char.saved_variables / (ROGUE + ".lua")
        self.rogue.write_bytes(b'SchurkenRP_CharacterDB={personalTextsByLocale={deDE={GARROTE={gruppe={"Still."}}}}, outputLanguage="frFR"}')
        for addon, version in ((CHAT, "0.7.9"), (ROGUE, "0.2.6")):
            toc = self.char.client_root / "Interface" / "AddOns" / addon / (addon + ".toc")
            toc.parent.mkdir(parents=True)
            toc.write_text("## Version: " + version + "\n", encoding="utf-8")
        save_profile(self.char, PROFILE, load_profile(self.char, self.directory), self.directory)
        self.old_target = CharacterProfile("Bara RP", lore="Zielgeschichte")
        save_profile(self.target, self.old_target, load_profile(self.target, self.directory), self.directory)
        contact = new_contact(CONTACT, "a"*64)
        self.source_book = save_book(self.char, ContactBook((contact,), (contact.id,)),
                                     load_book(self.char, self.directory, subject_name=PROFILE.name),
                                     self.directory, subject_name=PROFILE.name)

    def scan(self):
        return scan_character(self.char, self.directory).package


class PackageTests(Fixture, unittest.TestCase):
    def test_roundtrip_multilingual_multiple_addons_and_private_omissions(self):
        package = self.scan()
        self.assertEqual(package.profile, PROFILE)
        self.assertEqual(package.contacts, (CONTACT,))
        by_addon = {a.addon: a for a in package.addons}
        self.assertEqual(set(by_addon), {CHAT, ROGUE})
        self.assertEqual(by_addon[CHAT].priority, 40)
        self.assertEqual(by_addon[CHAT].output_language, "enUS")
        self.assertEqual(by_addon[ROGUE].priority, 100)
        self.assertEqual({p.locale for p in by_addon[CHAT].pools}, {"deDE", "enUS", "frFR"})
        raw = encode_package(package)
        self.assertEqual(decode_package(raw), package)
        for token in (b"SECRET_ACCOUNT", b"SECRET_REALM", b"LegacySource", b"last_active",
                      b"local_ref", b"api_key", b"client_root", b"a"*64):
            self.assertNotIn(token, raw)
        self.assertEqual(self.source.read_bytes(), SOURCE_SAVED)
        self.assertEqual(self.dest.read_bytes(), TARGET_SAVED)

    def test_subset_and_exclusive_file_roundtrip(self):
        package = subset_package(self.scan(), (("pools", CHAT), ("output_language", ROGUE)))
        self.assertIsNone(package.profile)
        self.assertIsNone(package.contacts)
        self.assertEqual([(r.kind, r.addon) for r in components(package)],
                         [("pools", CHAT), ("output_language", ROGUE)])
        path = self.root / "package.json"
        write_package(path, package)
        self.assertEqual(read_package(path), package)
        with self.assertRaises(OSError):
            write_package(path, self.scan())
        self.assertEqual(read_package(path), package)
        with self.assertRaises(CharacterDataError):
            subset_package(package, (("profile", ""),))

    def test_schema_duplicate_unknown_and_runtime_unsafe_fields_rejected(self):
        data = json.loads(encode_package(self.scan()))
        invalid = [
            {**data, "api_key": "secret"},
            {**data, "schema": True},
            {**data, "addons": [data["addons"][0], data["addons"][0]]},
            {**data, "addons": [{**data["addons"][0], "priority": True}]},
            {**data, "addons": [{**data["addons"][0], "output_language": "xxXX"}]},
            {**data, "contacts": [data["contacts"][0], data["contacts"][0]]},
            {**data, "contacts": [{**data["contacts"][0], "local_ref": "x"}]},
            {**data, "addons": [{"addon": ROGUE, "priority": None, "output_language": None,
                               "pools": [{"locale": "deDE", "key": "MUSIC_GARROTE", "context": "direkt",
                                          "entries": ["%s, hallo"]}]}]},
        ]
        for value in invalid:
            with self.subTest(data=value), self.assertRaises(CharacterDataError):
                decode_package(json.dumps(value).encode())
        for raw in (b"x" * (MAX_PACKAGE_BYTES + 1), b"\xff", b"{}", b'{"schema":1,"schema":1}'):
            with self.assertRaises(CharacterDataError):
                decode_package(raw)

    def test_unreadable_or_partial_component_not_passed_as_complete(self):
        self.source.write_bytes(SOURCE_SAVED.replace(b'"Ja", "Klar"', b'"Ja", 123'))
        self.rogue.write_bytes(b"not literal")
        result = scan_character(self.char, self.directory)
        rows = {r.identity for r in components(result.package)}
        self.assertNotIn(("pools", CHAT), rows)
        self.assertIn(("priority", CHAT), rows)
        self.assertIn(("output_language", CHAT), rows)
        self.assertTrue(any("Texte ausgelassen" in w for w in result.warnings))
        self.assertTrue(any(ROGUE in w for w in result.warnings))

    def test_export_detects_changed_snapshot(self):
        def read(character, addon):
            value = read_personal_bytes(character, addon)
            if addon == CHAT and value == SOURCE_SAVED:
                self.source.write_bytes(SOURCE_SAVED + b"\n-- changed")
            return value
        with patch("character_package.read_personal_bytes", side_effect=read):
            result = scan_character(self.char, self.directory)
        self.assertFalse(any(row.addon == CHAT for row in components(result.package)))
        self.assertTrue(any("während" in w for w in result.warnings))

    def test_text_import_one_language_preserves_other_target_data(self):
        pools = next(a.pools for a in self.scan().addons if a.addon == CHAT)
        bundle = Bundle(CHAT, tuple(p for p in pools if p.locale == "enUS"))
        plan = prepare_import(self.target, CHAT, TARGET_SAVED, bundle)
        with self.assertRaises(CharacterDataError):
            apply_transfer(plan, confirmed_closed=False)
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_transfer(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), TARGET_SAVED)
        self.assertIn(b"LegacyTarget", self.dest.read_bytes())
        self.assertIn(b'outputLanguage = "deDE"', self.dest.read_bytes())
        self.assertIn(b"personalTextChance = 10", self.dest.read_bytes())
        self.assertIn(b"arbitrarySetting = true", self.dest.read_bytes())
        self.assertEqual(self.source.read_bytes(), SOURCE_SAVED)
        self.assertNotIn(b"LegacySource", self.dest.read_bytes())
        self.assertTrue(any(p.locale == "enUS" for p in inventory_from_bytes(self.dest.read_bytes(), CHAT).pools))

    def test_language_and_priority_change_only_the_allowlisted_setting(self):
        plan = prepare_language(self.target, CHAT, TARGET_SAVED, "frFR")
        self.assertEqual(plan.updated, TARGET_SAVED.replace(b'outputLanguage = "deDE"', b'outputLanguage = "frFR"'))
        with self.assertRaises(CharacterDataError):
            apply_language(plan, confirmed_closed=False)
        with patch("character_text_edit.assert_wow_closed"):
            prior = apply_language(plan, confirmed_closed=True)
        self.assertEqual(prior.read_bytes(), TARGET_SAVED)
        after_language = self.dest.read_bytes()
        priority = prepare_priority(self.target, CHAT, after_language, 40)
        with patch("character_text_edit.assert_wow_closed"):
            apply_priority(priority, confirmed_closed=True)
        self.assertEqual(self.dest.read_bytes(), after_language.replace(b"personalTextChance = 10", b"personalTextChance = 40"))
        self.assertEqual(self.source.read_bytes(), SOURCE_SAVED)

    def test_language_missing_invalid_version_and_stale_target_blocked(self):
        plan = prepare_language(self.target, CHAT, TARGET_SAVED, "frFR")
        self.dest.write_bytes(TARGET_SAVED + b"\n-- external")
        with patch("character_text_edit.assert_wow_closed"), self.assertRaises(CharacterDataError):
            apply_language(plan, confirmed_closed=True)
        self.dest.write_bytes(TARGET_SAVED)
        with patch("character_package_import.runtime_supported", return_value=False), self.assertRaises(CharacterDataError):
            prepare_language(self.target, CHAT, TARGET_SAVED, "frFR")
        self.dest.unlink()
        with self.assertRaises(CharacterDataError):
            prepare_language(self.target, CHAT, None, "frFR")
        self.assertFalse(self.dest.exists())

    def test_profile_explicit_target_name_backup_and_conflict(self):
        plan = prepare_profile(self.target, PROFILE, directory=self.directory)
        self.assertEqual(plan.after.name, self.old_target.name)
        self.assertEqual(plan.after.lore, PROFILE.lore)
        with self.assertRaises(ProfileError):
            apply_profile(plan, confirmed=False, directory=self.directory)
        backup = apply_profile(plan, confirmed=True, directory=self.directory)
        self.assertEqual(parse_profile(backup.read_bytes()), self.old_target)
        self.assertEqual(load_profile(self.target, self.directory).profile, plan.after)
        self.assertEqual(load_profile(self.char, self.directory).profile, PROFILE)
        with self.assertRaises(ProfileError):
            apply_profile(plan, confirmed=True, directory=self.directory)
        self.assertEqual(self.dest.read_bytes(), TARGET_SAVED)

    def test_profile_name_conflict_with_existing_contact_rejected(self):
        contact = new_contact(RelatedCharacter(PROFILE.name, "Bekannter"))
        save_book(self.target, ContactBook((contact,)), load_book(self.target, self.directory,
                  subject_name=self.old_target.name), self.directory, subject_name=self.old_target.name)
        with self.assertRaises(ValueError):
            prepare_profile(self.target, PROFILE, keep_name=False, directory=self.directory)
        self.assertEqual(load_profile(self.target, self.directory).profile, self.old_target)

    def test_contact_merge_preserves_existing_binding_and_selection_ignores_self(self):
        existing = new_contact(RelatedCharacter("Wald RP", "Alt"), "b"*64)
        snap = save_book(self.target, ContactBook((existing,), (existing.id,)),
                         load_book(self.target, self.directory, subject_name=self.old_target.name),
                         self.directory, subject_name=self.old_target.name)
        new = RelatedCharacter("Neu RP", "Neu")
        incoming = (CONTACT, RelatedCharacter("wald rp", "Nicht überschreiben"), new)
        plan = prepare_contacts(self.target, incoming, directory=self.directory)
        self.assertEqual(plan.additions, (new,))
        self.assertEqual(plan.self_skipped, ("Bara RP",))
        self.assertEqual(plan.skipped, ("wald rp",))
        self.assertEqual(load_book(self.target, self.directory, subject_name=self.old_target.name), snap)
        with self.assertRaises(ProfileError):
            apply_contacts(plan, confirmed=False, directory=self.directory)
        after = apply_contacts(plan, confirmed=True, directory=self.directory)
        self.assertEqual(after.book.contacts[0], existing)
        self.assertEqual(after.book.last_active, (existing.id,))
        self.assertEqual(after.book.contacts[1].related, new)
        self.assertIsNone(after.book.contacts[1].local_ref)
        self.assertEqual(load_book(self.char, self.directory, subject_name=PROFILE.name), self.source_book)
        with self.assertRaises(ProfileError):
            apply_contacts(plan, confirmed=True, directory=self.directory)

    def test_local_plans_bind_storage_directory(self):
        other = self.root / "other_profiles"
        save_profile(self.target, self.old_target, load_profile(self.target, other), other)
        plan = prepare_profile(self.target, PROFILE, directory=self.directory)
        with self.assertRaises(ProfileError):
            apply_profile(plan, confirmed=True, directory=other)
        contacts = prepare_contacts(self.target, (RelatedCharacter("Neu", "Neu"),), directory=self.directory)
        with self.assertRaises(ProfileError):
            apply_contacts(contacts, confirmed=True, directory=other)

    def test_linked_character_file_omitted_and_language_edit_refused(self):
        self.dest.unlink()
        try:
            os.link(self.source, self.dest)
        except OSError:
            self.skipTest("Hardlinks not available")
        result = scan_character(self.char, self.directory)
        self.assertFalse(any(row.addon == CHAT for row in components(result.package)))
        with self.assertRaises(CharacterDataError):
            prepare_language(self.target, CHAT, SOURCE_SAVED, "frFR")
        self.assertEqual(self.source.read_bytes(), SOURCE_SAVED)

    def test_package_pool_and_priority_planning_reject_hardlinked_target(self):
        pools = next(a.pools for a in self.scan().addons if a.addon == CHAT)
        link = self.root / "linked.lua"
        try:
            os.link(self.dest, link)
        except OSError:
            self.skipTest("Hardlinks not available")
        for kind in ("pools", "priority"):
            with self.subTest(kind=kind), self.assertRaises(CharacterDataError):
                if kind == "pools":
                    prepare_import(self.target, CHAT, TARGET_SAVED, Bundle(CHAT, pools),
                                   read_snapshot=read_package_personal_bytes)
                else:
                    prepare_priority(self.target, CHAT, TARGET_SAVED, 40,
                                     read_snapshot=read_package_personal_bytes)
        self.assertEqual(self.dest.read_bytes(), TARGET_SAVED)
        self.assertEqual(link.read_bytes(), TARGET_SAVED)

    def test_package_import_rejects_hardlink_created_during_save(self):
        pools = next(a.pools for a in self.scan().addons if a.addon == CHAT)
        plans = (
            (prepare_import(self.target, CHAT, TARGET_SAVED, Bundle(CHAT, pools),
                            read_snapshot=read_package_personal_bytes), apply_transfer),
            (prepare_priority(self.target, CHAT, TARGET_SAVED, 40,
                              read_snapshot=read_package_personal_bytes), apply_priority),
            (prepare_language(self.target, CHAT, TARGET_SAVED, "frFR"), apply_language),
        )
        link = self.root / "linked.lua"
        try:
            os.link(self.dest, link)
            link.unlink()
        except OSError:
            self.skipTest("Hardlinks not available")
        for plan, apply in plans:
            with self.subTest(apply=apply.__name__):
                calls = 0

                def check_closed():
                    nonlocal calls
                    calls += 1
                    if calls == 2:
                        os.link(self.dest, link)

                kwargs = {"confirmed_closed": True}
                if apply is not apply_language:
                    kwargs["read_snapshot"] = read_package_personal_bytes
                with patch("character_text_edit.assert_wow_closed", side_effect=check_closed):
                    with self.assertRaises(CharacterDataError):
                        apply(plan, **kwargs)
                self.assertEqual(calls, 2)
                self.assertEqual(self.dest.read_bytes(), TARGET_SAVED)
                self.assertEqual(link.read_bytes(), TARGET_SAVED)
                link.unlink()

    def test_no_linked_package_reads(self):
        path = self.root / "package.json"
        link = self.root / "linked.json"
        write_package(path, self.scan())
        try:
            os.link(path, link)
        except OSError:
            self.skipTest("Hardlinks not available")
        with self.assertRaises(CharacterDataError):
            read_package(link)


try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None

if QApplication is not None:
    from character_package_dialog import CharacterPackageDialog, LocalReviewDialog
    from character_texts_dialog import CharacterTextsDialog


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class PackageDialogTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self, mode="import"):
        dlg = CharacterPackageDialog(self.target, directory=self.directory)
        dlg.set_package(self.scan(), mode)
        self.addCleanup(dlg.deleteLater)
        return dlg

    def select(self, dlg, identity):
        dlg.table.selectRow(next(i for i, row in enumerate(dlg.rows) if row.identity == identity))

    def test_package_and_local_reviews_show_distinct_client_roots(self):
        same_identity_other_client = replace(self.target, client_root=self.root / "other client")
        package = self.scan()
        labels = []
        for character in (self.target, same_identity_other_client):
            with self.subTest(root=character.client_root):
                dlg = CharacterPackageDialog(character, directory=self.directory)
                self.addCleanup(dlg.deleteLater)
                local = LocalReviewDialog(character, "Profilübernahme prüfen", "Vorschau", "Hinweis", dlg)
                for mode in ("export", "import"):
                    dlg.set_package(package, mode)
                    for scope, prefix in ((dlg.target_label, "Ausgewählter Charakter"),
                                          (local.target_label, "Ziel")):
                        self.assertEqual(scope.text(), (
                            f"{prefix}: {character.name} – {character.realm} ({character.account})\n"
                            f"WoW-Installation: {character.client_root}"
                        ))
                        self.assertEqual(scope.textFormat(), Qt.PlainText)
                        self.assertTrue(scope.wordWrap())
                labels.append(dlg.target_label.text())
        self.assertNotEqual(*labels)
        # Client paths are needed on screen, but must never become portable bindings.
        portable_json = encode_package(package).decode("utf-8")
        for character in (self.target, same_identity_other_client):
            # JSON escapes Windows backslashes; look for the escaped path too.
            self.assertNotIn(json.dumps(str(character.client_root), ensure_ascii=False)[1:-1],
                             portable_json)

    def test_export_selection_and_roundtrip(self):
        dlg = self.dialog("export")
        self.assertFalse(dlg.export_button.isEnabled())
        dlg.check_all(True)
        self.assertTrue(dlg.export_button.isEnabled())
        path = self.root / "gui.json"
        with patch("character_package_dialog.QFileDialog.getSaveFileName", return_value=(str(path), "")):
            dlg.export_selected()
        self.assertEqual(read_package(path), self.scan())

    def test_profile_review_cancel_and_apply_target_only(self):
        dlg = self.dialog()
        self.select(dlg, ("profile", ""))
        self.assertTrue(dlg.keep_name.isChecked())
        with patch.object(dlg, "local_review", return_value=False):
            dlg.apply_selected()
        self.assertEqual(load_profile(self.target, self.directory).profile, self.old_target)
        with patch.object(dlg, "local_review", return_value=True):
            dlg.apply_selected()
        self.assertEqual(load_profile(self.target, self.directory).profile.name, self.old_target.name)
        self.assertEqual(load_profile(self.target, self.directory).profile.lore, PROFILE.lore)
        self.assertEqual(load_profile(self.char, self.directory).profile, PROFILE)

    def test_pool_review_exact_addon_locale_mode_and_cancel(self):
        dlg = self.dialog()
        self.select(dlg, ("pools", CHAT))
        dlg.locale.setCurrentIndex(dlg.locale.findData("frFR"))
        with patch("character_package_dialog.PoolReviewDialog") as review, patch("character_package_dialog.apply_transfer") as apply:
            review.return_value.exec.return_value = QDialog.Rejected
            dlg.apply_selected()
            plan = review.call_args.args[0]
            self.assertEqual(plan.character, self.target)
            self.assertEqual(plan.addon, CHAT)
            self.assertEqual(plan.mode, "missing")
            self.assertEqual({p.locale for p in plan.bundle.pools}, {"frFR"})
            apply.assert_not_called()
        self.assertEqual(self.dest.read_bytes(), TARGET_SAVED)

    def test_pool_and_priority_apply_use_package_reader(self):
        dlg = self.dialog()
        for kind, name in (("pools", "apply_transfer"), ("priority", "apply_priority")):
            with self.subTest(kind=kind):
                self.select(dlg, (kind, CHAT))
                with patch("character_package_dialog.PoolReviewDialog") as review, \
                        patch("character_package_dialog." + name) as apply:
                    review.return_value.exec.return_value = QDialog.Accepted
                    review.return_value.closed.isChecked.return_value = True
                    dlg.apply_selected()
                    self.assertIs(apply.call_args.kwargs["read_snapshot"], read_package_personal_bytes)
                    self.assertTrue(apply.call_args.kwargs["confirmed_closed"])

    def test_panel_available_without_current_addon_file(self):
        dlg = CharacterTextsDialog(self.char.client_root)
        self.addCleanup(dlg.deleteLater)
        dlg.character.setCurrentIndex(dlg.characters.index(self.target))
        dlg.addon.setCurrentText(ROGUE)
        self.assertIsNone(dlg.snapshot)
        self.assertTrue(dlg.package_button.isEnabled())
        with patch("character_texts_dialog.CharacterPackageDialog") as opened:
            dlg.open_package()
            self.assertEqual(opened.call_args.args[0], self.target)


if __name__ == "__main__":
    unittest.main()
