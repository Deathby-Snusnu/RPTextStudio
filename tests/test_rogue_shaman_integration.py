"""Offline contracts for the two new standalone class addons."""
import base64
import tempfile
import unittest
import zipfile
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from addon_catalog import load_catalog
from addon_manager import known_addons, InstallError, rollback
from addon_registry import discover
from batch_addon_install import missing_names
from github_staging import _resolve, _validate_zip
from github_updates import check_addon
from lua_text import parse_pools, update_file
from safe_github_install import preview_safe_install, install_safe, inspect_integrity
from spell_manager import candidate_keys, discover_commands, make_macro
from user_addon_manager import inspect_installed
from wow_client_profiles import ClientProfile, compatibility

CASES = (
    ("SchurkenRP", "ROGUE", "/srp", "SINISTER_STRIKE", "Finsterer Stoß", "SAFE_FALL"),
    ("SchamanenRP", "SHAMAN", "/shrp", "LIGHTNING_BOLT", "Blitzschlag", "REINCARNATION"),
)
TOC = "## Interface: 16001\n## Version: 0.1.0\ncore\\Commands.lua\nlocales\\deDE\\Texts.lua\nlocales\\enUS\\Texts.lua\nlocales\\frFR\\Texts.lua\nmusic\\MusicRP.lua\n"

def package(folder, name, slash, key, manual):
    folder.mkdir(parents=True)
    (folder / (name + ".toc")).write_text(TOC, encoding="utf-8")
    (folder / "core").mkdir()
    (folder / "core/Commands.lua").write_text(
        f'SLASH_{name.upper()}1 = "{slash}"\nSlashCmdList["{name.upper()}"] = function(msg) end\n',
        encoding="utf-8")
    for lang in ("deDE", "enUS", "frFR"):
        file = folder / "locales" / lang / "Texts.lua"
        file.parent.mkdir(parents=True)
        file.write_text(
            f'addon.localeData.{lang}.texts = {{ {key} = {{ name = "Spell", gruppe = {{"Text"}}, ziel = {{"Text, %s"}} }}, {manual} = {{ gruppe = {{"Manual"}} }} }}\n',
            encoding="utf-8")
    (folder / "music").mkdir()
    (folder / "music/MusicRP.lua").write_text("-- original music text\n", encoding="utf-8")

def hashes(folder):
    return tuple(sorted((p.relative_to(folder).as_posix(), sha256(p.read_bytes()).hexdigest())
                        for p in folder.rglob("*") if p.is_file()))

