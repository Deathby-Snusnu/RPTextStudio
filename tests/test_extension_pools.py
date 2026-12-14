"""Literal extension source editing; never execute Lua."""
import os
import json
import tempfile
import unittest
from pathlib import Path
from lua_text import parse_pools, update_file
from spell_manager import candidate_keys

PREFIX = ("localeData", "deDE", "extensions")
SOURCE = '''local _, addon = ...
local root = addon.localeData.deDE
-- add(root.texts.FAKE.gruppe, {"not real"})
local individual = {
    AIMED_SHOT = {"old", "*gestures.*"},
    NESTED = { PET = {"friend"} },
}
append(root.texts.AIMED_SHOT.gruppe, {"base addition"}, root.texts.AIMED_SHOT.ziel)
add(root.ambient.GNOME, {"ambient"})
local unsupported = {"do not expose"}
for key, lines in pairs(individual) do append(root.texts[key].gruppe, lines) end
'''
class ExtensionTests(unittest.TestCase):
    def test_literal_and_direct_source_paths(self):
        pools = parse_pools(SOURCE)
        self.assertEqual(pools[PREFIX+("table","individual","AIMED_SHOT")].entries, ["old","*gestures.*"])
        self.assertEqual(pools[PREFIX+("table","individual","NESTED","PET")].entries, ["friend"])
        self.assertEqual(pools[PREFIX+("call","texts","AIMED_SHOT","gruppe")].entries, ["base addition"])
        self.assertEqual(len(pools),4)
        self.assertEqual(candidate_keys({Path("JaegerRP/locales/deDE/VoicesExpansion.lua"):pools},"JaegerRP"),[])

    def test_social_target_and_group_are_separate(self):
        src = '''local locale = addon.localeData.deDE
extend(locale.raceClassTexts.Dwarf.WARRIOR, "THANK", {"Hallo %s"}, {"Danke"})
extend(locale.generalTexts, "HELLO", {}, {"Hallo"})
'''
        pools = parse_pools(src)
        key = PREFIX+("call","raceClassTexts","Dwarf","WARRIOR","THANK")
        self.assertEqual(pools[key+("ziel",)].entries, ["Hallo %s"])
        self.assertEqual(pools[key+("gruppe",)].entries, ["Danke"])
        self.assertNotIn(PREFIX+("call","generalTexts","HELLO","ziel"),pools)
        self.assertEqual(len(pools),3)

    def test_reject_ambiguous_mixed_or_dynamic(self):
        src = '''local root = addon.localeData.deDE
local individual = { A = {"a", f()} }
local remaining = { A = {"a" .. "b"} }
local voices = { A = {"a"}, A = {"b"} }
local ambientVoices = { A = {"a" "b"} }
add(root.texts.A.gruppe, {"first"})
add(root.texts.A.gruppe, {"second"})
add(root.texts.B.gruppe, {"a"}, unknown())
append(root.texts.C.gruppe, {"a"}, root.texts.D.ziel)
add(other.texts.E.gruppe, {"a"})
add(root.texts.F.gruppe, {"a"}) or f()
'''
        self.assertEqual(parse_pools(src),{})
        self.assertEqual(parse_pools('local individual = { A = {"not marked"} }'),{})
        self.assertEqual(parse_pools('local root = addon.localeData.deDE\nlocal root = addon.localeData.enUS\nlocal individual = { A = {"ambiguous"} }'),{})

    def test_reassigned_aliases_are_not_exposed(self):
        for alias in ("root", "locale"):
            for assignment in (
                f'{alias} = addon.localeData.enUS',
                f'other, {alias} = other, addon.localeData.enUS',
                f'{alias}, other.value = addon.localeData.enUS, other.value',
                f'{alias}, other[key] = addon.localeData.enUS, other[key]',
                f'{alias}, other[key].value = addon.localeData.enUS, other[key].value',
                f'if condition then {alias} = addon.localeData.enUS end',
            ):
                with self.subTest(alias=alias, assignment=assignment):
                    src = (f'local {alias} = addon.localeData.deDE\n'
                           f'{assignment}\n'
                           'local individual = { A = {"text"} }\n'
                           f'append({alias}.texts.TEST.gruppe, {{"text"}})\n')
                    self.assertEqual(parse_pools(src), {})

    def test_alias_reads_and_member_assignments_remain_supported(self):
        src = '''local root = addon.localeData.deDE
if root == other then other.root = value end
-- root = addon.localeData.enUS
local text = "root = addon.localeData.enUS"
append(root.texts.TEST.gruppe, {"text"})
'''
        self.assertIn(PREFIX+("call", "texts", "TEST", "gruppe"), parse_pools(src))

    def test_roundtrip_crlf_backup_and_noop(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"VoicesExpansion.lua"
            original=SOURCE.replace("\n","\r\n").encode("utf-8")
            path.write_bytes(original)
            key=PREFIX+("table","individual","AIMED_SHOT")
            pool=parse_pools(original.decode())[key]
            self.assertIsNone(update_file(path,{key:pool.entries}))
            self.assertEqual(path.read_bytes(),original)
            self.assertTrue(update_file(path,{key:["Neu, %s.", "*lächelt.*"]}))
            new=path.read_bytes()
            # Only the list interior changes.
            self.assertTrue(new.startswith(original[:pool.opener.end]))
            self.assertTrue(new.endswith(original[pool.closer.start:]))
            self.assertEqual(parse_pools(new.decode())[key].entries,["Neu, %s.","*lächelt.*"])
            self.assertEqual(len(list(Path(tmp).glob("*.bak"))),1)
            for invalid in ("x|y","x\nz","ü"*128):
                with self.assertRaises(ValueError):
                    update_file(path,{key:[invalid]})
            self.assertEqual(path.read_bytes(),new)

    def test_pinned_source_excerpts(self):
        samples=json.loads((Path(__file__).parent/"fixtures/extension_source_samples.json").read_text(encoding="utf-8"))
        self.assertEqual(len(samples),13)
        with tempfile.TemporaryDirectory() as tmp:
            for sample in samples:
                key=("localeData",sample["lang"],"extensions",*sample["suffix"])
                pools=parse_pools(sample["source"])
                self.assertIn(key,pools,sample["addon"])
                copy=Path(tmp)/"source.lua"
                copy.write_text(sample["source"],encoding="utf-8")
                entries=pools[key].entries+["Integrationstest"]
                self.assertTrue(update_file(copy,{key:entries},backup=False))
                self.assertEqual(parse_pools(copy.read_text(encoding="utf-8"))[key].entries,entries)

    @unittest.skipUnless(os.environ.get("RP_SUITE_FIXTURE"),"pinned collection fixture not configured")
    def test_real_pinned_extensions(self):
        root=Path(os.environ["RP_SUITE_FIXTURE"])/"addons"
        expected={
            "JaegerRP": ("VoicesExpansion.lua",("table","individual","AIMED_SHOT")),
            "MagierRP": ("VoicesExpansion.lua",("table","travelAndStudy","PORTAL_STORMWIND")),
            "PaladinRP": ("Expansion.lua",("table","voices","Abilities","HOLY_LIGHT")),
            "HexerRP": ("VoicesExpansion.lua",("table","individual","SHADOW_BOLT")),
            "PriesterRP": ("VoicesExpansion.lua",("table","supplemental","HEAL")),
            "KriegerRP": ("VoicesExpansion.lua",("table","individual","BATTLE_STANCE")),
            "RPChatMod": ("SocialVoices.lua",("call","raceClassTexts","Dwarf","WARRIOR","THANK","gruppe")),
        }
        total=0
        with tempfile.TemporaryDirectory() as tmp:
            for addon,(filename,suffix) in expected.items():
                for lang in ("deDE","enUS","frFR"):
                    src=root/addon/"locales"/lang/filename
                    content=src.read_bytes()
                    pools=parse_pools(content.decode("utf-8-sig"))
                    key=("localeData",lang,"extensions")+suffix
                    self.assertIn(key,pools,(addon,lang))
                    total+=sum(k[2:3]==("extensions",) for k in pools)
                    copy=Path(tmp)/filename
                    copy.write_bytes(content)
                    entries=pools[key].entries+["Integrationstest"]
                    self.assertTrue(update_file(copy,{key:entries},backup=False))
                    self.assertEqual(parse_pools(copy.read_text(encoding="utf-8-sig"))[key].entries,entries)
        print(f"EDITOR EXTENSIONS: {total} source pools in 21 files (not runtime totals)")

if __name__ == "__main__":
    unittest.main()
