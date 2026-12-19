"""Joint update safety and rollback tests using synthetic offline packages."""
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from addon_manager import InstallError
from batch_addon_update import prepare_updates, install_updates, discard_updates
from github_staging import StagedAddon
from safe_github_install import preview_safe_install, install_safe
from wow_client_profiles import ClientProfile


class BatchUpdateTests(unittest.TestCase):
    names = ("JaegerRP", "HexerRP")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "_classic_era_"
        self.root.mkdir()
        (self.root / "WowClassic.exe").write_bytes(b"stub")
        (self.root / "WTF").mkdir()
        self.saved = self.root / "WTF" / "SavedVariables.lua"
        self.saved.write_bytes(b"personal settings")
        self.target = self.root / "Interface" / "AddOns"
        self.target.mkdir(parents=True)
        self.profile = ClientProfile(self.root, "classic_era", "11509", "manual")
        self.version = "1.0.0"
        for name in self.names:
            package = self.fake_stage(name, "development", Path(self.temp.name) / name)
            plan = preview_safe_install(name, package.directory, self.target, self.profile,
                                        upstream_hashes=package.file_hashes)
            install_safe(plan, self.profile)
            (self.target / name / "personal.txt").write_bytes(b"own data")
        self.version = "1.1.0"

    def fake_stage(self, name, channel, destination):
        destination.mkdir()
        (destination / (name + ".toc")).write_text(
            f"## Interface: 16001\n## Version: {self.version}\ncore.lua\n", encoding="utf-8")
        (destination / "core.lua").write_text(f"-- {self.version}\n", encoding="utf-8")
        hashes = tuple(sorted((path.name, sha256(path.read_bytes()).hexdigest())
                              for path in destination.iterdir()))
        return StagedAddon(name, channel, self.version, "16001", "a" * 40, 2,
                           "b" * 64, destination, hashes)

    def prepare(self, names=None):
        with patch("batch_addon_update.stage", side_effect=self.fake_stage):
            batch = prepare_updates(self.target, self.profile, "development",
                                    names if names is not None else self.names)
        self.addCleanup(discard_updates, batch)
        return batch

    def snapshot(self):
        return {p.relative_to(self.target): p.read_bytes()
                for name in self.names for p in (self.target / name).rglob("*") if p.is_file()}

    def test_preview_then_install_both(self):
        before = self.snapshot()
        batch = self.prepare()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(len(batch.ready), 2)
        progress = []
        backups = install_updates(batch, progress.append)
        self.assertEqual(len(backups), 2)
        for name, backup in zip(self.names, backups):
            self.assertEqual((backup / name / "core.lua").read_bytes(), before[Path(name, "core.lua")])
            self.assertIn("1.1.0", (self.target / name / (name + ".toc")).read_text())
            self.assertIn("11509", (self.target / name / (name + ".toc")).read_text())
            self.assertEqual((self.target / name / "personal.txt").read_bytes(), b"own data")
        self.assertEqual(self.saved.read_bytes(), b"personal settings")
        self.assertTrue(any("2/2" in message for message in progress))

    def test_conflict_skipped_whole_addon(self):
        changed = self.target / self.names[0] / "core.lua"
        changed.write_text("-- My text", encoding="utf-8")
        before = self.snapshot()
        batch = self.prepare()
        self.assertFalse(batch.entries[0].ready)
        self.assertIn("geschützte Dateien", batch.entries[0].reason)
        self.assertEqual(len(install_updates(batch)), 1)
        for path, content in before.items():
            if path.parts[0] == self.names[0]:
                self.assertEqual((self.target / path).read_bytes(), content)

    def test_locally_changed_toc_skipped(self):
        toc = self.target / self.names[0] / (self.names[0] + ".toc")
        toc.write_text(toc.read_text() + "# own comment\n", encoding="utf-8")
        batch = self.prepare()
        self.assertIn("TOC", batch.entries[0].reason)
        self.assertEqual(len(batch.ready), 1)

    def test_byte_only_toc_change_protected_even_for_repair(self):
        self.version = "1.0.0"
        folder = self.target / self.names[0]
        toc = folder / (self.names[0] + ".toc")
        toc.write_bytes(b"\xef\xbb\xbf" + toc.read_bytes())
        (folder / "core.lua").unlink()
        batch = self.prepare()
        self.assertIn("TOC", batch.entries[0].reason)
        self.assertFalse(batch.ready)

    def test_newer_local_never_downgraded(self):
        self.version = "0.9.0"
        before = self.snapshot()
        batch = self.prepare()
        self.assertTrue(all("Lokal neuer" in entry.reason for entry in batch.entries))
        with self.assertRaises(InstallError):
            install_updates(batch)
        self.assertEqual(before, self.snapshot())

    def test_same_version_no_changes(self):
        self.version = "1.0.0"
        batch = self.prepare()
        self.assertTrue(all("Keine Änderungen" in entry.reason for entry in batch.entries))

    def test_same_version_verified_repair(self):
        self.version = "1.0.0"
        (self.target / self.names[0] / "core.lua").unlink()
        batch = self.prepare()
        self.assertEqual(len(batch.ready), 1)
        install_updates(batch)
        self.assertTrue((self.target / self.names[0] / "core.lua").is_file())

    def test_stale_second_plan_prevents_any_install(self):
        batch = self.prepare()
        (self.target / self.names[1] / "personal.txt").write_bytes(b"new local data")
        before = self.snapshot()
        with self.assertRaises(InstallError):
            install_updates(batch)
        self.assertEqual(before, self.snapshot())

    def test_staging_change_prevents_any_install(self):
        batch = self.prepare()
        (batch.entries[1].package.directory / "core.lua").write_bytes(b"changed")
        before = self.snapshot()
        with self.assertRaises(InstallError):
            install_updates(batch)
        self.assertEqual(before, self.snapshot())

    def test_second_install_failure_restores_first(self):
        batch = self.prepare()
        before = self.snapshot()
        def apply(plan, profile):
            if plan.name == self.names[1]:
                raise OSError("test failure")
            return install_safe(plan, profile)
        with patch("batch_addon_update.install_safe", side_effect=apply):
            with self.assertRaisesRegex(InstallError, "zurückgenommen"):
                install_updates(batch)
        self.assertEqual(before, self.snapshot())

    def test_rollback_failure_report_has_backup_path(self):
        batch = self.prepare()
        def apply(plan, profile):
            if plan.name == self.names[1]:
                raise OSError("test failure")
            return install_safe(plan, profile)
        with patch("batch_addon_update.install_safe", side_effect=apply), \
                patch("batch_addon_update.rollback", side_effect=OSError("blocked")):
            with self.assertRaisesRegex(InstallError, r"unvollständig.*\.addon-backups"):
                install_updates(batch)

    def test_missing_and_duplicate_selection_rejected(self):
        for names in (("PaladinRP",), ("JaegerRP", "JaegerRP"), ("../evil",), ()):
            with self.subTest(names=names):
                with self.assertRaises(InstallError):
                    self.prepare(names)
        self.assertFalse((self.target / "PaladinRP").exists())


if __name__ == "__main__":
    unittest.main()
