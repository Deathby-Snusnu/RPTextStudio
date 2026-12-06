"""Offline regression tests for additive GitHub installation and backup."""
import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from safe_github_install import BASELINE, inspect_integrity, preview_safe_install, install_safe
from addon_manager import InstallError, rollback
from wow_client_profiles import ClientProfile


class SafeGitHubInstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "_classic_era_"
        self.root.mkdir()
        (self.root / "WowClassic.exe").write_bytes(b"stub")
        (self.root / "WTF").mkdir()
        self.target = self.root / "Interface" / "AddOns"
        self.target.mkdir(parents=True)
        self.profile = ClientProfile(self.root, "classic_era", "11509", "manual")
        self.source = Path(self.tmp.name) / "Staging"
        self.source.mkdir()
        (self.source / "JaegerRP.toc").write_text("## Interface: 16001\n## Version: 0.5.0\nCore.lua\n", encoding="utf8")
        (self.source / "Core.lua").write_text("NEW ENGINE", encoding="utf8")

    def upstream_hashes(self):
        return tuple(sorted(
            (path.relative_to(self.source).as_posix(), sha256(path.read_bytes()).hexdigest())
            for path in self.source.rglob("*") if path.is_file()
        ))

    def test_existing_local_text_and_code_protected_with_new_file_added(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "JaegerRP.toc").write_text("## Interface: 16001\n## Version: 0.4.0\n", encoding="utf8")
        (existing / "Core.lua").write_text("LOCAL CODE", encoding="utf8")
        (existing / "MyCustom.lua").write_text("OWN WORDS", encoding="utf8")
        (self.source / "NewFeature.lua").write_text("NEW", encoding="utf8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertIn("Core.lua", plan.protected)
        self.assertIn("NewFeature.lua", plan.new_files)
        with self.assertRaises(InstallError):
            install_safe(plan, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "LOCAL CODE")
        self.assertFalse((existing / "NewFeature.lua").exists())
        self.assertIn("0.4.0", (existing / "JaegerRP.toc").read_text())
        approved = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                        approved_overwrites=("Core.lua",))
        backup = install_safe(approved, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "NEW ENGINE")
        self.assertEqual((existing / "MyCustom.lua").read_text(), "OWN WORDS")
        self.assertTrue((existing / "NewFeature.lua").exists())
        rollback(self.target, backup)
        self.assertFalse((existing / "NewFeature.lua").exists())
        self.assertEqual((existing / "Core.lua").read_text(), "LOCAL CODE")
        self.assertIn("0.4.0", (existing / "JaegerRP.toc").read_text())

    def test_incomplete_runtime_update_is_explicit_in_plan_and_backup(self):
        """Never report a fully upgraded runtime if a TOC-listed Lua file stays local."""
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: 0.4.0\nCore.lua\n", encoding="utf-8"
        )
        (existing / "Core.lua").write_text("USER MODIFIED ENGINE", encoding="utf-8")
        (existing / "MyCustom.lua").write_text("UNTOUCHED PERSONAL WORDS", encoding="utf-8")
        (self.source / "music").mkdir()
        (self.source / "music" / "MusicRP.lua").write_text("-- new music", encoding="utf-8")
        (self.source / "JaegerRP.toc").write_text(
            "## Interface: 16001\n## Version: 0.5.0\nCore.lua\nmusic\\MusicRP.lua\n",
            encoding="utf-8",
        )
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual(plan.pending_runtime_updates, ("Core.lua",))
        self.assertIn("music/MusicRP.lua", plan.new_files)
        with self.assertRaisesRegex(InstallError, "erforderliche Dateien"):
            install_safe(plan, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "USER MODIFIED ENGINE")
        self.assertEqual((existing / "MyCustom.lua").read_text(), "UNTOUCHED PERSONAL WORDS")
        self.assertFalse((existing / "music").exists())
        self.assertIn("0.4.0", (existing / "JaegerRP.toc").read_text())
        self.assertFalse((self.target / ".addon-backups").exists())

    def test_nested_runtime_case_variants_are_reported_and_protected(self):
        """TOC backslashes and Windows casing must not hide a stale runtime file."""
        existing = self.target / "JaegerRP"
        (existing / "Music").mkdir(parents=True)
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: 0.4.0\nMusic\\MusicRP.lua\n",
            encoding="utf-8",
        )
        (existing / "Music" / "MusicRP.lua").write_text(
            "MY CUSTOM SONG POOL", encoding="utf-8"
        )
        (self.source / "music").mkdir()
        (self.source / "music" / "MusicRP.lua").write_text(
            "NEW MUSIC ENGINE", encoding="utf-8"
        )
        (self.source / "JaegerRP.toc").write_text(
            "## Interface: 16001\n## Version: 0.5.0\nmusic\\MusicRP.lua\n",
            encoding="utf-8",
        )

        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertIn("music/MusicRP.lua", plan.protected)
        self.assertEqual(plan.pending_runtime_updates, ("music/MusicRP.lua",))
        with self.assertRaises(InstallError):
            install_safe(plan, self.profile)
        self.assertEqual((existing / "Music" / "MusicRP.lua").read_text(), "MY CUSTOM SONG POOL")

        approved = preview_safe_install(
            "JaegerRP", self.source, self.target, self.profile,
            approved_overwrites=("music/MusicRP.lua",),
        )
        self.assertEqual(approved.pending_runtime_updates, ())
        backup = install_safe(approved, self.profile)
        self.assertEqual((existing / "Music" / "MusicRP.lua").read_text(), "NEW MUSIC ENGINE")
        rollback(self.target, backup)
        self.assertEqual((existing / "Music" / "MusicRP.lua").read_text(), "MY CUSTOM SONG POOL")

    def test_approved_runtime_replacement_clears_incomplete_flag(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: 0.4.0\nCore.lua\n", encoding="utf-8"
        )
        (existing / "Core.lua").write_text("LOCAL CODE", encoding="utf-8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                    approved_overwrites=("Core.lua",))
        self.assertEqual(plan.pending_runtime_updates, ())
        backup = install_safe(plan, self.profile)
        manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["runtime_update_complete"])
        self.assertEqual(manifest["pending_runtime_updates"], [])
        self.assertEqual((existing / "Core.lua").read_text(), "NEW ENGINE")

    def test_protected_unreferenced_custom_file_is_not_runtime_pending(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: 0.4.0\nCore.lua\n", encoding="utf-8"
        )
        (existing / "Core.lua").write_text("NEW ENGINE", encoding="utf-8")
        (existing / "Custom.lua").write_text("MY TEXT", encoding="utf-8")
        (self.source / "Custom.lua").write_text("UPSTREAM DEFAULT", encoding="utf-8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertIn("Custom.lua", plan.protected)
        self.assertEqual(plan.pending_runtime_updates, ())

    def test_explicitly_approved_replacement_creates_backup_and_rolls_back(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        old_toc = "## Interface: 11509\n## Version: local\nCore.lua\n"
        (existing / "JaegerRP.toc").write_text(old_toc, encoding="utf8")
        (existing / "Core.lua").write_text("LOCAL CHANGES", encoding="utf8")
        (existing / "Personal.lua").write_text("KEEP PERSONAL TEXT", encoding="utf8")

        guarded = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual(guarded.protected, ("Core.lua",))
        self.assertFalse(guarded.new_files)
        self.assertTrue(guarded.toc_changed)
        # TOC metadata can be updated without overriding protected Lua files.
        self.assertFalse(guarded.approved_overwrites)
        self.assertEqual((existing / "Core.lua").read_text(), "LOCAL CHANGES")

        approved = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                        approved_overwrites=("Core.lua",))
        self.assertEqual(approved.approved_overwrites, ("Core.lua",))
        backup = install_safe(approved, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "NEW ENGINE")
        self.assertEqual((existing / "Personal.lua").read_text(), "KEEP PERSONAL TEXT")
        self.assertEqual(
            (existing / "JaegerRP.toc").read_text(),
            "## Interface: 11509\n## Version: 0.5.0\nCore.lua\n",
        )
        self.assertEqual((backup / "JaegerRP" / "Core.lua").read_text(), "LOCAL CHANGES")
        self.assertEqual((backup / "JaegerRP" / "JaegerRP.toc").read_text(), old_toc)
        rollback(self.target, backup)
        self.assertEqual((existing / "Core.lua").read_text(), "LOCAL CHANGES")
        self.assertEqual((existing / "Personal.lua").read_text(), "KEEP PERSONAL TEXT")

    def test_approval_restricted_to_changed_existing_non_toc_files(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: local\n", encoding="utf8"
        )
        (existing / "Core.lua").write_text("LOCAL", encoding="utf8")
        (existing / "JaegerRP_Classic.TOC").write_text("local metadata", encoding="utf8")
        (self.source / "JaegerRP_Classic.TOC").write_text("upstream metadata", encoding="utf8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual(plan.protected, ("Core.lua",))
        for forbidden in (
            ("JaegerRP.toc",),
            ("JaegerRP_Classic.TOC",),
            ("missing.lua",),
            ("Core.lua", "Core.lua"),
        ):
            with self.subTest(forbidden=forbidden):
                with self.assertRaises(Exception):
                    preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                         approved_overwrites=forbidden)

    def test_approved_replacement_refuses_modified_local_file(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: local\n", encoding="utf8"
        )
        core = existing / "Core.lua"
        core.write_text("MY FIRST EDIT", encoding="utf8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                    approved_overwrites=("Core.lua",))
        core.write_text("MY SECOND EDIT", encoding="utf8")
        with self.assertRaises(Exception):
            install_safe(plan, self.profile)
        self.assertEqual(core.read_text(), "MY SECOND EDIT")

    def test_approved_replacement_keeps_existing_filename_spelling(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "jaegerRP.TOC").write_text(
            "## Interface: 11509\n## Version: local\n", encoding="utf8"
        )
        (existing / "core.lua").write_text("LOCAL", encoding="utf8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                    approved_overwrites=("Core.lua",))
        install_safe(plan, self.profile)
        self.assertEqual((existing / "core.lua").read_text(), "NEW ENGINE")
        self.assertEqual({p.name for p in existing.iterdir()}, {"core.lua", "jaegerRP.TOC", BASELINE})

    def test_case_only_collisions_preserve_existing_files_and_toc_bytes(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "core.lua").write_bytes(b"LOCAL CODE")
        toc_bytes = b"\xef\xbb\xbf## Interface: 16001\r\n## Version: local\nKeep\r\n"
        (existing / "jaegerRP.TOC").write_bytes(toc_bytes)

        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertNotIn("Core.lua", plan.new_files)
        self.assertNotIn("JaegerRP.toc", plan.new_files)
        self.assertIn("Core.lua", plan.protected)
        self.assertTrue(plan.toc_changed)

        with self.assertRaises(InstallError):
            install_safe(plan, self.profile)
        self.assertEqual((existing / "jaegerRP.TOC").read_bytes(), toc_bytes)
        approved = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                        approved_overwrites=("Core.lua",))
        install_safe(approved, self.profile)
        self.assertEqual((existing / "core.lua").read_bytes(), b"NEW ENGINE")
        self.assertEqual({path.name for path in existing.iterdir()}, {"core.lua", "jaegerRP.TOC", BASELINE})
        # Keep upstream line endings (LF on Linux, CRLF on Windows).
        self.assertEqual(
            (existing / "jaegerRP.TOC").read_bytes(),
            (self.source / "JaegerRP.toc").read_bytes().replace(
                b"## Interface: 16001", b"## Interface: 11509", 1
            ),
        )

    def test_toc_only_update_enables_existing_emote_volumes(self):
        """Regression: 0.4.1 -> 0.6.1 with all new Lua files already present."""
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "Core.lua").write_text("NEW ENGINE", encoding="utf8")
        (existing / "Personal.lua").write_text("OWN ROLEPLAY TEXT", encoding="utf8")
        old_toc = "## Interface: 11509\n## Version: 0.4.1\nCore.lua\n"
        (existing / "JaegerRP.toc").write_text(old_toc, encoding="utf8")
        volumes = [f"locales/deDE/SpokenEmotes{i:02d}.lua" for i in range(1, 6)]
        for rel in volumes:
            for base in (self.source, existing):
                path = base / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("-- unchanged spoken emotes", encoding="utf8")
        upstream_toc = ("## Interface: 16001\n## Version: 0.6.1\nCore.lua\n"
                        + "".join(rel.replace("/", "\\") + "\n" for rel in volumes))
        (self.source / "JaegerRP.toc").write_text(upstream_toc, encoding="utf8")

        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual(plan.new_files, ())
        self.assertEqual(plan.protected, ())
        self.assertTrue(plan.toc_changed)

        backup = install_safe(plan, self.profile)
        installed_toc = (existing / "JaegerRP.toc").read_text(encoding="utf8")
        self.assertIn("## Interface: 11509", installed_toc)
        self.assertIn("## Version: 0.6.1", installed_toc)
        for rel in volumes:
            self.assertIn(rel.replace("/", "\\"), installed_toc)
            self.assertTrue((existing / rel).is_file())
        self.assertEqual((existing / "Personal.lua").read_text(), "OWN ROLEPLAY TEXT")
        self.assertEqual((backup / "JaegerRP" / "JaegerRP.toc").read_text(), old_toc)
        rollback(self.target, backup)
        self.assertEqual((existing / "JaegerRP.toc").read_text(), old_toc)
        self.assertEqual((existing / "Personal.lua").read_text(), "OWN ROLEPLAY TEXT")

    def test_identical_upstream_toc_after_interface_adaptation_is_noop(self):
        """Client-specific Interface alone must not trigger repeated updates."""
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "Core.lua").write_text("NEW ENGINE", encoding="utf8")
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: 0.5.0\nCore.lua\n",
            encoding="utf8",
        )
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual(plan.new_files, ())
        self.assertEqual(plan.protected, ())
        self.assertFalse(plan.toc_changed)
        with self.assertRaises(Exception):
            install_safe(plan, self.profile)

    def test_new_addon_preview_reports_toc_adaptation_and_creates_target(self):
        self.target.rmdir()
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertTrue(plan.toc_changed)

        install_safe(plan, self.profile)
        self.assertIn("## Interface: 11509", (self.target / "JaegerRP" / "JaegerRP.toc").read_text())

    def test_failed_prepared_directory_rename_restores_original_bytes(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        original = {
            "JaegerRP.toc": b"## Interface: 16001\n## Version: local\n",
            "Core.lua": b"LOCAL CODE",
            "custom.txt": b"PERSONAL DATA",
        }
        for rel, content in original.items():
            (existing / rel).write_bytes(content)
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                    approved_overwrites=("Core.lua",))
        rename = Path.rename

        def fail_ready(path, destination):
            if path == existing and destination.parent.parent.name == ".addon-backups":
                manifest = destination.parent / "manifest.json"
                self.assertTrue(manifest.is_file())
                self.assertEqual(json.loads(manifest.read_text())["status"], "installing")
            if path.parent.name.startswith(".rpstudio-safe-") and path.name == "JaegerRP":
                raise OSError("injected prepared-directory rename failure")
            return rename(path, destination)

        with patch.object(Path, "rename", fail_ready):
            with self.assertRaises(OSError):
                install_safe(plan, self.profile)
        self.assertEqual({p.name: p.read_bytes() for p in existing.iterdir()}, original)

    def test_manifest_write_failure_leaves_original_bytes_untouched(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        original = {
            "JaegerRP.toc": b"## Interface: 16001\n## Version: local\n",
            "Core.lua": b"LOCAL CODE",
            "custom.txt": b"PERSONAL DATA",
        }
        for rel, content in original.items():
            (existing / rel).write_bytes(content)
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                    approved_overwrites=("Core.lua",))
        write_text = Path.write_text
        writes = 0

        def fail_manifest(path, *args, **kwargs):
            nonlocal writes
            if path.name == ".manifest.json.tmp":
                writes += 1
                if writes == 2:
                    raise OSError("injected final manifest write failure")
            return write_text(path, *args, **kwargs)

        with patch.object(Path, "write_text", fail_manifest):
            with self.assertRaises(OSError):
                install_safe(plan, self.profile)
        self.assertEqual({p.name: p.read_bytes() for p in existing.iterdir()}, original)

    def test_rollback_recovers_original_after_interrupted_directory_swap(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "Core.lua").write_bytes(b"ORIGINAL")
        backup = self.target / ".addon-backups" / "interrupted"
        backup.mkdir(parents=True)
        (backup / "manifest.json").write_text(json.dumps({
            "names": ["JaegerRP"],
            "previously_installed": ["JaegerRP"],
            "status": "installing",
        }), encoding="utf-8")
        existing.rename(backup / "JaegerRP")

        rollback(self.target, backup)

        self.assertEqual((existing / "Core.lua").read_bytes(), b"ORIGINAL")

    def test_refuses_changed_source_after_preview(self):
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        (self.source / "Core.lua").write_text("TAMPERED", encoding="utf8")
        with self.assertRaises(Exception):
            install_safe(plan, self.profile)
        self.assertFalse((self.target / "JaegerRP").exists())


    def test_original_baseline_updates_unchanged_files_and_rollback_restores_reference(self):
        existing = self.target / "JaegerRP"
        self.source.joinpath("Texts.lua").write_text("original words", encoding="utf-8")
        self.source.joinpath("JaegerRP.toc").write_text(
            "## Interface: 16001\n## Version: 0.5.0\nCore.lua\nTexts.lua\n", encoding="utf-8")
        install_safe(preview_safe_install(
            "JaegerRP", self.source, self.target, self.profile,
            upstream_hashes=self.upstream_hashes(),
        ), self.profile)
        reference = (existing / BASELINE).read_bytes()
        (existing / "Texts.lua").write_text("my own words", encoding="utf-8")
        self.source.joinpath("Core.lua").write_text("NEWER ENGINE", encoding="utf-8")
        self.source.joinpath("Texts.lua").write_text("new upstream words", encoding="utf-8")
        plan = preview_safe_install(
            "JaegerRP", self.source, self.target, self.profile,
            upstream_hashes=self.upstream_hashes(),
        )
        self.assertEqual(plan.original_overwrites, ("Core.lua",))
        self.assertEqual(plan.protected, ("Texts.lua",))
        self.assertEqual(plan.pending_runtime_updates, ("Texts.lua",))
        with self.assertRaises(InstallError):
            install_safe(plan, self.profile)
        self.assertEqual((existing / BASELINE).read_bytes(), reference)
        self.assertIn("lokal geändert", inspect_integrity(existing, "JaegerRP"))
        approved = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                        approved_overwrites=("Texts.lua",),
                                        upstream_hashes=self.upstream_hashes())
        self.assertFalse(approved.toc_changed)  # same-version repair
        backup = install_safe(approved, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "NEWER ENGINE")
        self.assertEqual((existing / "Texts.lua").read_text(), "new upstream words")
        self.assertEqual((backup / "JaegerRP" / "Texts.lua").read_text(), "my own words")
        self.assertIn("stimmen überein", inspect_integrity(existing, "JaegerRP"))
        rollback(self.target, backup)
        self.assertEqual((existing / BASELINE).read_bytes(), reference)
        self.assertEqual((existing / "Core.lua").read_text(), "NEW ENGINE")
        self.assertEqual((existing / "Texts.lua").read_text(), "my own words")

    def test_same_version_legacy_repair_and_missing_file(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "JaegerRP.toc").write_text(
            "## Interface: 11509\n## Version: 0.5.0\nCore.lua\n", encoding="utf-8")
        self.assertIn("Reparatur nötig", inspect_integrity(existing, "JaegerRP"))
        (existing / "Core.lua").write_text("STALE", encoding="utf-8")
        self.assertIn("keine Referenz", inspect_integrity(existing, "JaegerRP"))
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertFalse(plan.toc_changed)
        self.assertEqual(plan.original_overwrites, ())
        with self.assertRaises(InstallError):
            install_safe(plan, self.profile)
        approved = preview_safe_install("JaegerRP", self.source, self.target, self.profile,
                                        approved_overwrites=("Core.lua",))
        install_safe(approved, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "NEW ENGINE")
        self.assertTrue((existing / BASELINE).exists())

    def test_followup_original_only_update_needs_no_individual_approval(self):
        existing = self.target / "JaegerRP"
        install_safe(preview_safe_install(
            "JaegerRP", self.source, self.target, self.profile,
            upstream_hashes=self.upstream_hashes(),
        ), self.profile)
        (existing / "Personal.lua").write_text("private", encoding="utf-8")
        (self.source / "Core.lua").write_text("new verified core", encoding="utf-8")
        (self.source / "Feature.lua").write_text("new feature", encoding="utf-8")
        (self.source / "JaegerRP.toc").write_text(
            "## Interface: 16001\n## Version: 0.6.0\nCore.lua\nFeature.lua\n", encoding="utf-8")
        plan = preview_safe_install(
            "JaegerRP", self.source, self.target, self.profile,
            upstream_hashes=self.upstream_hashes(),
        )
        self.assertEqual(plan.original_overwrites, ("Core.lua",))
        self.assertEqual(plan.protected, ())
        self.assertEqual(plan.pending_runtime_updates, ())
        backup = install_safe(plan, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "new verified core")
        self.assertTrue((existing / "Feature.lua").is_file())
        self.assertEqual((existing / "Personal.lua").read_text(), "private")
        self.assertTrue(json.loads((backup / "manifest.json").read_text())["runtime_update_complete"])
        self.assertIn("stimmen überein", inspect_integrity(existing, "JaegerRP"))

    def test_edited_staged_text_is_not_certified_as_upstream_original(self):
        existing = self.target / "JaegerRP"
        self.source.joinpath("Texts.lua").write_text("original words", encoding="utf-8")
        self.source.joinpath("JaegerRP.toc").write_text(
            "## Interface: 16001\n## Version: 0.5.0\nCore.lua\nTexts.lua\n", encoding="utf-8")
        install_safe(preview_safe_install(
            "JaegerRP", self.source, self.target, self.profile,
            upstream_hashes=self.upstream_hashes(),
        ), self.profile)

        (existing / "Texts.lua").write_text("local words", encoding="utf-8")
        self.source.joinpath("Core.lua").write_text("NEWER ENGINE", encoding="utf-8")
        self.source.joinpath("Texts.lua").write_text("upstream words", encoding="utf-8")
        archive_hashes = self.upstream_hashes()
        self.source.joinpath("Texts.lua").write_text("merged local and upstream words", encoding="utf-8")
        plan = preview_safe_install(
            "JaegerRP", self.source, self.target, self.profile,
            upstream_hashes=archive_hashes,
        )

        self.assertEqual(plan.original_overwrites, ("Core.lua",))
        self.assertEqual(plan.protected, ("Texts.lua",))
        self.assertEqual(plan.pending_runtime_updates, ("Texts.lua",))
        with self.assertRaises(InstallError):
            install_safe(plan, self.profile)

    def test_bad_baseline_and_missing_staged_dependency_fail_closed(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "Core.lua").write_text("LOCAL", encoding="utf-8")
        (existing / BASELINE).write_text('{"schema": 1, "addon": "WrongAddon", "files": {}}', encoding="utf-8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual(plan.original_overwrites, ())
        self.assertEqual(plan.pending_runtime_updates, ("Core.lua",))
        (self.source / "Core.lua").unlink()
        with self.assertRaisesRegex(InstallError, "fehlende Paketdateien"):
            preview_safe_install("JaegerRP", self.source, self.target, self.profile)

    def test_xml_includes_require_conservative_review(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "Core.lua").write_text("old", encoding="utf-8")
        (self.source / "Load.xml").write_text('<Ui><Script file="Core.lua"/></Ui>', encoding="utf-8")
        (self.source / "JaegerRP.toc").write_text(
            "## Interface: 16001\n## Version: 0.5.0\nLoad.xml\n", encoding="utf-8")
        plan = preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual(plan.pending_runtime_updates, ("Core.lua",))
        with self.assertRaises(InstallError):
            install_safe(plan, self.profile)

    def test_xml_missing_script_is_not_satisfied_by_installed_file(self):
        existing = self.target / "JaegerRP"
        existing.mkdir()
        (existing / "Core.lua").write_text("old", encoding="utf-8")
        (self.source / "Core.lua").unlink()
        (self.source / "Load.xml").write_text('<Ui><Script file="Core.lua"/></Ui>', encoding="utf-8")
        (self.source / "JaegerRP.toc").write_text(
            "## Interface: 16001\nLoad.xml\n", encoding="utf-8")
        with self.assertRaisesRegex(InstallError, "XML verweist auf fehlende Paketdateien: core.lua"):
            preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        self.assertEqual((existing / "Core.lua").read_text(), "old")

    def test_nested_xml_dependencies_and_cycles(self):
        (self.source / "Sub").mkdir()
        (self.source / "JaegerRP.toc").write_text(
            "## Interface: 16001\nLoad.xml\n", encoding="utf-8")
        (self.source / "Load.xml").write_text(
            '<Ui xmlns="http://www.blizzard.com/wow/ui/"><Include file="sub\\nested.xml"/></Ui>',
            encoding="utf-8")
        (self.source / "Sub" / "Nested.xml").write_text(
            '<Ui><Include file="../Load.xml"/><Script file="../CORE.lua"/></Ui>', encoding="utf-8")
        preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        (self.source / "Core.lua").unlink()
        with self.assertRaisesRegex(InstallError, "fehlende Paketdateien: core.lua"):
            preview_safe_install("JaegerRP", self.source, self.target, self.profile)
        (self.source / "Sub" / "Nested.xml").unlink()
        with self.assertRaisesRegex(InstallError, "fehlende Paketdateien: sub/nested.xml"):
            preview_safe_install("JaegerRP", self.source, self.target, self.profile)

    def test_xml_invalid_or_unsafe_dependencies_are_rejected(self):
        (self.source / "JaegerRP.toc").write_text(
            "## Interface: 16001\nLoad.xml\n", encoding="utf-8")
        for xml in ('<Ui><Script file="../Core.lua"/></Ui>',
                    '<Ui><Include file="C:\\Core.lua"/></Ui>',
                    '<Ui><Include file=""/></Ui>',
                    '<Ui><Include file="missing.xml"></Ui>',
                    '<!DOCTYPE Ui [<!ENTITY x "Core.lua">]><Ui><Script file="&x;"/></Ui>'):
            with self.subTest(xml=xml):
                (self.source / "Load.xml").write_text(xml, encoding="utf-8")
                with self.assertRaises(InstallError):
                    preview_safe_install("JaegerRP", self.source, self.target, self.profile)


if __name__ == "__main__":
    unittest.main()