class RogueShamanIntegration(unittest.TestCase):
    def test_trusted_catalog_and_user_discovery(self):
        catalog = {e.id: e for e in load_catalog()}
        self.assertEqual(len(catalog), 11)
        self.assertEqual({c for e in catalog.values() for c in e.classes},
                         {"DRUID", "WARLOCK", "HUNTER", "PALADIN", "MAGE", "WARRIOR", "PRIEST", "ROGUE", "SHAMAN"})
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Interface/AddOns"
            target.mkdir(parents=True)
            with patch("user_addon_manager.inspect_client", return_value=object()):
                rows = {r.name: r for r in inspect_installed(target)}
            for name, klass, *_ in CASES:
                self.assertEqual(catalog[name].repository, "Deathby-Snusnu/" + name)
                self.assertEqual(catalog[name].classes, (klass,))
                self.assertEqual(catalog[name].supported_clients, ())
                self.assertIn(name, known_addons())
                self.assertIn(name, missing_names(target))
                self.assertEqual(rows[name].state, "Nicht installiert")
                self.assertEqual(compatibility(name, ClientProfile(target, "forever", "16001", "manual")),
                                 "Nicht als kompatibel bestätigt")

    def test_project_editor_and_macros(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {}
            for name, _, slash, key, spell, manual in CASES:
                folder = root / name
                package(folder, name, slash, key, manual)
                for lang in ("deDE", "enUS", "frFR"):
                    path = folder / "locales" / lang / "Texts.lua"
                    pool = ("localeData", lang, "texts", key, "ziel")
                    update_file(path, {pool: ["New %s"]})
                    files[path] = parse_pools(path.read_text(encoding="utf-8"))
                    self.assertEqual(files[path][pool].entries, ["New %s"])
            self.assertEqual(set(discover(root)), {c[0] for c in CASES})
            commands = discover_commands(root, files)
            self.assertEqual(commands, {c[0]: c[2] for c in CASES})
            for name, _, slash, key, spell, manual in CASES:
                keys = candidate_keys(files, name)
                self.assertIn(key, keys)
                self.assertEqual(make_macro(name, spell, key, keys, commands=commands),
                                 f"#showtooltip {spell}\n/cast {spell}\n{slash} {key.lower()}")
                self.assertEqual(make_macro(name, spell, key, keys),
                                 f"#showtooltip {spell}\n/cast {spell}\n{slash} {key.lower()}")
                with self.assertRaisesRegex(ValueError, f"RP-Schlüssel {manual}: .*Nur RP-Befehl verwenden"):
                    make_macro(name, spell, manual, keys, commands=commands)

    def test_manual_only_keys_and_injection(self):
        for name, keys in {
            "SchurkenRP": ("DETECT_TRAPS", "SAFE_FALL", "POISED", "PICK_LOCK", "CRIPPLING_POISON",
                          "DEADLY_POISON", "INSTANT_POISON", "MIND_NUMBING_POISON", "WOUND_POISON", "BLINDING_POWDER"),
            "SchamanenRP": ("REINCARNATION", "TOTEMIC_CALL"),
        }.items():
            for key in keys:
                with self.subTest(addon=name, key=key), self.assertRaisesRegex(ValueError, f"RP-Schlüssel {key}: .*Nur RP-Befehl verwenden"):
                    make_macro(name, "Spell", key, [key])
        with self.assertRaises(ValueError):
            make_macro("SchurkenRP", "Spell\n/yell injected", "SINISTER_STRIKE", ["SINISTER_STRIKE"])

    def test_development_version_and_archive_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "Interface/AddOns"
            target.mkdir(parents=True)
            for name, _, slash, key, spell, manual in CASES:
                folder = root / name
                package(folder, name, slash, key, manual)
                with patch("github_staging._api", side_effect=[{"default_branch": "main"}, {"sha": "a" * 40}]) as api:
                    self.assertEqual(_resolve(name, "development"), ("a" * 40, ""))
                    self.assertEqual(api.call_args_list[0].args[0], f"/repos/Deathby-Snusnu/{name}")
                with patch("github_updates._api", side_effect=[{"default_branch": "main"}, {
                    "encoding": "base64", "content": base64.b64encode(TOC.encode()).decode(), "sha": "b" * 40
                }]):
                    result = check_addon(name, target, "development")
                    self.assertEqual(result.available, "0.1.0")
                archive = root / (name + ".zip")
                with zipfile.ZipFile(archive, "w") as z:
                    for p in folder.rglob("*"):
                        if p.is_file():
                            z.write(p, "archive/" + p.relative_to(folder).as_posix())
                files, version, interface = _validate_zip(archive, name)
                self.assertEqual((version, interface), ("0.1.0", "16001"))
                self.assertIn("music/MusicRP.lua", files)
                self.assertIn("locales/frFR/Texts.lua", files)

    def test_install_repair_and_local_text_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = root / "_classic_era_"
            client.mkdir()
            (client / "WowClassic.exe").write_bytes(b"stub")
            (client / "WTF").mkdir()
            target = client / "Interface/AddOns"
            target.mkdir(parents=True)
            profile = ClientProfile(client, "classic_era", "11509", "manual")
            for name, _, slash, key, spell, manual in CASES:
                source = root / name
                package(source, name, slash, key, manual)
                initial = preview_safe_install(name, source, target, profile, upstream_hashes=hashes(source))
                install_safe(initial, profile)
                dest = target / name
                self.assertNotIn(name, missing_names(target))
                self.assertIn("11509", (dest / (name + ".toc")).read_text())
                self.assertIn("stimmen überein", inspect_integrity(dest, name))
                music = "music/MusicRP.lua"
                (source / music).write_text("-- updated original\n", encoding="utf-8")
                repair = preview_safe_install(name, source, target, profile, upstream_hashes=hashes(source))
                self.assertIn(music, repair.original_overwrites)
                backup = install_safe(repair, profile)
                self.assertEqual((dest / music).read_text(), "-- updated original\n")
                rollback(target, backup)
                self.assertEqual((dest / music).read_text(), "-- original music text\n")
                (dest / music).write_text("-- own words\n", encoding="utf-8")
                protected = preview_safe_install(name, source, target, profile, upstream_hashes=hashes(source))
                self.assertIn(music, protected.pending_runtime_updates)
                with self.assertRaises(InstallError):
                    install_safe(protected, profile)
                self.assertEqual((dest / music).read_text(), "-- own words\n")

if __name__ == "__main__":
    unittest.main()
