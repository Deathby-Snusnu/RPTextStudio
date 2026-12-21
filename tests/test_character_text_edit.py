"""Regression tests for the surgical, reviewed SavedVariables edit path."""
import codecs
from dataclasses import replace
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from character_texts import CharacterDataError, discover_characters, read_personal_texts
from character_pool_kinds import (ORDINARY, AMBIENT, MUSIC, available_kinds, ambient_keys,
                                  pool_kind, key_options, editor_key)
from character_text_edit import (
    _check_process_rows, apply_edit, assert_wow_closed, prepare_edit, suggest_keys, validate_entries, validate_key,
)

from character_text_priority import (
    MIN_VERSIONS, Priority, apply_priority, prepare_priority, read_priority, runtime_supported,
)

ADDON = "JaegerRP"
KEY = "HUNTERS_MARK"
BASE = (
    '-- user settings\r\n'
    'JaegerRP_CharacterDB = {\r\n'
    '  ["outputLanguage"] = "deDE", -- keep exactly\r\n'
    '  ["personalTexts"] = { ["HUNTERS_MARK"] = { "Legacy" } },\r\n'
    '  ["personalTextsByLocale"] = {\r\n'
    '    ["deDE"] = { ["HUNTERS_MARK"] = { [1]="Alt", ["ziel"] = {"Ziel %s"}, '
    '[2]="Alt2", ["gruppe"] = {"Gruppe"} }, ["PET_ATTACK"] = {"Nicht ändern"} },\r\n'
    '    ["enUS"] = { ["HUNTERS_MARK"] = { "Hello" } },\r\n'
    '  },\r\n'
    '  ["musicChance"] = 0.125e-1,\r\n'
    '}\r\n'
).encode("utf-8")
BASE = b"\xef\xbb\xbf" + BASE


class EditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("Biergar", "Ragna"):
            folder = self.root / "WTF" / "Account" / "A" / "Realm" / name / "SavedVariables"
            folder.mkdir(parents=True)
            (folder / (ADDON + ".lua")).write_bytes(BASE)
        self.char, self.other = discover_characters(self.root)
        self.path = self.char.saved_variables / (ADDON + ".lua")
        self.other_path = self.other.saved_variables / (ADDON + ".lua")

    def plan(self, entries, *, locale="deDE", key=KEY, context="direkt",
             snapshot=None, create_only=False):
        if snapshot is None:
            snapshot = self.path.read_bytes()
        return prepare_edit(self.char, ADDON, locale, key, context, snapshot,
                            entries, create_only=create_only)

    def _install_priority_version(self, version="0.7.6"):
        toc = self.root / "Interface" / "AddOns" / ADDON / (ADDON + ".toc")
        toc.parent.mkdir(parents=True, exist_ok=True)
        toc.write_text("## Version: " + version + "\n", encoding="utf-8")
        return toc

    def test_priority_runtime_versions_and_default(self):
        self.assertEqual(len(MIN_VERSIONS), 10)
        self.assertEqual(read_priority(BASE, ADDON), Priority(100, "default"))
        self.assertFalse(runtime_supported(self.root, ADDON))
        with self.assertRaises(CharacterDataError):
            prepare_priority(self.char, ADDON, BASE, 50)
        toc = self._install_priority_version("0.7.5")
        self.assertFalse(runtime_supported(self.root, ADDON))
        self._install_priority_version()
        self.assertTrue(runtime_supported(self.root, ADDON))
        self.assertFalse(prepare_priority(self.char, ADDON, BASE, 100).changed)
        toc.write_text("## Version: 0.7.6\n## Version: bad\n", encoding="utf-8")
        self.assertFalse(runtime_supported(self.root, ADDON))

    def test_priority_exact_single_field_transaction_and_backup(self):
        self._install_priority_version()
        plan = prepare_priority(self.char, ADDON, BASE, 37)
        self.assertEqual(plan.before, Priority(100, "default"))
        self.assertIn('["personalTextChance"] = 37', plan.diff())
        self.assertEqual(plan.updated.replace(b' ["personalTextChance"] = 37, ', b'', 1), BASE)
        self.assertEqual(self.path.read_bytes(), BASE)
        with self.assertRaises(CharacterDataError):
            apply_priority(plan, confirmed_closed=False)
        with patch("character_text_edit.assert_wow_closed") as closed:
            backup = apply_priority(plan, confirmed_closed=True)
        self.assertGreaterEqual(closed.call_count, 2)
        self.assertEqual(backup.read_bytes(), BASE)
        self.assertEqual(self.other_path.read_bytes(), BASE)
        self.assertEqual(read_priority(self.path.read_bytes(), ADDON), Priority(37, "valid"))
        updated = self.path.read_bytes()
        plan = prepare_priority(self.char, ADDON, updated, 0)
        self.assertEqual(plan.updated, updated.replace(b'= 37, ', b'= 0, ', 1))
        with patch("character_text_edit.assert_wow_closed"):
            apply_priority(plan, confirmed_closed=True)
        self.assertEqual(read_priority(self.path.read_bytes(), ADDON), Priority(0, "valid"))

    def test_priority_invalid_values_and_no_implicit_repair(self):
        self._install_priority_version()
        for spelling, expected in (
            ("true", Priority(100,"invalid")), ('"37"', Priority(100,"invalid")),
            ("101", Priority(100,"invalid")), ("-1", Priority(100,"invalid")),
            ("12.5", Priority(100,"invalid")), ("nil", Priority(100,"default")),
            ("5e1", Priority(50,"valid")), ("50.0", Priority(50,"valid")),
        ):
            with self.subTest(spelling=spelling):
                raw = f"{ADDON}_CharacterDB = {{ personalTextChance = {spelling}, musicChance = 15 }}".encode()
                self.path.write_bytes(raw)
                self.assertEqual(read_priority(raw, ADDON), expected)
                plan = prepare_priority(self.char, ADDON, raw, 100)
                self.assertEqual(plan.changed, expected != Priority(100,"default"))
                self.assertEqual(self.path.read_bytes(), raw)
        for invalid in (True, "50", 50.0, -1, 101):
            with self.assertRaises(CharacterDataError):
                prepare_priority(self.char, ADDON, self.path.read_bytes(), invalid)

    def test_priority_stale_and_forged_plans_fail_closed(self):
        self._install_priority_version()
        plan = prepare_priority(self.char, ADDON, BASE, 50)
        with patch("character_text_edit.assert_wow_closed"):
            with self.assertRaises(CharacterDataError):
                apply_priority(replace(plan, updated=BASE), confirmed_closed=True)
            self.path.write_bytes(BASE + b"-- concurrent")
            with self.assertRaises(CharacterDataError):
                apply_priority(plan, confirmed_closed=True)
        self.assertFalse(list(self.path.parent.glob("*.bak")))
        self.assertEqual(self.other_path.read_bytes(), BASE)

    def test_ambient_categories_match_class_runtime(self):
        expected = {
            "JaegerRP": "PET WEAPON TRACKING CAMP WILDERNESS WEATHER PROVISIONS TROPHY BOW FIREARM WATCH TRAVEL",
            "PaladinRP": "PRAYER OATH REFLECTION VIGIL BLESSING",
            "DruidenRP": "NATURE BALANCE DREAM SHAPESHIFT SPIRITS",
            "HexerRP": "MURMUR DISTURBED OUTBURST DEMONIC_WHISPER DEMONIC_SAY DEMONIC_YELL",
            "MagierRP": "", "KriegerRP": "", "PriesterRP": "", "SchurkenRP": "", "SchamanenRP": "",
        }
        for addon, categories in expected.items():
            with self.subTest(addon=addon):
                self.assertEqual(available_kinds(addon), (ORDINARY, AMBIENT, MUSIC))
                self.assertEqual(ambient_keys(addon), ("AMBIENT_DEFAULT",
                    *("AMBIENT_" + c for c in categories.split())))
                self.assertEqual(pool_kind(addon, "AMBIENT_DEFAULT"), AMBIENT)
                self.assertEqual(pool_kind(addon, "MUSIC_TEST"), MUSIC)
                self.assertEqual(pool_kind(addon, "TEST"), ORDINARY)
        self.assertEqual(available_kinds("RPChatMod"), (ORDINARY,))
        self.assertEqual(ambient_keys("RPChatMod"), ())
        self.assertEqual(pool_kind("RPChatMod", "AMBIENT_DEFAULT"), ORDINARY)

    def test_music_suggestions_are_prefixed_and_use_class_registry(self):
        keys = ("HUNTERS_MARK", "CUSTOM", "AMBIENT_PET", "MUSIC_CUSTOM")
        self.assertEqual(key_options(ADDON, ORDINARY, keys), ("CUSTOM", "HUNTERS_MARK"))
        self.assertEqual(key_options(ADDON, MUSIC, keys, ("HUNTERS_MARK", "PET_ATTACK")),
                         ("MUSIC_CUSTOM", "MUSIC_HUNTERS_MARK", "MUSIC_PET_ATTACK"))
        self.assertEqual(key_options(ADDON, MUSIC, keys, ()), ("MUSIC_CUSTOM",))
        self.assertNotIn("MUSIC_MUSIC_CUSTOM", key_options(ADDON, MUSIC, (), keys))
        self.assertEqual(key_options("RPChatMod", MUSIC, keys, keys), ())
        self.assertEqual(editor_key(ADDON, MUSIC, "HUNTERS_MARK"), "MUSIC_HUNTERS_MARK")
        self.assertEqual(editor_key(ADDON, MUSIC, "MUSIC_HUNTERS_MARK"), "MUSIC_HUNTERS_MARK")
        self.assertEqual(editor_key(ADDON, MUSIC, ""), "")
        self.assertEqual(editor_key(ADDON, ORDINARY, "HUNTERS_MARK"), "HUNTERS_MARK")

    def test_special_pool_target_validation_and_literal_percent(self):
        for key in ("AMBIENT_DEFAULT", "AMBIENT_PET", "MUSIC_HUNTERS_MARK"):
            with self.subTest(key=key):
                with self.assertRaises(CharacterDataError):
                    self.plan(("Hallo %s",), key=key)
                plan = self.plan(("100%% bereit", "*hält Wache.*"), key=key)
                self.assertTrue(plan.changed)
                self.assertIn(key.encode(), plan.updated)
        validate_entries("HexerRP", "direkt", ("Hallo %p",), key="AMBIENT_MURMUR")
        validate_entries("HexerRP", "ziel", ("%s und %p",), key="MUSIC_SHADOW_BOLT")
        with self.assertRaises(CharacterDataError):
            validate_entries("HexerRP", "direkt", ("%s",), key="AMBIENT_MURMUR")
        # Ordinary custom keys and RPChatMod's manual keys remain compatible.
        validate_entries("RPChatMod", "direkt", ("%s",), key="MUSIC_TEST")
        validate_entries(ADDON, "direkt", ("%s",), key="AMBIENT_OLD_CUSTOM")
        self.assertEqual(self.path.read_bytes(), BASE)

    def test_special_pools_reuse_review_backup_and_character_scope(self):
        plan = self.plan(("Durchatmen.",), key="AMBIENT_PET", locale="frFR", create_only=True)
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_edit(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), BASE)
        self.assertEqual(self.other_path.read_bytes(), BASE)
        inv = read_personal_texts(self.char, ADDON)
        self.assertEqual([p.entries for p in inv.pools if p.key == "AMBIENT_PET"],
                         [("Durchatmen.",)])
        self.assertIn(b'["musicChance"] = 0.125e-1', self.path.read_bytes())

    def test_patch_direct_pool_only_preserves_other_sources(self):
        plan = self.plan(("Neu %s", "*zieht den Bogen.*"))
        self.assertEqual(self.path.read_bytes(), BASE)
        self.assertEqual(plan.before, ("Alt", "Alt2"))
        self.assertTrue(plan.placeholder_changed)
        self.assertIn('Neu %s', plan.diff())
        self.assertTrue(plan.updated.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(plan.updated.count(b"\r\n"), BASE.count(b"\r\n"))
        for keep in (
            b'["outputLanguage"] = "deDE", -- keep exactly',
            b'["personalTexts"] = { ["HUNTERS_MARK"] = { "Legacy" } }',
            b'["ziel"] = {"Ziel %s"}', b'["gruppe"] = {"Gruppe"}',
            b'["PET_ATTACK"] = {"Nicht \xc3\xa4ndern"}',
            b'["enUS"] = { ["HUNTERS_MARK"] = { "Hello" } }',
            b'["musicChance"] = 0.125e-1',
        ):
            self.assertIn(keep, plan.updated)
        with patch("character_text_edit.assert_wow_closed") as closed:
            backup = apply_edit(plan, confirmed_closed=True)
        self.assertGreaterEqual(closed.call_count, 2)
        self.assertEqual(backup.read_bytes(), BASE)
        self.assertEqual(self.path.read_bytes(), plan.updated)
        self.assertEqual(self.other_path.read_bytes(), BASE)
        pools = {(p.locale, p.key, p.context): p.entries for p in read_personal_texts(self.char, ADDON).pools}
        self.assertEqual(pools["deDE", KEY, "direkt"], ("Neu %s", "*zieht den Bogen.*"))
        self.assertEqual(pools["deDE", KEY, "ziel"], ("Ziel %s",))
        self.assertEqual(pools["enUS", KEY, "direkt"], ("Hello",))
        self.assertFalse(list(self.path.parent.glob("*.tmp")))
        self.assertFalse(list(self.path.parent.glob("*.lock")))

    def test_create_at_each_missing_level(self):
        for start in (
            b'JaegerRP_CharacterDB = {}',
            b'JaegerRP_CharacterDB = { personalTextsByLocale = {} }',
            b'JaegerRP_CharacterDB = { personalTextsByLocale = {frFR={}} }',
            b'JaegerRP_CharacterDB = { personalTextsByLocale = {frFR={HUNTERS_MARK={}}} }',
        ):
            with self.subTest(start=start):
                self.path.write_bytes(start)
                plan = self.plan(("Bonjour %s",), locale="frFR", context="ziel", create_only=True)
                with patch("character_text_edit.assert_wow_closed"):
                    backup = apply_edit(plan, confirmed_closed=True)
                self.assertEqual(backup.read_bytes(), start)
                pool, = read_personal_texts(self.char, ADDON).pools
                self.assertEqual((pool.locale, pool.key, pool.context, pool.entries),
                                 ("frFR", KEY, "ziel", ("Bonjour %s",)))

    def test_diff_shows_unicode_separators_without_splitting_them(self):
        plan = self.plan(("Neu",))
        original = 'one\r\ntwo\u2028three\rfour\n'.encode()
        updated = 'one\r\ntwo\u2029three\rfour\n'.encode()
        diff = replace(plan, original=original, updated=updated).diff()
        self.assertIn('-two\\u2028three\n+two\\u2029three', diff)
        self.assertNotIn('\u2028', diff)
        self.assertNotIn('\u2029', diff)
        source = BASE.replace(b'Alt', 'Alt\u2028'.encode(), 1)
        self.path.write_bytes(source)
        diff = self.plan(("Alt\u2029", "Alt2")).diff()
        self.assertIn('\\u2028', diff)
        self.assertIn('\\u2029', diff)

    def test_delete_target_then_last_pool_removes_key(self):
        plan = self.plan((), context="ziel")
        self.assertIn(b'["gruppe"] = {"Gruppe"}', plan.updated)
        self.assertIn(b'[1]="Alt"', plan.updated)
        self.assertNotIn(b'["ziel"] = {"Ziel %s"}', plan.updated)
        self.path.write_bytes(b'JaegerRP_CharacterDB = {personalTextsByLocale = {deDE = {HUNTERS_MARK={"Alt"}}}}')
        plan = self.plan(())
        self.assertNotIn(b"HUNTERS_MARK", plan.updated)

    def test_existing_named_context_replace_isolated(self):
        plan = self.plan(("Neues Ziel %s",), context="ziel")
        self.assertIn(b'[1]="Alt"', plan.updated)
        self.assertIn(b'[2]="Alt2"', plan.updated)
        self.assertIn(b'["gruppe"] = {"Gruppe"}', plan.updated)
        self.assertFalse(plan.placeholder_changed)

    def test_existing_or_malformed_pool_cannot_be_overwritten_by_new(self):
        with self.assertRaises(CharacterDataError):
            self.plan(("Neu",), create_only=True)
        for data in (
            'personalTextsByLocale = false',
            'personalTextsByLocale = { deDE = { HUNTERS_MARK = false }}',
            'personalTextsByLocale = { deDE = { HUNTERS_MARK = {[2]="gap"} }}',
            'personalTextsByLocale = { deDE = { HUNTERS_MARK = {ziel={"old"}, unsupported={"keep"}} }}',
            'personalTextsByLocale = { deDE = { HUNTERS_MARK = {ziel={false}} }}',
        ):
            with self.subTest(data=data):
                raw = f'JaegerRP_CharacterDB = {{{data}}}'.encode()
                self.path.write_bytes(raw)
                with self.assertRaises(CharacterDataError):
                    self.plan(("Neu",))
                self.assertEqual(self.path.read_bytes(), raw)

    def test_noop_does_not_write_backup_or_lock(self):
        plan = self.plan(("Alt", "Alt2"))
        self.assertFalse(plan.changed)
        with patch("character_text_edit.assert_wow_closed") as guard:
            self.assertIsNone(apply_edit(plan, confirmed_closed=True))
        guard.assert_not_called()
        self.assertEqual(tuple(self.path.parent.iterdir()), (self.path,))

    def test_stale_snapshot_before_preview(self):
        self.path.write_bytes(BASE + b"\r\n")
        with self.assertRaisesRegex(CharacterDataError, "seit dem Einlesen"):
            self.plan(("Neu",), snapshot=BASE)

    def test_stale_snapshot_after_preview(self):
        plan = self.plan(("Neu",))
        self.path.write_bytes(BASE + b"\r\n")
        with patch("character_text_edit.assert_wow_closed"), self.assertRaisesRegex(CharacterDataError, "seit der Vorschau"):
            apply_edit(plan, confirmed_closed=True)
        self.assertEqual(self.path.read_bytes(), BASE + b"\r\n")
        self.assertFalse(list(self.path.parent.glob("*.bak")))

    def test_concurrent_change_before_replace_preserves_external_data(self):
        plan = self.plan(("Neu",))
        calls = 0
        def guard():
            nonlocal calls
            calls += 1
            if calls == 2:
                self.path.write_bytes(BASE + b"\r\n")
        with patch("character_text_edit.assert_wow_closed", side_effect=guard), self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=True)
        self.assertEqual(self.path.read_bytes(), BASE + b"\r\n")
        backup, = self.path.parent.glob("*.bak")
        self.assertEqual(backup.read_bytes(), BASE)
        self.assertFalse(list(self.path.parent.glob("*.tmp")))

    def test_unconfirmed_running_and_tampered_plan_never_write(self):
        plan = self.plan(("Neu",))
        with self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=False)
        with patch("character_text_edit.assert_wow_closed", side_effect=CharacterDataError("WoW läuft")), self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=True)
        with self.assertRaises(CharacterDataError):
            apply_edit(replace(plan, updated=b"arbitrary"), confirmed_closed=True)
        self.assertEqual(tuple(self.path.parent.iterdir()), (self.path,))
        self.assertEqual(self.path.read_bytes(), BASE)

    def test_failed_replace_retains_original_and_backup(self):
        plan = self.plan(("Neu",))
        with patch("character_text_edit.assert_wow_closed"), patch("character_text_edit.os.replace", side_effect=OSError("blocked")), self.assertRaises(CharacterDataError):
            apply_edit(plan, confirmed_closed=True)
        self.assertEqual(self.path.read_bytes(), BASE)
        backup, = self.path.parent.glob("*.bak")
        self.assertEqual(backup.read_bytes(), BASE)
        self.assertFalse(list(self.path.parent.glob("*.tmp")))

    def test_missing_file_or_legacy_is_not_writable(self):
        with self.assertRaises(CharacterDataError):
            self.plan(("Neu",), locale="sprachunabhängig")
        self.path.unlink()
        with self.assertRaises(CharacterDataError):
            prepare_edit(self.char, ADDON, "deDE", KEY, "direkt", None, ("Neu",))
        self.assertFalse(self.path.exists())

    def test_validation_contract(self):
        validate_key(KEY)
        for key in ("help", "HELP", "X X", "../foo", "Ä", "MUSIC"):
            with self.subTest(key=key), self.assertRaises(CharacterDataError):
                validate_key(key)
        for line in ("", " ", "/yell test", "|cffffffffx", "bad\t", "*oops", "%% %q", "%", "ü"*128):
            with self.subTest(line=line), self.assertRaises(CharacterDataError):
                validate_entries(ADDON, "direkt", (line,))
        validate_entries(ADDON, "direkt", ("*zeigt auf %s.*", "100%%", "Grüße"))
        validate_entries("HexerRP", "direkt", ("Komm, %p!",))
        for addon, ctx, line in (
            (ADDON, "direkt", "%p"),
            (ADDON, "gruppe", "Für %s"),
            ("RPChatMod", "direkt", "*grinst.*"),
        ):
            with self.assertRaises(CharacterDataError):
                validate_entries(addon, ctx, (line,))

    def test_suggest_keys_from_installed_literal_registry(self):
        path = self.root / "Interface" / "AddOns" / "RPChatMod" / "core" / "SpellRegistry.lua"
        path.parent.mkdir(parents=True)
        path.write_text('add("HUNTER", "HUNTERS_MARK", {1130})\n'
                        'add("MAGE", "FIREBALL", {133})\n', encoding="utf-8")
        self.assertEqual(suggest_keys(self.char, ADDON, ("CUSTOM_HUNT", "HELP")),
                         ("CUSTOM_HUNT", "HUNTERS_MARK"))
        path.write_text('add("HUNTER", "HUNTERS_MARK", user_code())', encoding="utf-8")
        self.assertEqual(suggest_keys(self.char, ADDON, ("CUSTOM_HUNT",)),
                         ("CUSTOM_HUNT",))

    def test_process_guard_fails_closed(self):
        _check_process_rows([["explorer.exe", "100", "Console", "1", "1 K"]])
        for rows in ([], [["INFO: no processes"]], [["WoW-Forever.exe", "100", "Console", "1", "1 K"]]):
            with self.assertRaises(CharacterDataError):
                _check_process_rows(rows)

    def test_process_guard_allows_only_exact_language_server_exception(self):
        language_server = ["WoWLua_LS.exe", "101", "Console", "1", "42 K"]
        _check_process_rows([language_server])
        _check_process_rows([["wowlua_ls.exe", "102", "Console", "1", "42 K"],
                             ["Battle.net.exe", "103", "Console", "1", "42 K"]])
        for name in ("Wow.exe", "WowClassic.exe", "WowClassicEra.exe",
                     "WoW-Forever.exe", "WoW-64.exe", "wowunknownvariant.exe",
                     "wowlua_ls_helper.exe"):
            with self.subTest(name=name), self.assertRaises(CharacterDataError) as error:
                _check_process_rows([language_server, [name, "104", "Console", "1", "42 K"]])
            self.assertIn(f"{name} (PID 104)", str(error.exception))
            self.assertNotIn("WoWLua_LS.exe", str(error.exception))

    def test_process_guard_reports_all_matching_clients(self):
        with self.assertRaises(CharacterDataError) as error:
            _check_process_rows([["Wow.exe", "100", "Console", "1", "42 K"],
                                 ["wowlua_ls.exe", "101", "Console", "1", "42 K"],
                                 ["WowClassic.exe", "102", "Console", "1", "42 K"]])
        self.assertIn("Wow.exe (PID 100), WowClassic.exe (PID 102)", str(error.exception))
        self.assertNotIn("wowlua_ls.exe", str(error.exception))

    def test_process_guard_runs_tasklist_and_allows_save(self):
        if os.name != "nt":
            lookup = lambda name: codecs.lookup("cp437") if name == "oem" else None
            codecs.register(lookup)
            self.addCleanup(codecs.unregister, lookup)
        output = (b'"explorer.exe","100","Console","1","1,234 K"\r\n'
                  b'"caf\x82.exe","101","Console","1","42 K"\r\n'
                  b'"wowlua_ls.exe","102","Console","1","42 K"\r\n')
        result = subprocess.CompletedProcess([], 0, stdout=output)
        with patch("character_text_edit.os", wraps=os) as windows_os, \
             patch("character_text_edit.hidden_subprocess_kwargs", return_value={"creationflags": 123}), \
             patch("character_text_edit.subprocess.run", return_value=result) as run:
            windows_os.name = "nt"
            windows_os.environ = {"SystemRoot": str(self.root)}
            windows_os.O_CREAT, windows_os.O_EXCL, windows_os.O_WRONLY = os.O_CREAT, os.O_EXCL, os.O_WRONLY
            assert_wow_closed()
            plan = self.plan(("Neu",))
            backup = apply_edit(plan, confirmed_closed=True)
        self.assertEqual(run.call_count, 3)
        run.assert_called_with(
            [str(self.root / "System32" / "tasklist.exe"), "/FO", "CSV", "/NH"],
            capture_output=True, timeout=10, check=True, creationflags=123,
        )
        self.assertEqual(backup.read_bytes(), BASE)
        self.assertEqual(self.path.read_bytes(), plan.updated)

    def test_process_guard_errors_block_save(self):
        if os.name != "nt":
            lookup = lambda name: codecs.lookup("cp437") if name == "oem" else None
            codecs.register(lookup)
            self.addCleanup(codecs.unregister, lookup)
        valid = subprocess.CompletedProcess([], 0, stdout=b'"explorer.exe","100","Console","1","42 K"\r\n')
        cases = (
            ("running", subprocess.CompletedProcess([], 0, stdout=b'"WoW-64.exe","100","Console","1","42 K"\r\n'), "WoW läuft"),
            ("timeout", subprocess.TimeoutExpired("tasklist", 10), "konnte nicht geprüft"),
            ("process error", subprocess.CalledProcessError(1, "tasklist"), "konnte nicht geprüft"),
            ("os error", OSError("tasklist unavailable"), "konnte nicht geprüft"),
            ("malformed csv", subprocess.CompletedProcess([], 0, stdout=b'"unterminated'), "konnte nicht geprüft"),
            ("invalid rows", subprocess.CompletedProcess([], 0, stdout=b'"explorer.exe","not-a-pid"\r\n'), "nicht eindeutig"),
        )
        for label, failure, message in cases:
            for fail_on_second_check in (False, True):
                with self.subTest(case=label, second_check=fail_on_second_check):
                    plan = self.plan(("Neu",))
                    results = [valid, failure] if fail_on_second_check else [failure]
                    with patch("character_text_edit.os", wraps=os) as windows_os, \
                         patch("character_text_edit.hidden_subprocess_kwargs", return_value={}), \
                         patch("character_text_edit.subprocess.run", side_effect=results) as run, \
                         self.assertRaisesRegex(CharacterDataError, message):
                        windows_os.name = "nt"
                        windows_os.O_CREAT, windows_os.O_EXCL, windows_os.O_WRONLY = os.O_CREAT, os.O_EXCL, os.O_WRONLY
                        apply_edit(plan, confirmed_closed=True)
                    self.assertEqual(run.call_count, len(results))
                    self.assertEqual(self.path.read_bytes(), BASE)
                    self.assertFalse(list(self.path.parent.glob("*.tmp")))
                    self.assertFalse(list(self.path.parent.glob("*.lock")))
                    backups = list(self.path.parent.glob("*.bak"))
                    self.assertEqual(len(backups), int(fail_on_second_check))
                    for backup in backups:
                        self.assertEqual(backup.read_bytes(), BASE)
                        backup.unlink()


if __name__ == "__main__":
    unittest.main()
