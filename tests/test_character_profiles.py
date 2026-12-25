"""Offline and isolation tests for portable, per-character lore profiles."""
from dataclasses import replace
import json
import multiprocessing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from character_profiles import (
    CharacterProfile, CharacterStyle, FORMAT, MAX_BYTES, ProfileError,
    default_profile, load_profile, parse_profile, profile_path, read_profile_file,
    remove_profile, save_profile, serialize_profile, write_profile_file,
)
from character_texts import Character


def _concurrent_mutation(char, directory, snapshot, operation, started, checked, release, results):
    import character_profiles

    original = character_profiles._require_snapshot

    def checked_snapshot(path, expected):
        original(path, expected)
        checked.set()
        if release is not None and not release.wait(10):
            raise RuntimeError("Timed out waiting to release mutation")

    try:
        with patch("character_profiles._require_snapshot", side_effect=checked_snapshot):
            started.set()
            if operation == "save":
                save_profile(char, CharacterProfile(name="Updated"), snapshot, directory)
            else:
                remove_profile(char, snapshot, directory)
        results.put("ok")
    except ProfileError:
        results.put("stale")
    except Exception as exc:
        results.put(f"error: {exc!r}")


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.directory = self.root / "settings" / "character_profiles"
        self.char = Character(self.root / "client", "AccountA", "RealmA", "Alda")
        self.profile = CharacterProfile(
            name="Alda Feuerfarn", race="Himmelsgeborene", character_class="Druidin",
            gender="weiblich", specialization="Wiederherstellung",
            professions="Kräuterkunde, Alchemie", lore="Zeile eins.\nZweite Zeile: 🌿",
            personality="Nachdenklich", relationships="Freundin Mirja",
            companions="Eule", music="Instrumental", speech="Leise, freundlich",
            avoid="Keine Gewaltverherrlichung", style=CharacterStyle(0, 100, 25, 80, 5, 65),
        )

    def save(self, char=None, profile=None):
        char = char or self.char
        return save_profile(char, profile or self.profile, load_profile(char, self.directory),
                            self.directory)

    def test_roundtrip_preserves_all_fields_and_unicode(self):
        raw = serialize_profile(self.profile)
        self.assertEqual(parse_profile(raw), self.profile)
        data = json.loads(raw)
        self.assertEqual(data["format"], FORMAT)
        self.assertEqual(data["schema"], 1)
        self.assertEqual(parse_profile(b"\xef\xbb\xbf" + raw), self.profile)

    def test_default_only_infers_name(self):
        empty = default_profile(self.char)
        self.assertEqual(empty.name, self.char.name)
        self.assertEqual(empty.character_class, "")
        self.assertEqual(empty.race, "")
        self.assertEqual(empty.lore, "")
        self.assertEqual(empty.style, CharacterStyle())

    def test_loading_missing_never_creates_directory(self):
        snapshot = load_profile(self.char, self.directory)
        self.assertIsNone(snapshot.profile)
        self.assertIsNone(snapshot.raw)
        self.assertFalse(self.directory.exists())

    def test_identity_separates_same_names_and_ignores_addon(self):
        others = (replace(self.char, client_root=self.root / "client2"),
                  replace(self.char, account="AccountB"),
                  replace(self.char, realm="RealmB"),
                  replace(self.char, name="Aldana"))
        paths = {profile_path(c, self.directory) for c in (self.char, *others)}
        self.assertEqual(len(paths), 5)
        self.save()
        for i, char in enumerate(others):
            self.assertIsNone(load_profile(char, self.directory).profile)
            self.save(char, replace(self.profile, lore=f"Profile {i}"))
        self.assertEqual(load_profile(self.char, self.directory).profile, self.profile)
        self.assertEqual(len(list(self.directory.glob("*.json"))), 5)
        edited = replace(self.profile, name="RP-Name nach Änderung")
        self.save(profile=edited)
        self.assertEqual(load_profile(self.char, self.directory).profile, edited)
        self.assertEqual(len(list(self.directory.glob("*.json"))), 5)

    def test_portable_export_no_local_identity_or_credentials(self):
        path = self.root / "export.json"
        write_profile_file(path, self.profile)
        raw = path.read_bytes()
        for fragment in ("AccountA", "RealmA", str(self.root), "api_key", "OPENAI"):
            self.assertNotIn(fragment, raw.decode("utf-8"))
        self.assertEqual(read_profile_file(path), self.profile)
        other = replace(self.char, realm="AnotherRealm")
        self.save()
        self.save(other, read_profile_file(path))
        changed = replace(self.profile, lore="New lore")
        self.save(other, changed)
        self.assertEqual(load_profile(self.char, self.directory).profile, self.profile)
        with self.assertRaises(FileExistsError):
            write_profile_file(path, changed)
        self.assertEqual(path.read_bytes(), raw)

    def test_no_wow_file_changes_or_process_check(self):
        folder = self.char.saved_variables
        folder.mkdir(parents=True)
        a = folder / "RPChatMod.lua"
        b = folder / "DruidenRP.lua"
        a.write_bytes(b"RPChatMod_CharacterDB = { unrelated = 42 }")
        b.write_bytes(b"DruidenRP_CharacterDB = { personalTextsByLocale = {} }")
        before = {p: p.read_bytes() for p in self.char.client_root.rglob("*.lua")}
        with patch("character_text_edit.assert_wow_closed",
                   side_effect=AssertionError("Profile must not touch the WoW write gate")):
            saved = self.save()
            self.save(profile=replace(self.profile, lore="A new story"))
            remove_profile(self.char, load_profile(self.char, self.directory), self.directory)
        self.assertIsNone(load_profile(self.char, self.directory).profile)
        self.assertEqual(before, {p: p.read_bytes() for p in self.char.client_root.rglob("*.lua")})
        self.assertEqual(saved.profile, self.profile)

    def test_save_unchanged_does_not_replace_and_stale_editor_is_rejected(self):
        first = self.save()
        file = profile_path(self.char, self.directory)
        with patch("pathlib.Path.replace", side_effect=AssertionError("Unexpected write")):
            self.assertEqual(save_profile(self.char, self.profile, first, self.directory), first)
        other = save_profile(self.char, replace(self.profile, lore="Changed"), first, self.directory)
        with self.assertRaises(ProfileError):
            save_profile(self.char, self.profile, first, self.directory)
        with self.assertRaises(ProfileError):
            remove_profile(self.char, first, self.directory)
        self.assertEqual(file.read_bytes(), other.raw)

    def test_atomic_save_failure_keeps_original_and_cleans_temp(self):
        original = self.save()
        with patch("pathlib.Path.replace", side_effect=OSError("test")):
            with self.assertRaises(OSError):
                save_profile(self.char, replace(self.profile, lore="New"), original, self.directory)
        self.assertEqual(load_profile(self.char, self.directory), original)
        self.assertEqual(set(self.directory.iterdir()), {
            profile_path(self.char, self.directory),
            profile_path(self.char, self.directory).with_suffix(".lock"),
        })

    def test_concurrent_profile_mutations_reject_stale_snapshots(self):
        context = multiprocessing.get_context("spawn")
        for first_op, second_op, initially_saved in (
            ("save", "save", False), ("save", "save", True),
            ("save", "remove", True), ("remove", "save", True),
        ):
            with self.subTest(first=first_op, second=second_op, saved=initially_saved):
                directory = self.root / f"{first_op}-{second_op}-{initially_saved}"
                snapshot = load_profile(self.char, directory)
                if initially_saved:
                    snapshot = save_profile(self.char, self.profile, snapshot, directory)
                started1, started2 = context.Event(), context.Event()
                checked1, checked2, release = context.Event(), context.Event(), context.Event()
                results = context.Queue()
                first = context.Process(target=_concurrent_mutation, args=(
                    self.char, directory, snapshot, first_op, started1, checked1, release, results))
                second = context.Process(target=_concurrent_mutation, args=(
                    self.char, directory, snapshot, second_op, started2, checked2, None, results))
                try:
                    first.start()
                    self.assertTrue(checked1.wait(10))
                    second.start()
                    self.assertTrue(started2.wait(10))
                    self.assertFalse(checked2.wait(0.5))
                    release.set()
                    first.join(10)
                    second.join(10)
                    self.assertEqual(first.exitcode, 0)
                    self.assertEqual(second.exitcode, 0)
                    self.assertCountEqual([results.get(timeout=2), results.get(timeout=2)],
                                          ["ok", "stale"])
                    expected = CharacterProfile(name="Updated") if first_op == "save" else None
                    self.assertEqual(load_profile(self.char, directory).profile, expected)
                finally:
                    release.set()
                    for process in (first, second):
                        if process.pid is not None:
                            process.join(10)
                            if process.is_alive():
                                process.terminate()
                                process.join()
                    results.close()

    def test_linked_lock_file_is_rejected(self):
        self.directory.mkdir(parents=True)
        lock = profile_path(self.char, self.directory).with_suffix(".lock")
        target = self.root / "outside"
        try:
            lock.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Links unavailable on this system")
        with self.assertRaises(ProfileError):
            save_profile(self.char, self.profile, load_profile(self.char, self.directory),
                         self.directory)
        self.assertFalse(target.exists())

    def test_missing_and_corrupt_local_profile_are_not_equivalent(self):
        empty = load_profile(self.char, self.directory)
        file = profile_path(self.char, self.directory)
        file.parent.mkdir(parents=True)
        file.write_bytes(b"{broken")
        with self.assertRaises(ProfileError):
            load_profile(self.char, self.directory)
        with self.assertRaises(ProfileError):
            save_profile(self.char, self.profile, empty, self.directory)
        self.assertEqual(file.read_bytes(), b"{broken")

    def test_import_rejects_bad_schema_unknown_account_key_or_invalid_types(self):
        raw = serialize_profile(self.profile)
        def modified(change):
            obj = json.loads(raw)
            change(obj)
            return json.dumps(obj).encode()
        cases = [
            modified(lambda o: o.update(schema=True)),
            modified(lambda o: o.update(schema=2)),
            modified(lambda o: o.update(format="personal-text-bundle")),
            modified(lambda o: o.update(account="Injected")),
            modified(lambda o: o["profile"].update(path="C:/unexpected")),
            modified(lambda o: o["profile"].pop("lore")),
            modified(lambda o: o["profile"].update(lore=["Invalid"])),
            modified(lambda o: o["profile"].update(name="   ")),
            modified(lambda o: o["profile"].update(name="a\nb")),
            modified(lambda o: o["profile"].update(lore="a\x00b")),
            modified(lambda o: o["profile"].update(lore="\ud800")),
            modified(lambda o: o["profile"].update(lore="a"*8001)),
            modified(lambda o: o["profile"]["style"].update(humor=True)),
            modified(lambda o: o["profile"]["style"].update(humor=101)),
            modified(lambda o: o["profile"]["style"].update(humor=-1)),
            modified(lambda o: o["profile"]["style"].update(humor=10.5)),
            modified(lambda o: o["profile"]["style"].pop("irony")),
            raw.replace(b'"schema": 1', b'"schema": 1, "schema": 1'),
            raw.replace(b'"schema": 1', b'"schema": ' + b"9"*5000),
            b"["*5000 + b"]"*5000, b"\xff", b" "* (MAX_BYTES+1),
        ]
        for case in cases:
            with self.subTest(case=case[:100]):
                with self.assertRaises(ProfileError):
                    parse_profile(case)

    def test_local_import_size_and_extension_guards(self):
        big = self.root / "big.json"
        big.write_bytes(b"x" * (MAX_BYTES + 1))
        with self.assertRaises(ProfileError):
            read_profile_file(big)
        path = self.root / "bad.lua"
        path.write_bytes(serialize_profile(self.profile))
        with self.assertRaises(ProfileError):
            read_profile_file(path)
        with self.assertRaises(ProfileError):
            write_profile_file(self.root / "out.lua", self.profile)

    def test_linked_files_and_directories_rejected(self):
        target = self.root / "target.json"
        target.write_bytes(serialize_profile(self.profile))
        path = profile_path(self.char, self.directory)
        path.parent.mkdir(parents=True)
        try:
            path.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Links unavailable on this system")
        real = target.read_bytes()
        with self.assertRaises(ProfileError):
            load_profile(self.char, self.directory)
        with self.assertRaises(ProfileError):
            read_profile_file(path)
        self.assertEqual(target.read_bytes(), real)
        linked_dir = self.root / "linked"
        linked_dir.symlink_to(self.directory, target_is_directory=True)
        with self.assertRaises(ProfileError):
            load_profile(self.char, linked_dir / "missing")
        self.assertFalse((self.directory / "missing").exists())

    def test_directory_conflict_does_not_overwrite(self):
        self.directory.parent.mkdir(parents=True)
        self.directory.write_text("not a folder", encoding="utf-8")
        with self.assertRaises(ProfileError):
            load_profile(self.char, self.directory)
        self.assertEqual(self.directory.read_text(), "not a folder")


if __name__ == "__main__":
    unittest.main()
