"""Static inventory model contracts without Qt, WoW or executing Lua."""
import os
import unittest
from pathlib import Path
from lua_text import parse_pools
from spell_registry_import import parse_registry
from text_inventory import build_inventory, export_csv, filter_rows

def source(addon, lang, name, text):
    return Path(addon, "locales", lang, name), parse_pools(text)

class TextInventoryTests(unittest.TestCase):
    def setUp(self):
        self.de, pools = source("KriegerRP", "deDE", "Texts.lua",
            'addon.localeData.deDE.texts = { RECKLESS_SWINGS = { gruppe = {"de1","de2"} }, ARMOR_CHECK = { gruppe = {"manual"} } }')
        self.files = dict([ (self.de, pools),
            source("KriegerRP", "enUS", "Texts.lua", 'addon.localeData.enUS.texts = { ARMOR_CHECK = { gruppe = {"manual"} } }'),
            source("KriegerRP", "deDE", "Racial.lua", 'addon.localeData.deDE.racial = { DWARF = { RECKLESS_SWINGS = {"race"} } }'),
            source("KriegerRP", "deDE", "Ambient.lua", 'addon.localeData.deDE.ambient = { DWARF = {"ambient"} }'),
            source("KriegerRP", "deDE", "VoicesExpansion.lua",
                'local root = addon.localeData.deDE\nlocal individual = {RECKLESS_SWINGS = {"extra"}, EXTENSION_ONLY = {"extra only"}}\nfor key, lines in pairs(individual) do add(root.texts[key].gruppe,lines) end'),
            source("RPChatMod", "deDE", "General.lua", 'addon.localeData.deDE.texts = { TEST = {gruppe={"social"}} }'),
        ])
        self.families = parse_registry('add("WARRIOR","RECKLESS_SWINGS",{1329555})\n'
                                       'add("MAGE","FIREBALL",{133})\nadd("PROFESSION","FISHING",{7620})')

    def test_scope_and_counts(self):
        inventory = build_inventory(self.files, self.families)
        self.assertEqual(len(inventory.summaries), 9)
        rows = {(r.addon, r.key): r for r in inventory.rows}
        warrior = rows["KriegerRP", "RECKLESS_SWINGS"]
        self.assertEqual(warrior.counts, (4,0,0))
        self.assertEqual(warrior.ids, (1329555,))
        self.assertEqual(warrior.visible, ("deDE",))
        self.assertEqual(warrior.missing, ("enUS",))
        self.assertEqual(warrior.unavailable, ("frFR",))
        self.assertEqual(warrior.category, "Aktives Talent")
        self.assertEqual(rows["KriegerRP", "EXTENSION_ONLY"].visible, ())
        self.assertEqual(rows["MagierRP", "FIREBALL"].unavailable, ("deDE","enUS","frFR"))
        self.assertNotIn(("RPChatMod", "TEST"), rows)
        self.assertFalse(any(row.key == "FISHING" for row in inventory.rows))
        summary = next(x for x in inventory.summaries if x.addon == "KriegerRP")
        self.assertEqual(summary.text_counts, (7,1,0))
        self.assertEqual(summary.pool_counts, (6,1,0))
        self.assertEqual(summary.fully_visible, 0)
        self.assertEqual(filter_rows(inventory, mode="gaps"), (warrior,))
        self.assertEqual(filter_rows(inventory, query="1329555"), (warrior,))
        self.assertIn("RECKLESS_SWINGS", export_csv((warrior,)))
        self.assertNotIn("FIREBALL", export_csv((warrior,)))

    def test_draft_snapshot_does_not_mutate_sources(self):
        key = ("localeData", "deDE", "texts", "RECKLESS_SWINGS", "gruppe")
        orig = self.files[self.de][key].entries[:]
        changed = build_inventory(self.files, self.families, {self.de: {key:["new"]}})
        self.assertEqual(filter_rows(changed,query="RECKLESS_SWINGS")[0].counts, (3,0,0))
        self.assertEqual(self.files[self.de][key].entries, orig)

    def test_no_registry_is_not_negative_evidence(self):
        inventory = build_inventory(self.files, None)
        self.assertFalse(inventory.registry_loaded)
        self.assertTrue(all(row.registered is None for row in inventory.rows))
        self.assertTrue(all(row.registered is None for row in inventory.summaries))
        self.assertEqual(filter_rows(inventory, mode="nonregistered"), ())
        self.assertEqual(filter_rows(inventory, mode="gaps"), ())

    def test_alias_does_not_duplicate_source_count(self):
        path, pools = source("PaladinRP","deDE","Abilities.lua",
            'addon.localeData.deDE.Abilities = { HAMMER_OF_WRATH = { gruppe = {"hammer"} } }')
        family = parse_registry('add("PALADIN","HAMMER_OF_WRATH",{24275})')
        inv = build_inventory({path:pools},family)
        self.assertEqual(len(inv.rows),1)
        self.assertEqual(inv.rows[0].key,"HAMMER_OF_WRATH")
        self.assertEqual(inv.rows[0].counts,(1,0,0))

    def test_pinned_full_suite_when_provided(self):
        root = os.environ.get("RP_INVENTORY_FIXTURE")
        registry = os.environ.get("RP_REGISTRY_FIXTURE")
        if not root or not registry:
            self.skipTest("Full suite fixture not provided")
        files = {path:parse_pools(path.read_text(encoding="utf-8-sig"))
                 for path in Path(root).glob("*/locales/*/*.lua")
                 if path.parent.name in ("deDE","enUS","frFR")}
        inv = build_inventory(files, parse_registry(Path(registry).read_text(encoding="utf-8-sig")))
        self.assertEqual(sum(row.registered for row in inv.summaries),460)
        self.assertEqual(sum(row.fully_visible for row in inv.summaries),460)
        self.assertEqual(filter_rows(inv,mode="gaps"),())

if __name__ == "__main__":
    unittest.main()
