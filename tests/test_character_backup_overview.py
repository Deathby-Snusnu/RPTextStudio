"""Local backup listings never mix accounts/add-ons or claim file validity."""
import os
import unittest
from unittest.mock import patch

from character_backup_overview import inspect_backups
from character_texts import CharacterDataError
from character_text_transfer import list_backups
from test_character_comparison import ADDON, SAVED, Fixture


class BackupOverviewTests(Fixture, unittest.TestCase):
    def backup(self, suffix, *, character=None, addon=ADDON, contents=SAVED):
        character = character or self.char
        path = character.saved_variables / f"{addon}.lua.rptextstudio.{suffix}.bak"
        path.write_bytes(contents)
        return path

    def test_exact_identity_and_latest_first(self):
        older = self.backup("old")
        newer = self.backup("new", contents=b"not validated")
        os.utime(older, (1000, 1000))
        os.utime(newer, (2000, 2000))
        self.backup("other", character=self.other)
        self.backup("other-addon", addon="HexerRP")
        (self.char.saved_variables / (ADDON + ".lua.bak")).write_bytes(SAVED)
        (self.char.saved_variables / (ADDON + ".lua.rptextstudio.dir.bak")).mkdir()
        entries = inspect_backups(self.char, ADDON)
        self.assertEqual([x.name for x in entries], [newer.name, older.name])
        self.assertEqual(entries[0].size, len(b"not validated"))
        self.assertEqual(entries[0].modified_ns, newer.stat().st_mtime_ns)
        self.assertEqual(entries[0].link_count, 1)
        self.assertEqual(self.path.read_bytes(), SAVED)
        self.assertEqual(self.other_path.read_bytes(), SAVED)

    def test_changed_metadata_and_missing_target(self):
        backup = self.backup("old")
        before = inspect_backups(self.char, ADDON)
        self.path.unlink()
        self.assertEqual(inspect_backups(self.char, ADDON), before)
        backup.write_bytes(b"changed")
        self.assertNotEqual(inspect_backups(self.char, ADDON), before)
        backup.unlink()
        self.assertEqual(inspect_backups(self.char, ADDON), ())
        self.assertFalse(self.path.exists())

    def test_invalid_addon_and_linked_backup(self):
        self.backup("real")
        with self.assertRaises(CharacterDataError):
            inspect_backups(self.char, "../outside")
        link = self.char.saved_variables / f"{ADDON}.lua.rptextstudio.link.bak"
        try:
            link.symlink_to(self.other_path)
        except (OSError, NotImplementedError):
            self.skipTest("symlink support unavailable")
        self.assertEqual(len(inspect_backups(self.char, ADDON)), 1)

    def test_hardlinked_backup_excluded_and_change_during_inspection_rejected(self):
        backup = self.backup("real")
        link = self.char.saved_variables / f"{ADDON}.lua.rptextstudio.link.bak"
        try:
            os.link(self.other_path, link)
        except (OSError, NotImplementedError):
            self.skipTest("hard links unavailable")
        self.assertEqual([entry.name for entry in inspect_backups(self.char, ADDON)], [backup.name])
        link.unlink()

        def link_after_listing(character, addon):
            names = list_backups(character, addon)
            os.link(backup, link)
            return names

        with patch("character_backup_overview.list_backups", side_effect=link_after_listing):
            with self.assertRaises(CharacterDataError):
                inspect_backups(self.char, ADDON)


if __name__ == "__main__":
    unittest.main()
