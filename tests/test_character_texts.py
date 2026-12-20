"""Offline regression tests for per-character SavedVariables discovery."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from character_texts import (
    ADDONS, CharacterDataError, LEGACY, MAX_BYTES, discover_characters,
    parse_personal_texts, read_personal_texts,
)


def saved(root, account, realm, name):
    folder = root / "WTF" / "Account" / account / realm / name / "SavedVariables"
    folder.mkdir(parents=True)
    return folder


def data(addon, text="Beim Bart!"):
    return f'{addon}_CharacterDB = {{ personalTexts = {{ TEST = {{ "{text}" }} }} }}'


class CharacterTests(unittest.TestCase):
    def test_exact_client_and_character_scope(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = saved(root / "WoW-Forever", "ACCOUNT1", "Realm", "Biergar")
            b = saved(root / "WoW-Forever", "ACCOUNT2", "Realm", "Biergar")
            c = saved(root / "WoW-Forever", "ACCOUNT1", "OtherRealm", "Biergar")
            other = saved(root / "_classic_era_", "ACCOUNT1", "Realm", "Biergar")
            for folder, text in ((a, "A"), (b, "B"), (c, "C"), (other, "D")):
                (folder / "JaegerRP.lua").write_text(data("JaegerRP", text), encoding="utf-8")
            account_data = root / "WoW-Forever" / "WTF" / "Account" / "ACCOUNT1" / "SavedVariables"
            account_data.mkdir()
            (account_data / "JaegerRP.lua").write_text(data("JaegerRP", "Wrong"), encoding="utf-8")
            before = {p: p.read_bytes() for p in root.rglob("*.lua")}
            chars = discover_characters(root / "WoW-Forever")
            self.assertEqual(len(chars), 3)
            self.assertEqual({(ch.account, ch.realm): read_personal_texts(ch, "JaegerRP").pools[0].entries
                              for ch in chars}, {
                                  ("ACCOUNT1", "Realm"): ("A",),
                                  ("ACCOUNT2", "Realm"): ("B",),
                                  ("ACCOUNT1", "OtherRealm"): ("C",),
                              })
            self.assertFalse(read_personal_texts(chars[0], "PaladinRP").present)
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*.lua")})

    def test_blank_client(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(discover_characters(Path(tmp)), ())

    def test_known_actual_savedvariable_names(self):
        for addon in ADDONS:
            with self.subTest(addon=addon):
                inv = parse_personal_texts(data(addon), addon)
                self.assertEqual(inv.pools[0].locale, LEGACY)
                self.assertEqual(inv.pools[0].entries, ("Beim Bart!",))

    def test_realistic_serialization(self):
        source = r'''
-- SavedVariables
JaegerRP_CharacterDB = {
    ["outputLanguage"] = "deDE",
    ["cooldown"] = 1.25e-3,
    ["enabled"] = true,
    ["settings"] = { ["number"] = -5, ["empty"] = nil },
    ["personalTexts"] = {
        ["HUNTERS_MARK"] = { "Legacy" },
    },
    ["personalTextsByLocale"] = {
        ["deDE"] = { ["HUNTERS_MARK"] = {
            ["ziel"] = { [2] = "Zwei", [1] = "Gr\195\188\195\159e, %s!" },
            ["gruppe"] = { "*gr\195\188\195\159t.*" },
        }},
        enUS = { HUNTERS_MARK = { "Hello %s" } },
        frFR = { HUNTERS_MARK = { "Salut \"%s\"" } },
    },
}
'''
        result = parse_personal_texts(source, "JaegerRP")
        actual = {(p.locale, p.context): p.entries for p in result.pools}
        self.assertEqual(actual, {
            (LEGACY, "direkt"): ("Legacy",),
            ("deDE", "gruppe"): ("*grüßt.*",),
            ("deDE", "ziel"): ("Grüße, %s!", "Zwei"),
            ("enUS", "direkt"): ("Hello %s",),
            ("frFR", "direkt"): ('Salut "%s"',),
        })
        self.assertEqual(result.warnings, ())

    def test_malformed_pools_do_not_hide_valid_other_language(self):
        source = '''RPChatMod_CharacterDB = {
            personalTextsByLocale = {
                deDE = { TEST = {[2]="gap"}, BROKEN = false },
                frFR = { TEST = { "Bon" } },
                xxXX = { TEST = { "unknown locale" } },
            },
        }'''
        inv = parse_personal_texts(source, "RPChatMod")
        self.assertEqual([(p.locale, p.entries) for p in inv.pools], [("frFR", ("Bon",))])
        self.assertEqual(len(inv.warnings), 3)

    def test_unsupported_syntax_does_not_execute_or_guess(self):
        for source in (
            'JaegerRP_CharacterDB = build()',
            'JaegerRP_CharacterDB = {}\nos.execute("bad")',
            'Other_CharacterDB = {}',
            'JaegerRP_CharacterDB = { personalTexts = { TEST = { "a" .. "b" } } }',
            'JaegerRP_CharacterDB = { personalTexts = {}, personalTexts = {} }',
            'JaegerRP_CharacterDB = { personalTexts = { TEST = {"unfinished"} }',
            'JaegerRP_CharacterDB = { text = "\\z" }',
            'JaegerRP_CharacterDB = ' + '{' * 40 + '}' * 40,
        ):
            with self.subTest(source=source), self.assertRaises(CharacterDataError):
                parse_personal_texts(source, "JaegerRP")

    def test_missing_empty_invalid_and_oversized_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = saved(root, "A", "R", "C")
            char, = discover_characters(root)
            path = folder / "JaegerRP.lua"
            self.assertFalse(read_personal_texts(char, "JaegerRP").present)
            path.write_bytes(b"\xef\xbb\xbfJaegerRP_CharacterDB = {}")
            self.assertTrue(read_personal_texts(char, "JaegerRP").present)
            self.assertEqual(read_personal_texts(char, "JaegerRP").pools, ())
            path.write_bytes(b"\xff")
            with self.assertRaises(CharacterDataError):
                read_personal_texts(char, "JaegerRP")
            path.write_bytes(b"x" * (MAX_BYTES + 1))
            with self.assertRaises(CharacterDataError):
                read_personal_texts(char, "JaegerRP")
            with self.assertRaises(CharacterDataError):
                read_personal_texts(char, "../Other")

    def test_links_are_not_followed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = saved(root, "A", "R", "C")
            external = root / "outside.lua"
            external.write_text(data("JaegerRP"), encoding="utf-8")
            path = folder / "JaegerRP.lua"
            try:
                path.symlink_to(external)
            except OSError:
                self.skipTest("Symlinks not available")
            char, = discover_characters(root)
            with self.assertRaises(CharacterDataError):
                read_personal_texts(char, "JaegerRP")
            linked_char = folder.parent.with_name("Other")
            linked_char.symlink_to(folder.parent, target_is_directory=True)
            self.assertEqual(discover_characters(root), (char,))


if __name__ == "__main__":
    unittest.main()
