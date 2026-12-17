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
        self.assertEqual(sum(len(f.ids)+len(f.variants) for f in rows),1509)
        self.assertEqual(len([f for f in rows if f.addon]),454)
        self.assertEqual(len([f for f in rows if f.addon == "DruidenRP"]),58)
        self.assertEqual(len([f for f in rows if f.addon == "HexerRP"]),52)
        self.assertEqual(len({f.addon for f in rows if f.addon}),9)
        self.assertEqual(sum(len(f.ids) for f in rows if not f.addon),8)
if __name__=="__main__":
    unittest.main()
