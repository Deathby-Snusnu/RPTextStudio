import tempfile
import unittest
from pathlib import Path
from spell_manager import candidate_keys, load_mappings, save_mappings, make_macro, canonical_spell_key
from lua_text import parse_pools

class SpellManagerTests(unittest.TestCase):
    def test_macro_and_validation(self):
        macro = make_macro('HexerRP', 'Schattenblitz', 'SHADOW_BOLT', ['SHADOW_BOLT'])
        self.assertEqual(macro, '#showtooltip Schattenblitz\n/cast Schattenblitz\n/wrp shadow_bolt')
        with self.assertRaises(ValueError):
            make_macro('HexerRP', 'Schattenblitz\n/yell Spam', 'SHADOW_BOLT', ['SHADOW_BOLT'])
        with self.assertRaises(ValueError):
            make_macro('HexerRP', 'Schattenblitz', 'UNKNOWN', ['SHADOW_BOLT'])

    def test_persistence_and_backup(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            records=[{'addon':'HexerRP','spell':'Schattenblitz','key':'SHADOW_BOLT'}]
            save_mappings(p, records)
            self.assertEqual(load_mappings(p),records)
            save_mappings(p,records)
            self.assertFalse((p/'data'/'.rptextstudio-spells.json.bak').exists())
            save_mappings(p,[])
            self.assertTrue((p/'data'/'.rptextstudio-spells.json.bak').exists())

    def test_paladin_categories_are_discovered(self):
        samples = {
            "Abilities.lua": 'addon.localeData.deDE.Abilities = { ["LAYONHANDS"] = { ziel = { "Segen, %s", }, }, ["DIVINE_SHIELD"] = { gruppe = { "Schild", }, }, }',
            "Blessings.lua": 'addon.localeData.deDE.Blessings = { ["MIGHT"] = { ziel = { "Kraft, %s", }, }, }',
            "GreaterBlessings.lua": 'addon.localeData.deDE.GreaterBlessings = { ["GREATER_MIGHT"] = { gruppe = { "Kraft", }, }, }',
            "Auras.lua": 'addon.localeData.deDE.Auras = { ["DEVOTION"] = { gruppe = { "Schutz", }, }, }',
            "Seals.lua": 'addon.localeData.deDE.Seals = { ["FURY"] = { gruppe = { "Zorn", }, }, }',
            "Ambient.lua": 'addon.localeData.deDE.ambient = { PRAYER = { "Gebet", }, }',
        }
        files = {
            Path("addons/PaladinRP/locales/deDE") / filename: parse_pools(source)
            for filename, source in samples.items()
        }
        found = candidate_keys(files, "PaladinRP")
        for key in ("LAYONHANDS", "DIVINE_SHIELD", "MIGHT",
                    "GREATER_MIGHT", "DEVOTION", "FURY"):
            self.assertIn(key, found)
        self.assertNotIn("PRAYER", found)

    def test_paladin_greater_blessing_base_key_maps_to_runtime_key(self):
        path = Path("addons/PaladinRP/locales/deDE/GreaterBlessings.lua")
        pools = parse_pools(
            'addon.localeData.deDE.GreaterBlessings = { '
            'MIGHT = { gruppe = { "Greater blessing", }, }, }'
        )
        found = candidate_keys({path: pools}, "PaladinRP")
        self.assertIn("GREATER_MIGHT", found)
        self.assertNotIn("MIGHT", found)
        self.assertEqual(
            make_macro("PaladinRP", "Greater Blessing of Might",
                       "GREATER_MIGHT", found),
            "#showtooltip Greater Blessing of Might\n"
            "/cast Greater Blessing of Might\n/prp greater_might",
        )

    def test_all_other_class_spell_keys(self):
        examples = {
            "HexerRP": ("SHADOW_BOLT", "IMMOLATE"),
            "JaegerRP": ("HUNTERS_MARK", "ARCANE_SHOT"),
            "DruidenRP": ("MARK", "GIFT"),
        }
        for addon, (first, second) in examples.items():
            with self.subTest(addon=addon):
                source = (
                    "addon.localeData.deDE.texts = { "
                    + first + ' = { ziel = { "Ziel, %s", }, }, '
                    + second + ' = { gruppe = { "Gruppe", }, } }'
                )
                path = Path("addons") / addon / "locales" / "deDE" / "Texts.lua"
                actual = candidate_keys({path: parse_pools(source)}, addon)
                self.assertIn(first, actual)
                self.assertIn(second, actual)
                other = candidate_keys({path: parse_pools(source)}, "PaladinRP")
                self.assertEqual(other, [])

    def test_extension_sources_in_ordinary_locale_files_are_not_candidates(self):
        source = '''local root = addon.localeData.deDE
addon.localeData.deDE.texts = { REAL = { gruppe = {"base"} } }
append(root.texts.TEST.gruppe, {"source only"})
'''
        path = Path("addons/JaegerRP/locales/deDE/Texts.lua")
        pools = parse_pools(source)
        self.assertIn(("localeData", "deDE", "extensions", "call", "texts", "TEST", "gruppe"), pools)
        self.assertEqual(candidate_keys({path: pools}, "JaegerRP"), ["REAL"])

    def test_classes_and_race_class_keys_are_discovered(self):
        for addon in ("HexerRP", "PaladinRP", "JaegerRP", "DruidenRP"):
            with self.subTest(addon=addon):
                classes = Path("addons") / addon / "locales/deDE/Classes.lua"
                race_class = Path("addons") / addon / "locales/deDE/RaceClass.lua"
                files = {
                    classes: parse_pools(
                        'addon.localeData.deDE.classes = { WARLOCK = { HELLO = { ziel = { "Text", }, }, }, }'
                    ),
                    race_class: parse_pools(
                        'addon.localeData.deDE.raceClassTexts = { Dwarf = { PALADIN = { GREETING = { gruppe = { "Text", }, }, }, }, }'
                    ),
                }
                found = candidate_keys(files, addon)
                self.assertIn("HELLO", found)
                self.assertIn("GREETING", found)

    def test_only_selected_addon_directory_is_scanned(self):
        path = Path("/work/HexerRP/addons/DruidenRP/locales/deDE/Texts.lua")
        pools = parse_pools(
            'addon.localeData.deDE.texts = { MARK = { ziel = { "Text", }, }, }'
        )
        files = {path: pools}
        self.assertEqual(candidate_keys(files, "HexerRP"), [])
        self.assertEqual(candidate_keys(files, "DruidenRP"), ["MARK"])

    def test_flat_racial_keys_and_ambient_exclusion(self):
        racial = Path("addons/PaladinRP/locales/deDE/Racial.lua")
        ambient = Path("addons/PaladinRP/locales/deDE/Ambient.lua")
        pools = {
            racial: parse_pools('addon.localeData.deDE.Racial = { ["Dwarf"] = { ["MIGHT"] = { "Text", }, }, }'),
            ambient: parse_pools('addon.localeData.deDE.ambient = { PRAYER = { "Gebet", }, }'),
        }
        self.assertIn("MIGHT", candidate_keys(pools, "PaladinRP"))
        self.assertNotIn("PRAYER", candidate_keys(pools, "PaladinRP"))

    def test_lowercase_racial_pool_is_discovered(self):
        for addon in ("PaladinRP", "DruidenRP"):
            with self.subTest(addon=addon):
                racial = Path("addons") / addon / "locales/deDE/Racial.lua"
                pools = {
                    racial: parse_pools(
                        'addon.localeData.deDE.racial = { Gnome = { SHADOW_BOLT = { ziel = { "Text", }, }, }, }'
                    ),
                }
                self.assertIn("SHADOW_BOLT", candidate_keys(pools, addon))

    def test_paladin_legacy_aliases_preserve_old_macros(self):
        from spell_registry_import import parse_registry, registered_keys, export_macros
        from source_index import source_index
        files = {}
        for lang in ("deDE", "enUS", "frFR"):
            path = Path("addons/PaladinRP/locales") / lang / "Abilities.lua"
            files[path] = parse_pools(
                f'addon.localeData.{lang}.Abilities = {{ '
                'HAMMER_OF_WRATH = { gruppe = {"Wrath"} }, '
                'HAMMER_OF_JUSTICE = { gruppe = {"Justice"} }, '
                'JUDGEMENT = { ziel = {"Judgement, %s"} } }'
            )
        keys = candidate_keys(files, "PaladinRP")
        self.assertIn("HAMMER", keys)
        self.assertIn("JUDGMENT", keys)
        self.assertEqual(canonical_spell_key("PaladinRP", "HAMMER"), "HAMMER_OF_WRATH")
        self.assertEqual(canonical_spell_key("PaladinRP", "JUDGMENT"), "JUDGEMENT")
        self.assertEqual(canonical_spell_key("HexerRP", "HAMMER"), "HAMMER")
        self.assertEqual(make_macro("PaladinRP", "Hammer des Zorns", "HAMMER", keys),
                         "#showtooltip Hammer des Zorns\n/cast Hammer des Zorns\n/prp hammer")
        rows = parse_registry('add("PALADIN","HAMMER_OF_WRATH",{24275})\n'
                              'add("PALADIN","JUDGEMENT",{20271})\n')
        self.assertEqual(registered_keys(files, rows, "PaladinRP"),
                         ["HAMMER_OF_WRATH", "JUDGEMENT"])
        self.assertNotIn(("PaladinRP", "HAMMER"), source_index(files))
        mapping = {"addon":"PaladinRP", "spell":"Richturteil", "key":"JUDGMENT"}
        self.assertTrue(export_macros([mapping], "PaladinRP", files,
                                      {"PaladinRP":"/prp"}).endswith("/prp judgment"))
        self.assertEqual(mapping["key"], "JUDGMENT")

    def test_legacy_alias_needs_matching_base_pool(self):
        path = Path("addons/PaladinRP/locales/deDE/Abilities.lua")
        for source in (
            'addon.localeData.deDE.Abilities = { HAMMER_OF_JUSTICE = { gruppe = {"Justice"} } }',
            'addon.localeData.deDE.Abilities = { HAMMER_OF_WRATH = { gruppe = {} } }',
            'local root = addon.localeData.deDE\nappend(root.Abilities.HAMMER_OF_WRATH.gruppe, {"Extension"})',
            'addon.localeData.enUS.Abilities = { HAMMER_OF_WRATH = { gruppe = {"Wrong locale"} } }',
        ):
            with self.subTest(source=source):
                self.assertNotIn("HAMMER", candidate_keys({path:parse_pools(source)}, "PaladinRP"))
        racial = Path("addons/PaladinRP/locales/deDE/Racial.lua")
        pools = parse_pools('addon.localeData.deDE.Racial = { Dwarf = { HAMMER_OF_WRATH = {"Race"} } }')
        self.assertNotIn("HAMMER", candidate_keys({racial:pools}, "PaladinRP"))

    def test_real_hexer_keys(self):
        addons=Path(__file__).resolve().parents[3]/'addons'
        source=addons/'HexerRP/locales/deDE/Texts.lua'
        if not source.exists():
            self.skipTest('Addon fixture not distributed with the editor')
        self.assertIn('SHADOW_BOLT',candidate_keys({source:parse_pools(source.read_text())},'HexerRP'))

if __name__=='__main__':
    unittest.main()
