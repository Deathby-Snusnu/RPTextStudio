from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from character_addon_scope import discover_addon_scope, LOCAL, MISSING, UNCLEAR
from character_text_presentation import matches_pool, readable_key
from character_texts import ADDONS, Character, CharacterDataError, PersonalPool


class CharacterAddonScopeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.one = Character(self.root, "A", "Realm1", "Test")
        self.two = Character(self.root, "B", "Realm2", "Test")
        for char in (self.one, self.two):
            char.saved_variables.mkdir(parents=True)
        self.addons = self.root / "Interface" / "AddOns"
        self.addons.mkdir(parents=True)

    def test_selects_installed_folders_and_only_selected_characters_files_without_parsing(self):
        (self.addons / "JaegerRP").mkdir()
        (self.one.saved_variables / "HexerRP.lua").write_bytes(b"not readable Lua")
        (self.two.saved_variables / "PaladinRP.lua").write_bytes(b"not readable Lua")
        (self.addons / "RPControlCenter").mkdir()
        (self.one.saved_variables.parent.parent / "SchurkenRP.lua").write_bytes(b"other scope")
        before = {p: p.read_bytes() for p in self.root.rglob("*.lua")}
        with patch("pathlib.Path.open", side_effect=AssertionError("metadata only")):
            first = discover_addon_scope(self.one)
            second = discover_addon_scope(self.two)
        self.assertEqual(first.choices(), ("JaegerRP", "HexerRP"))
        self.assertEqual(second.choices(), ("JaegerRP", "PaladinRP"))
        self.assertEqual(first.choices(show_all=True), ADDONS)
        lookup = {item.addon: item for item in first.entries}
        self.assertEqual(lookup["JaegerRP"].folder, LOCAL)
        self.assertEqual(lookup["JaegerRP"].saved_file, MISSING)
        self.assertEqual(lookup["HexerRP"].folder, MISSING)
        self.assertEqual(lookup["HexerRP"].saved_file, LOCAL)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*.lua")})

    def test_nonregular_character_file_and_addon_path_remain_visible_as_unclear(self):
        (self.one.saved_variables / "DruidenRP.lua").mkdir()
        (self.addons / "HexerRP").write_text("not an addon folder")
        scope = discover_addon_scope(self.one)
        states = {item.addon: item for item in scope.entries}
        self.assertEqual(scope.choices(), ("DruidenRP", "HexerRP"))
        self.assertEqual(states["DruidenRP"].saved_file, UNCLEAR)
        self.assertEqual(states["HexerRP"].folder, UNCLEAR)

    def test_missing_addon_root_keeps_archive_file_visible_without_claiming_installation(self):
        self.addons.rmdir()
        (self.one.saved_variables / "PriesterRP.lua").touch()
        scope = discover_addon_scope(self.one)
        self.assertFalse(scope.folder_checked)
        self.assertEqual(scope.choices(), ("PriesterRP",))
        self.assertTrue(all(entry.folder == MISSING for entry in scope.entries))

    def test_missing_interface_is_missing(self):
        self.addons.rmdir()
        self.addons.parent.rmdir()
        scope = discover_addon_scope(self.one)
        self.assertFalse(scope.folder_checked)
        self.assertTrue(all(entry.folder == MISSING for entry in scope.entries))

    def test_unsafe_addon_root_is_unclear(self):
        self.addons.rmdir()
        self.addons.write_text("not a directory")
        scope = discover_addon_scope(self.one)
        self.assertFalse(scope.folder_checked)
        self.assertEqual(scope.choices(), ADDONS)
        self.assertTrue(all(entry.folder == UNCLEAR for entry in scope.entries))
        self.assertTrue(all("AddOn-Ordner nicht sicher prüfbar" in entry.description
                            for entry in scope.entries))

    def test_inaccessible_addon_root_is_unclear(self):
        original_lstat = Path.lstat

        def lstat(path, *args, **kwargs):
            if path == self.addons:
                raise PermissionError("inaccessible")
            return original_lstat(path, *args, **kwargs)

        with patch.object(Path, "lstat", lstat):
            scope = discover_addon_scope(self.one)
        self.assertFalse(scope.folder_checked)
        self.assertTrue(all(entry.folder == UNCLEAR for entry in scope.entries))

    def test_linked_addon_root_or_interface_is_unclear(self):
        self.addons.rmdir()
        for link in (self.addons, self.addons.parent):
            with self.subTest(link=link):
                if link == self.addons.parent:
                    link.rmdir()
                try:
                    link.symlink_to(self.root / "missing", target_is_directory=True)
                except (OSError, NotImplementedError):
                    self.skipTest("directory symlinks unavailable")
                try:
                    scope = discover_addon_scope(self.one)
                    self.assertFalse(scope.folder_checked)
                    self.assertTrue(all(entry.folder == UNCLEAR for entry in scope.entries))
                finally:
                    link.unlink()

    def test_invalid_character_scope_rejected(self):
        with self.assertRaises(CharacterDataError):
            discover_addon_scope(Character(self.root, "..", "Realm1", "Test"))


class CharacterTextPresentationTests(unittest.TestCase):
    def test_search_display_labels_preserves_exact_pool_data(self):
        pool = PersonalPool("deDE", "MUSIC_HUNTERS_MARK", "ziel", ("Beim Bart!",))
        self.assertEqual(readable_key(pool.key), "MUSIC HUNTERS MARK")
        for needle in ("music_hunters_mark", "beim bart"):
            self.assertTrue(matches_pool(pool, "music", needle))
        for needle in ("hunters mark", "deutsch", "ziel", "musikbezogen"):
            self.assertTrue(matches_pool(pool, "music", needle, friendly=True))
            self.assertFalse(matches_pool(pool, "music", needle))
        self.assertEqual(pool.key, "MUSIC_HUNTERS_MARK")


if __name__ == "__main__":
    unittest.main()
