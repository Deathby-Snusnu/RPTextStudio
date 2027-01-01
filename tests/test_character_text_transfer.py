"""Portable RP collection and selective recovery regression tests."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import codecs
import json
import os
import subprocess
import unittest
from unittest.mock import patch

from character_texts import (
    ADDONS, CharacterDataError, PersonalPool, discover_characters, read_personal_texts,
)
from character_text_transfer import (
    Bundle, apply_transfer, export_bundle, list_backups, parse_bundle,
    prepare_import, prepare_restore, read_bundle, write_bundle, MAX_BYTES,
)

ADDON = "JaegerRP"
SOURCE = (
    '-- Test settings\r\n'
    'JaegerRP_CharacterDB = {\r\n'
    '  outputLanguage = "enUS", -- keep exactly\r\n'
    '  personalTexts = { HUNTERS_MARK = {"Legacy"} },\r\n'
    '  personalTextsByLocale = {\r\n'
    '    deDE = { HUNTERS_MARK = { "Alt", ziel = {"Ziel %s"}, "Alt 2", gruppe = {"Gruppe"} }, '
    'PET_ATTACK = {"Keep"} },\r\n'
    '    enUS = { HUNTERS_MARK = {"Hello"} },\r\n'
    '  },\r\n'
    '  musicChance = 0.125e-1,\r\n'
    '}\r\n'
).encode()
SOURCE = b"\xef\xbb\xbf" + SOURCE
BUNDLE = Bundle(ADDON, (
    PersonalPool("deDE", "HUNTERS_MARK", "direkt", ("Neu %s",)),
    PersonalPool("deDE", "HUNTERS_MARK", "ziel", ("Ziel neu %s",)),
    PersonalPool("frFR", "HUNTERS_MARK", "direkt", ("Bonjour",)),
    PersonalPool("deDE", "SERPENT_STING", "gruppe", ("Für den Wald!",)),
))


class TransferTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("CharA", "CharB"):
            folder = self.root / "WTF" / "Account" / "AccountA" / "RealmA" / name / "SavedVariables"
            folder.mkdir(parents=True)
            (folder / (ADDON + ".lua")).write_bytes(SOURCE)
        self.char, self.other = discover_characters(self.root)
        self.path = self.char.saved_variables / (ADDON + ".lua")
        self.other_path = self.other.saved_variables / (ADDON + ".lua")
        self.account_sv = self.root / "WTF" / "Account" / "AccountA" / "SavedVariables"
        self.account_sv.mkdir()
        (self.account_sv / (ADDON + ".lua")).write_bytes(b"account scope")

    def index(self):
        return {(p.locale, p.key, p.context): p.entries
                for p in read_personal_texts(self.char, ADDON).pools}

    def apply(self, plan):
        with patch("character_text_edit.assert_wow_closed"):
            return apply_transfer(plan, confirmed_closed=True)

    def test_roundtrip_export_all_addons_without_character_metadata(self):
        for addon in ADDONS:
            with self.subTest(addon=addon):
                source = SOURCE.replace(b"JaegerRP_CharacterDB", (addon + "_CharacterDB").encode())
                raw = export_bundle(source, addon)
                data = json.loads(raw)
                self.assertEqual(set(data), {"schema", "addon", "pools"})
                self.assertEqual(data["addon"], addon)
                self.assertNotIn(b"Legacy", raw)
                self.assertNotIn(b"musicChance", raw)
                self.assertNotIn(b"CharA", raw)
                self.assertNotIn(b"AccountA", raw)
                self.assertNotIn(b"RealmA", raw)
                bundle = parse_bundle(raw)
                self.assertEqual(len(bundle.pools), 5)

    def test_file_roundtrip_and_existing_export_not_overwritten(self):
        path = self.root / "collection.json"
        raw = export_bundle(SOURCE, ADDON)
        write_bundle(path, raw)
        self.assertEqual(read_bundle(path), parse_bundle(raw))
        with self.assertRaises(FileExistsError):
            write_bundle(path, raw)
        self.assertEqual(path.read_bytes(), raw)
        with self.assertRaises(CharacterDataError):
            write_bundle(self.root / "danger.lua", raw)
        self.assertFalse((self.root / "danger.lua").exists())

    def test_import_default_add_missing_preserves_existing_bytes_and_other_char(self):
        plan = prepare_import(self.char, ADDON, SOURCE, BUNDLE)
        self.assertEqual(plan.skipped, 2)
        self.assertIn("2 vorhandene Pools", plan.review_description)
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertIn(b'"Alt", ziel = {"Ziel %s"}, "Alt 2", gruppe = {"Gruppe"}', plan.updated)
        backup = self.apply(plan)
        self.assertEqual(backup.read_bytes(), SOURCE)
        self.assertEqual(self.other_path.read_bytes(), SOURCE)
        self.assertEqual((self.account_sv / (ADDON + ".lua")).read_bytes(), b"account scope")
        actual = self.index()
        self.assertEqual(actual["deDE", "HUNTERS_MARK", "direkt"], ("Alt", "Alt 2"))
        self.assertEqual(actual["frFR", "HUNTERS_MARK", "direkt"], ("Bonjour",))
        self.assertEqual(actual["deDE", "SERPENT_STING", "gruppe"], ("Für den Wald!",))
        self.assertEqual(actual["enUS", "HUNTERS_MARK", "direkt"], ("Hello",))

    def test_import_with_running_wow_lua_language_server(self):
        if os.name != "nt":
            lookup = lambda name: codecs.lookup("cp437") if name == "oem" else None
            codecs.register(lookup)
            self.addCleanup(codecs.unregister, lookup)
        language_server = b'"wowlua_ls.exe","102","Console","1","42 K"\r\n'
        client = b'"WoW-Forever.exe","103","Console","1","42 K"\r\n'
        plan = prepare_import(self.char, ADDON, SOURCE, BUNDLE)
        with patch("character_text_edit.os", wraps=os) as windows_os, \
             patch("character_text_edit.hidden_subprocess_kwargs", return_value={}), \
             patch("character_text_edit.subprocess.run") as run:
            windows_os.name = "nt"
            windows_os.O_CREAT, windows_os.O_EXCL, windows_os.O_WRONLY = os.O_CREAT, os.O_EXCL, os.O_WRONLY
            run.return_value = subprocess.CompletedProcess([], 0, stdout=language_server + client)
            with self.assertRaisesRegex(CharacterDataError, r"WoW-Forever\.exe \(PID 103\)"):
                apply_transfer(plan, confirmed_closed=True)
            self.assertEqual(self.path.read_bytes(), SOURCE)
            self.assertFalse(list(self.path.parent.glob("*.bak")))
            run.reset_mock()
            run.return_value = subprocess.CompletedProcess([], 0, stdout=language_server)
            backup = apply_transfer(plan, confirmed_closed=True)
            self.assertEqual(run.call_count, 2)
        self.assertEqual(backup.read_bytes(), SOURCE)
        self.assertEqual(self.path.read_bytes(), plan.updated)
        self.assertEqual(self.other_path.read_bytes(), SOURCE)

    def test_import_replace_multiple_pools_one_backup_and_preserve_unmatched(self):
        plan = prepare_import(self.char, ADDON, SOURCE, BUNDLE, mode="replace")
        self.assertTrue(plan.placeholder_changed)
        self.assertEqual(plan.skipped, 0)
        self.assertTrue(plan.updated.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(plan.updated.count(b"\r\n"), SOURCE.count(b"\r\n"))
        for keep in (
            b'outputLanguage = "enUS", -- keep exactly', b'personalTexts = { HUNTERS_MARK = {"Legacy"} }',
            b'musicChance = 0.125e-1', b'PET_ATTACK = {"Keep"}',
            b'enUS = { HUNTERS_MARK = {"Hello"} }', b'gruppe = {"Gruppe"}',
        ):
            self.assertIn(keep, plan.updated)
        self.apply(plan)
        self.assertEqual(len(list(self.path.parent.glob("*.bak"))), 1)
        actual = self.index()
        self.assertEqual(actual["deDE", "HUNTERS_MARK", "direkt"], ("Neu %s",))
        self.assertEqual(actual["deDE", "HUNTERS_MARK", "ziel"], ("Ziel neu %s",))
        self.assertEqual(actual["deDE", "HUNTERS_MARK", "gruppe"], ("Gruppe",))

    def test_import_into_empty_db_and_noop(self):
        blank = b'JaegerRP_CharacterDB = { settings = true }'
        self.path.write_bytes(blank)
        plan = prepare_import(self.char, ADDON, blank, BUNDLE)
        self.apply(plan)
        self.assertIn(b"settings = true", self.path.read_bytes())
        count = len(list(self.path.parent.glob("*.bak")))
        plan = prepare_import(self.char, ADDON, self.path.read_bytes(), BUNDLE)
        self.assertFalse(plan.changed)
        self.assertIsNone(self.apply(plan))
        self.assertEqual(len(list(self.path.parent.glob("*.bak"))), count)

    def test_diff_shows_unicode_separators_without_splitting_them(self):
        plan = prepare_import(self.char, ADDON, SOURCE, BUNDLE)
        original = 'one\r\ntwo\u2028three\rfour\n'.encode()
        updated = 'one\r\ntwo\u2029three\rfour\n'.encode()
        diff = replace(plan, original=original, updated=updated).diff()
        self.assertIn('-two\\u2028three\n+two\\u2029three', diff)
        self.assertNotIn('\u2028', diff)
        self.assertNotIn('\u2029', diff)
        source = SOURCE.replace(b'"Alt"', '"Alt\u2028"'.encode())
        self.path.write_bytes(source)
        bundle = Bundle(ADDON, (PersonalPool("deDE", "HUNTERS_MARK", "direkt",
                                             ("Alt\u2029", "Alt 2")),))
        diff = prepare_import(self.char, ADDON, source, bundle, mode="replace").diff()
        self.assertIn('\\u2028', diff)
        self.assertIn('\\u2029', diff)

    def test_import_does_not_create_unrestorable_backup(self):
        entries = ', '.join('"Text"' for _ in range(101))
        source = f'JaegerRP_CharacterDB = {{personalTextsByLocale = {{deDE = {{HUNTERS_MARK = {{{entries}}}}}}}}}'.encode()
        self.path.write_bytes(source)
        for mode, bundle in (("replace", BUNDLE), ("missing", BUNDLE)):
            with self.subTest(mode=mode), self.assertRaisesRegex(CharacterDataError, "Sicherung.*Maximal 100"):
                prepare_import(self.char, ADDON, source, bundle, mode=mode)
            self.assertEqual(self.path.read_bytes(), source)
            self.assertFalse(list(self.path.parent.glob("*.bak")))

        matching = Bundle(ADDON, (PersonalPool("deDE", "HUNTERS_MARK", "direkt", ("Ignored",)),))
        plan = prepare_import(self.char, ADDON, source, matching, mode="missing")
        self.assertFalse(plan.changed)
        self.assertIsNone(self.apply(plan))

    def test_import_backup_at_pool_limit_can_be_restored(self):
        entries = ', '.join('"Text"' for _ in range(100))
        source = f'JaegerRP_CharacterDB = {{personalTextsByLocale = {{deDE = {{HUNTERS_MARK = {{{entries}}}}}}}}}'.encode()
        self.path.write_bytes(source)
        backup = self.apply(prepare_import(self.char, ADDON, source, BUNDLE, mode="replace"))
        live = self.path.read_bytes()
        plan = prepare_restore(self.char, ADDON, live, backup.name)
        self.apply(plan)
        self.assertEqual(self.index()["deDE", "HUNTERS_MARK", "direkt"], ("Text",) * 100)

    def test_restore_only_personal_localized_pools_not_legacy_or_settings(self):
        first = self.apply(prepare_import(self.char, ADDON, SOURCE, BUNDLE, mode="replace"))
        live = self.path.read_bytes().replace(b'outputLanguage = "enUS"', b'outputLanguage = "frFR"')
        live = live.replace(b'{"Legacy"}', b'{"New legacy"}').replace(b'0.125e-1', b'0.75')
        self.path.write_bytes(live)
        self.assertEqual(list_backups(self.char, ADDON), (first.name,))
        plan = prepare_restore(self.char, ADDON, live, first.name)
        self.assertIn("Wiederherstellung", plan.review_description)
        changes = {(c.locale, c.key, c.context): c for c in plan.pool_changes}
        replacement = changes["deDE", "HUNTERS_MARK", "direkt"]
        self.assertEqual((replacement.status, replacement.before, replacement.after),
                         ("Ersetzt", ("Neu %s",), ("Alt", "Alt 2")))
        removed = changes["frFR", "HUNTERS_MARK", "direkt"]
        self.assertEqual((removed.status, removed.before, removed.after),
                         ("Entfernt", ("Bonjour",), None))
        self.assertNotIn(("enUS", "HUNTERS_MARK", "direkt"), changes)
        self.assertNotIn(("deDE", "PET_ATTACK", "direkt"), changes)
        self.assertIn(b'outputLanguage = "frFR"', plan.updated)
        self.assertIn(b'{"New legacy"}', plan.updated)
        self.assertIn(b'musicChance = 0.75', plan.updated)
        recovery_backup = self.apply(plan)
        self.assertEqual(recovery_backup.read_bytes(), live)
        self.assertNotEqual(first, recovery_backup)
        self.assertEqual(self.other_path.read_bytes(), SOURCE)
        actual = self.index()
        self.assertEqual(actual["deDE", "HUNTERS_MARK", "direkt"], ("Alt", "Alt 2"))
        self.assertNotIn(("frFR", "HUNTERS_MARK", "direkt"), actual)
        self.assertNotIn(("deDE", "SERPENT_STING", "gruppe"), actual)

    def test_comparison_for_import_addition_and_replacement(self):
        plan = prepare_import(self.char, ADDON, SOURCE, BUNDLE, mode="replace")
        changes = {(c.locale, c.key, c.context): c for c in plan.pool_changes}
        added = changes["frFR", "HUNTERS_MARK", "direkt"]
        self.assertEqual((added.status, added.before, added.after),
                         ("Neu", None, ("Bonjour",)))
        replacement = changes["deDE", "HUNTERS_MARK", "ziel"]
        self.assertEqual((replacement.status, replacement.before, replacement.after),
                         ("Ersetzt", ("Ziel %s",), ("Ziel neu %s",)))
        self.assertEqual(len(changes), 4)
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_restore_backup_before_branch_existed(self):
        initial = b'JaegerRP_CharacterDB = { other = "old" }'
        self.path.write_bytes(initial)
        backup = self.apply(prepare_import(self.char, ADDON, initial, BUNDLE))
        changed = self.path.read_bytes().replace(b'"old"', b'"new"')
        self.path.write_bytes(changed)
        plan = prepare_restore(self.char, ADDON, changed, backup.name)
        self.apply(plan)
        self.assertNotIn(b"personalTextsByLocale", self.path.read_bytes())
        self.assertIn(b'other = "new"', self.path.read_bytes())

    def test_restore_wrong_file_name_and_stale_backup_rejected(self):
        backup = self.apply(prepare_import(self.char, ADDON, SOURCE, BUNDLE))
        live = self.path.read_bytes()
        for name in ("../" + backup.name, "PaladinRP.lua.rptextstudio.foo.bak", "JaegerRP.lua.bak"):
            with self.subTest(name=name), self.assertRaises(CharacterDataError):
                prepare_restore(self.char, ADDON, live, name)
        plan = prepare_restore(self.char, ADDON, live, backup.name)
        backup.write_bytes(SOURCE + b"\r\n")
        with self.assertRaises(CharacterDataError):
            self.apply(plan)
        self.assertEqual(self.path.read_bytes(), live)

    def test_restore_links_and_malformed_backups_not_used(self):
        malformed = self.path.parent / "JaegerRP.lua.rptextstudio.bad.bak"
        malformed.write_bytes(b'JaegerRP_CharacterDB = user_code()')
        with self.assertRaises(CharacterDataError):
            prepare_restore(self.char, ADDON, SOURCE, malformed.name)
        linked = self.path.parent / "JaegerRP.lua.rptextstudio.link.bak"
        try:
            linked.symlink_to(self.other_path)
        except OSError:
            self.skipTest("Symlinks not available")
        self.assertNotIn(linked.name, list_backups(self.char, ADDON))
        with self.assertRaises(CharacterDataError):
            prepare_restore(self.char, ADDON, SOURCE, linked.name)

    def test_restore_rejects_hardlinks_before_and_after_preview(self):
        linked = self.path.parent / "JaegerRP.lua.rptextstudio.link.bak"
        try:
            os.link(self.other_path, linked)
        except (OSError, NotImplementedError):
            self.skipTest("hard links unavailable")
        self.assertNotIn(linked.name, list_backups(self.char, ADDON))
        with self.assertRaises(CharacterDataError):
            prepare_restore(self.char, ADDON, SOURCE, linked.name)
        linked.unlink()

        backup = self.apply(prepare_import(self.char, ADDON, SOURCE, BUNDLE))
        live = self.path.read_bytes()
        plan = prepare_restore(self.char, ADDON, live, backup.name)
        os.link(backup, linked)
        with self.assertRaises(CharacterDataError):
            self.apply(plan)
        self.assertEqual(self.path.read_bytes(), live)
        self.assertEqual(self.other_path.read_bytes(), SOURCE)

    def test_validation_duplicate_wrong_addon_schema_payload(self):
        samples = (
            b'{"schema":1,"schema":1,"addon":"JaegerRP","pools":[]}',
            b'{"schema":true,"addon":"JaegerRP","pools":[]}',
            b'{"schema":2,"addon":"JaegerRP","pools":[]}',
            b'{"schema":1,"addon":"../../x","pools":[]}',
            b'{"schema":1,"addon":"JaegerRP","character":"CharA","pools":[]}',
            b'[]', b'\xff', b'x'*(MAX_BYTES+1),
        )
        for raw in samples:
            with self.subTest(raw=raw[:90]), self.assertRaises(CharacterDataError):
                parse_bundle(raw)
        row = {"locale": "deDE", "key": "HUNTERS_MARK", "context": "direkt", "entries": ["OK"]}
        for rows in ([row, row], [{**row, "entries": ["/yell typo"]}],
                     [{**row, "locale": "xxXX"}], [{**row, "entries": []}],
                     [{**row, "key": "HELP"}], [{**row, "entries": [42]}],
                     [{**row, "entries": ["%q"]}]):
            with self.subTest(rows=rows), self.assertRaises(CharacterDataError):
                parse_bundle(json.dumps({"schema": 1, "addon": ADDON, "pools": rows}).encode())
        with self.assertRaises(CharacterDataError):
            prepare_import(self.char, ADDON, SOURCE, Bundle("PaladinRP", BUNDLE.pools))
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_malformed_snapshot_fails_without_omitting_unrecognized_fields(self):
        for bad in (
            b'JaegerRP_CharacterDB = { personalTextsByLocale = false }',
            b'JaegerRP_CharacterDB = { personalTextsByLocale = { deDE = { HUNTERS_MARK = { [2] = "gap" } } } }',
            b'JaegerRP_CharacterDB = { personalTextsByLocale = { deDE = { HUNTERS_MARK = { other = "x" } } } }',
        ):
            with self.subTest(bad=bad):
                self.path.write_bytes(bad)
                with self.assertRaises(CharacterDataError):
                    export_bundle(bad, ADDON)
                with self.assertRaises(CharacterDataError):
                    prepare_import(self.char, ADDON, bad, BUNDLE)
                self.assertEqual(self.path.read_bytes(), bad)

    def test_confirmation_running_stale_and_tampered_plan(self):
        plan = prepare_import(self.char, ADDON, SOURCE, BUNDLE)
        with self.assertRaises(CharacterDataError):
            apply_transfer(plan, confirmed_closed=False)
        with patch("character_text_edit.assert_wow_closed", side_effect=CharacterDataError("WoW läuft")), self.assertRaises(CharacterDataError):
            apply_transfer(plan, confirmed_closed=True)
        with self.assertRaises(CharacterDataError):
            self.apply(replace(plan, updated=b"tampered"))
        self.path.write_bytes(SOURCE + b"\r\n")
        with self.assertRaises(CharacterDataError):
            self.apply(plan)
        self.assertEqual(self.path.read_bytes(), SOURCE + b"\r\n")
        self.assertFalse(list(self.path.parent.glob("*.bak")))

    def test_failed_replace_with_batch_keeps_original_and_backup(self):
        plan = prepare_import(self.char, ADDON, SOURCE, BUNDLE, mode="replace")
        with patch("character_text_edit.assert_wow_closed"), patch("character_text_edit.os.replace", side_effect=OSError("blocked")), self.assertRaises(CharacterDataError):
            apply_transfer(plan, confirmed_closed=True)
        self.assertEqual(self.path.read_bytes(), SOURCE)
        backup, = self.path.parent.glob("*.bak")
        self.assertEqual(backup.read_bytes(), SOURCE)
        self.assertFalse(list(self.path.parent.glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()
