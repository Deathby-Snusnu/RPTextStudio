import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from lua_text import parse_pools
from spell_registry_import import parse_registry, load_registry, coverage, registered_keys, visible_keys, export_macros
from spell_manager import candidate_keys

SAMPLE = '''-- add("MAGE","IGNORED",{1})
--[[
add("MAGE","ALSO_IGNORED",{2})
]]
local example = [[
add("MAGE","STRING",{3})
]]
local function add(class,key,ids,ranked,variants)
end
add("MAGE","POLYMORPH",{118,12824},true,{28272,28271})
add("SHAMAN","LIGHTNING_BOLT",{403,529},true)
add("SHAMAN","TOTEMIC_PROJECTION",{437009})
add("PROFESSION","FISHING",{7620,7731})
add("RACIAL","ESCAPE_ARTIST",{20589})
'''
class RegistryImport(unittest.TestCase):
    def test_literal_rows_and_rank_variants(self):
        rows = parse_registry(SAMPLE)
        self.assertEqual(len(rows),5)
        first = rows[0]
        self.assertEqual(first.addon,"MagierRP")
        self.assertEqual(first.rank(12824),2)
        self.assertIsNone(first.rank(28272))
        self.assertEqual(first.variants,(28272,28271))
        self.assertIsNone(rows[-1].addon)
    def test_bad_rows(self):
        for row in ('add("MAGE","OTHER",{118})','add("MAGE","POLYMORPH",{999})',
                    'add("MAGE","OTHER",{0})','add("MAGE","OTHER",{1,1})',
                    'add("MAGE","OTHER",{1+2})','add("UNKNOWN","OTHER",{999})',
                    'add("MAGE","OTHER",{9}) os.execute("no")'):
            with self.subTest(row=row), self.assertRaises(ValueError):
                parse_registry(SAMPLE+"\n"+row)
    def test_project_layout_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertIsNone(load_registry(root))
            path=root/"addons/RPChatMod/core/SpellRegistry.lua"
            path.parent.mkdir(parents=True)
            path.write_text(SAMPLE,encoding="utf-8")
            self.assertEqual(load_registry(root),parse_registry(SAMPLE))
            path.write_text("invalid",encoding="utf-8")
            with self.assertRaises(ValueError): load_registry(root)
    def test_coverage_filter_and_export(self):
        rows=parse_registry(SAMPLE)
        files={}
        for lang in ("deDE","enUS"):
            files[Path("addons/SchamanenRP/locales")/lang/"Texts.lua"]=parse_pools(
                f'addon.localeData.{lang}.texts = {{ LIGHTNING_BOLT = {{ gruppe = {{"Text"}} }}, TOTEMIC_PROJECTION = {{ gruppe = {{"Text"}} }} }}')
        self.assertEqual(coverage(files,rows[1]),("deDE","enUS"))
        self.assertEqual(registered_keys(files,rows,"SchamanenRP"),["LIGHTNING_BOLT"])
        self.assertEqual(registered_keys(files,rows,"MagierRP"),[])
        mappings=[{"addon":"SchamanenRP","spell":"Blitzschlag","key":"LIGHTNING_BOLT"}]
        commands={"SchamanenRP":"/shrp"}
        self.assertEqual(export_macros(mappings,"SchamanenRP",files,commands),
                         "=== LIGHTNING_BOLT ===\n#showtooltip Blitzschlag\n/cast Blitzschlag\n/shrp lightning_bolt")
        with self.assertRaises(ValueError):
            export_macros(mappings+[{"addon":"SchamanenRP","spell":"X","key":"TOTEMIC_PROJECTION"}],"SchamanenRP",files,commands)
    def test_visible_keys_reused_for_coverage_and_filtering(self):
        rows = parse_registry(SAMPLE)
        files = {
            Path("addons/SchamanenRP/locales/deDE/Texts.lua"): parse_pools(
                'addon.localeData.deDE.texts = { LIGHTNING_BOLT = { gruppe = {"Text"} }, '
                'TOTEMIC_PROJECTION = { gruppe = {"Text"} } }'),
            Path("addons/SchamanenRP/locales/enUS/Texts.lua"): parse_pools(
                'addon.localeData.enUS.texts = { LIGHTNING_BOLT = { gruppe = {} } }'),
            Path("addons/MagierRP/locales/frFR/Texts.lua"): parse_pools(
                'addon.localeData.frFR.texts = { POLYMORPH = { ziel = {"Texte"} } }'),
        }
        with patch("spell_registry_import.candidate_keys", wraps=candidate_keys) as discover:
            visible = visible_keys(files, {"SchamanenRP", "MagierRP"})
            self.assertEqual(discover.call_count, 3)
            for _ in range(2):
                self.assertEqual(coverage(files, rows[1], visible), ("deDE",))
                self.assertEqual(coverage(files, rows[0], visible), ("frFR",))
                self.assertEqual(coverage(files, rows[-1], visible), ())
                self.assertEqual(registered_keys(files, rows, "SchamanenRP", visible), ["LIGHTNING_BOLT"])
                self.assertEqual(registered_keys(files, rows, "MagierRP", visible), ["POLYMORPH"])
            self.assertEqual(discover.call_count, 3)
    def test_extension_source_does_not_count_as_coverage(self):
        row = parse_registry(SAMPLE)[1]
        path = Path("addons/SchamanenRP/locales/deDE/Texts.lua")
        pools = parse_pools('''local root = addon.localeData.deDE
append(root.texts.LIGHTNING_BOLT.gruppe, {"source only"})
''')
        self.assertTrue(pools)
        self.assertEqual(coverage({path: pools}, row), ())

    def test_pinned_original_registry(self):
        path=os.environ.get("RP_REGISTRY_FIXTURE")
        if not path:
            self.skipTest("Pinned registry not checked out")
        rows=parse_registry(Path(path).read_text(encoding="utf-8-sig"))
        self.assertEqual(sum(len(f.ids)+len(f.variants) for f in rows),1517)
        self.assertEqual(len([f for f in rows if f.addon]),460)
        self.assertEqual(len([f for f in rows if f.addon == "DruidenRP"]),58)
        self.assertEqual(len([f for f in rows if f.addon == "HexerRP"]),52)
        mage = {f.key: f for f in rows if f.addon == "MagierRP"}
        self.assertEqual(len(mage),61)
        self.assertEqual(sum(len(f.ids)+len(f.variants) for f in mage.values()),198)
        for key, spell_id in (("POLYMORPH_PIG",28272),("POLYMORPH_TURTLE",28271),("POLYMORPH_COW",28270),("COMPREHEND_SCROLL",1296017)):
            self.assertEqual(mage[key].ids,(spell_id,))
            self.assertIsNone(mage[key].rank(spell_id))
        self.assertEqual(mage["POLYMORPH"].variants,())
        self.assertEqual(mage["ARCANE_WRATH"].rank(1326082),4)
        self.assertEqual(mage["CONJURE_WATER"].rank(468766),8)
        warrior = {f.key: f for f in rows if f.addon == "KriegerRP"}
        self.assertEqual(len(warrior),42)
        self.assertEqual(sum(len(f.ids)+len(f.variants) for f in warrior.values()),117)
        self.assertEqual(warrior["RECKLESS_SWINGS"].ids,(1329555,))
        self.assertIsNone(warrior["RECKLESS_SWINGS"].rank(1329555))
        self.assertFalse(any(1329554 in f.ids+f.variants for f in rows))
        self.assertEqual(len({f.addon for f in rows if f.addon}),9)
        self.assertEqual(sum(len(f.ids) for f in rows if not f.addon),8)
    def test_pinned_mage_text_coverage(self):
        path = os.environ.get("RP_REGISTRY_FIXTURE")
        mage = os.environ.get("RP_MAGE_FIXTURE")
        if not path or not mage:
            self.skipTest("Pinned registry or mage sources not checked out")
        root = Path(mage)
        self.assertEqual(root.name, "MagierRP")
        files = {}
        for lang in ("deDE", "enUS", "frFR"):
            source = root / "locales" / lang / "Texts.lua"
            files[source] = parse_pools(source.read_text(encoding="utf-8-sig"))
        rows = [f for f in parse_registry(Path(path).read_text(encoding="utf-8-sig")) if f.addon == "MagierRP"]
        visible = visible_keys(files, {"MagierRP"})
        self.assertEqual(len(rows), 61)
        for row in rows:
            self.assertEqual(coverage(files, row, visible), ("deDE","enUS","frFR"), row.key)
        self.assertEqual(len(registered_keys(files, rows, "MagierRP", visible)),61)
        known = candidate_keys(files, "MagierRP")
        self.assertTrue(all(k in known for k in ("POLYMORPH","POLYMORPH_PIG","POLYMORPH_TURTLE","POLYMORPH_COW","FROST_BLAST")))
        from spell_manager import discover_commands, make_macro
        commands = discover_commands(root.parent, files)
        self.assertEqual(commands["MagierRP"],"/mrp")
        macro = make_macro("MagierRP", "Client name", "POLYMORPH_TURTLE", known, commands)
        self.assertEqual(macro.splitlines()[-1], "/mrp polymorph_turtle")

    def test_pinned_warrior_coverage(self):
        path = os.environ.get("RP_REGISTRY_FIXTURE")
        warrior = os.environ.get("RP_WARRIOR_FIXTURE")
        if not path or not warrior:
            self.skipTest("Pinned warrior fixture not checked out")
        root = Path(warrior)
        files = {source: parse_pools(source.read_text(encoding="utf-8-sig"))
                 for source in root.glob("locales/*/Texts.lua")}
        rows = [f for f in parse_registry(Path(path).read_text(encoding="utf-8-sig"))
                if f.addon == "KriegerRP"]
        visible = visible_keys(files, {"KriegerRP"})
        self.assertEqual(len(rows),42)
        for row in rows:
            self.assertEqual(coverage(files,row,visible),("deDE","enUS","frFR"),row.key)
        from spell_manager import discover_commands, make_macro
        commands = discover_commands(root.parent, files)
        key = "RECKLESS_SWINGS"
        self.assertEqual(make_macro("KriegerRP","Client name",key,
                         candidate_keys(files,"KriegerRP"),commands).splitlines()[-1],"/krp reckless_swings")

if __name__=="__main__":
    unittest.main()
