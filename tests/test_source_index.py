"""Semantic source association and alias regression tests."""
import json
import tempfile
import unittest
from pathlib import Path
from lua_text import parse_pools, update_file
from source_index import association, source_index
from spell_manager import candidate_keys, make_macro
from spell_registry_import import parse_registry, visible_keys, coverage, registered_keys

FIXTURES=Path(__file__).parent/"fixtures"
def file(addon,lang,name):
    return Path("addons")/addon/"locales"/lang/name

class SourceIndexTests(unittest.TestCase):
    def test_real_extension_excerpts(self):
        files={}
        for sample in json.loads((FIXTURES/"extension_source_samples.json").read_text(encoding="utf-8")):
            path=file(sample["addon"],sample["lang"],Path(sample["path"]).name)
            pools=parse_pools(sample["source"])
            key=("localeData",sample["lang"],"extensions",*sample["suffix"])
            self.assertIn(key,pools)
            item=association(path,key,pools[key])
            if sample["addon"]=="RPChatMod":
                self.assertIsNone(item)
                continue
            self.assertEqual(item.key,sample["suffix"][-1])
            files[path]=pools
            self.assertEqual(candidate_keys({path:pools},sample["addon"]),[])
        index=source_index(files)
        self.assertEqual(len(index[("JaegerRP","AIMED_SHOT")]),3)
        self.assertEqual(len(index[("MagierRP","PORTAL_STORMWIND")]),3)

    def test_seal_alias_and_blessing_distinct_all_languages(self):
        files={}
        samples=json.loads((FIXTURES/"seal_alias_samples.json").read_text(encoding="utf-8"))
        self.assertEqual(len(samples),3)
        for sample in samples:
            lang=sample["lang"]
            p=file("PaladinRP",lang,"Seals.lua")
            pools=parse_pools(sample["source"])
            key=("localeData",lang,"Seals","WISDOM","gruppe")
            self.assertEqual(len(pools),1)
            self.assertEqual(pools[key].aliases,("SEAL_OF_WISDOM",))
            self.assertEqual(association(p,key,pools[key]).key,"SEAL_OF_WISDOM")
            files[p]=pools
            files[file("PaladinRP",lang,"Blessings.lua")]=parse_pools(
                f'addon.localeData.{lang}.Blessings = {{ WISDOM = {{ gruppe = {{"Blessing"}} }} }}')
            with tempfile.TemporaryDirectory() as tmp:
                target=Path(tmp)/"Seals.lua"
                target.write_text(sample["source"],encoding="utf-8")
                update_file(target,{key:["New seal"]},backup=False)
                again=parse_pools(target.read_text(encoding="utf-8"))
                self.assertEqual(again[key].entries,["New seal"])
                self.assertEqual(again[key].aliases,("SEAL_OF_WISDOM",))
        rows=parse_registry('add("PALADIN","SEAL_OF_WISDOM",{20166})\nadd("PALADIN","WISDOM",{19742})\n')
        visible=visible_keys(files,{"PaladinRP"})
        for row in rows:
            self.assertEqual(coverage(files,row,visible),("deDE","enUS","frFR"))
        index=source_index(files)
        self.assertEqual(len(index[("PaladinRP","SEAL_OF_WISDOM")]),3)
        self.assertEqual(len(index[("PaladinRP","WISDOM")]),3)
        self.assertEqual(registered_keys(files,rows,"PaladinRP",visible),["SEAL_OF_WISDOM","WISDOM"])
        self.assertEqual(make_macro("PaladinRP","Siegel der Weisheit","SEAL_OF_WISDOM",candidate_keys(files,"PaladinRP")),
                         "#showtooltip Siegel der Weisheit\n/cast Siegel der Weisheit\n/prp seal_of_wisdom")

    def test_alias_not_guessed(self):
        prefix="addon.localeData.deDE.Seals."
        line=prefix+"SEAL_OF_WISDOM = "+prefix+"WISDOM"
        base='addon.localeData.deDE.Seals = { WISDOM = { gruppe = {"seal"} } }\n'
        p=file("PaladinRP","deDE","Seals.lua")
        for suffix in ("", "-- "+line, "local x = [=["+line+"]=]", line+" or other",
                       line+"\n"+prefix+"SEAL_OF_WISDOM = other",
                       line+"\n"+prefix+"SEAL_OF_WISDOM, other = other, other",
                       line+'\naddon.localeData.deDE.Seals["SEAL_OF_WISDOM"] = other',
                       line.replace("deDE.Seals.WISDOM","enUS.Seals.WISDOM"),
                       line+"\n.foo", line+"\n-- comment\nor other"):
            with self.subTest(suffix=suffix):
                pools=parse_pools(base+suffix)
                self.assertNotIn("SEAL_OF_WISDOM",candidate_keys({p:pools},"PaladinRP"))

    def test_seal_alias_applies_to_both_leaf_roles(self):
        source='''addon.localeData.deDE.Seals = {
    WISDOM = { gruppe = {"Group"}, ziel = {"Target"} },
}
addon.localeData.deDE.Seals.SEAL_OF_WISDOM = addon.localeData.deDE.Seals.WISDOM
'''
        path=file("PaladinRP","deDE","Seals.lua")
        pools=parse_pools(source)
        for role in ("gruppe", "ziel"):
            with self.subTest(role=role):
                key=("localeData","deDE","Seals","WISDOM",role)
                self.assertEqual(pools[key].aliases,("SEAL_OF_WISDOM",))
                self.assertEqual(association(path,key,pools[key]).key,"SEAL_OF_WISDOM")
                self.assertIn("SEAL_OF_WISDOM",candidate_keys({path:pools},"PaladinRP"))
        target_only=parse_pools(
            'addon.localeData.deDE.Seals = { WISDOM = { ziel = {"Target"} } }\n'
            'addon.localeData.deDE.Seals.SEAL_OF_WISDOM = addon.localeData.deDE.Seals.WISDOM'
        )
        key=("localeData","deDE","Seals","WISDOM","ziel")
        self.assertEqual(target_only[key].aliases,("SEAL_OF_WISDOM",))
        self.assertIn("SEAL_OF_WISDOM",candidate_keys({path:target_only},"PaladinRP"))

    def test_unknown_tables_and_ambient_are_not_abilities(self):
        src='''local root = addon.localeData.deDE
local individual = { AIMED_SHOT = {"Shot"} }
local racialHunts = { Dwarf = { PET = {"Friend"}, CALL_PET = {"Come"} } }
local campVoices = { CAMP = {"Rest"} }
append(root.ambient.WEAPON, {"Care"})
'''
        pools=parse_pools(src)
        p=file("JaegerRP","deDE","VoicesExpansion.lua")
        index=source_index({p:pools})
        self.assertEqual(set(index),{("JaegerRP","AIMED_SHOT"),("JaegerRP","CALL_PET")})
        self.assertEqual(candidate_keys({p:pools},"JaegerRP"),[])
        self.assertFalse(source_index({file("UnknownRP","deDE","VoicesExpansion.lua"):pools}))

    def test_druid_forms_and_greater_blessing(self):
        src='''local root = addon.localeData.deDE
local forms = { NightElf = { CAT = {"*moves.*"} } }
local reflections = { NightElf = {"Rest"} }
'''
        p=file("DruidenRP","deDE","Expansion.lua")
        index=source_index({p:parse_pools(src)})
        self.assertEqual(set(index),{("DruidenRP","CAT")})
        paladin='''local root = addon.localeData.deDE
local voices = { GreaterBlessings = { WISDOM = {"Group"} }, Blessings = { WISDOM = {"Single"} }, Seals = { SEAL_OF_WISDOM = {"Seal"} } }
'''
        index=source_index({file("PaladinRP","deDE","Expansion.lua"):parse_pools(paladin)})
        self.assertEqual(set(index),{("PaladinRP","GREATER_WISDOM"),("PaladinRP","WISDOM"),("PaladinRP","SEAL_OF_WISDOM")})

if __name__=="__main__":
    unittest.main()
