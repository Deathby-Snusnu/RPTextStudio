"""Class-scoped key policy shared by manual and registry macro paths."""
import unittest
from pathlib import Path
from lua_text import parse_pools
from spell_key_classification import classify_key, NON_CASTABLE_KEYS
from spell_manager import candidate_keys, make_macro, make_rp_command
from spell_registry_import import parse_registry, registered_keys, export_macros


class KeyClassificationTests(unittest.TestCase):
    def test_registered_alias_talent_and_unknown(self):
        for addon, key, registered, expected in (
            ("MagierRP", "FIREBALL", True, "registered"),
            ("MagierRP", "ARCANE_WRATH", True, "active_talent"),
            ("KriegerRP", "RECKLESS_SWINGS", True, "active_talent"),
            ("MagierRP", "RECKLESS_SWINGS", False, "unverified"),
            ("MagierRP", "COMPREHEND_SCROLL", True, "utility"),
            ("MagierRP", "PORTAL", False, "generic"),
            ("MagierRP", "POLYMORPH_COW", True, "unverified"),
            ("MagierRP", "POLYMORPH_PIG", True, "registered"),
            ("MagierRP", "POLYMORPH_TURTLE", True, "registered"),
            ("DruidenRP", "BERSERK", True, "active_talent"),
            ("HexerRP", "AMPLIFY_CURSE", False, "active_talent"),
            ("PaladinRP", "HAMMER", True, "alias"),
            ("HexerRP", "HAMMER", False, "unverified"),
            ("HexerRP", "DARK_PACT", False, "historical"),
            ("HexerRP", "CURSE_AGONY", False, "unverified"),
            ("HexerRP", "PORTAL_SUMMONING", False, "unverified"),
            ("CustomRP", "CUSTOM", False, "unverified"),
        ):
            with self.subTest(key=key):
                result = classify_key(addon, key, registered=registered)
                self.assertEqual(result.category, expected)
                self.assertTrue(result.allows_cast)
                self.assertEqual(result.registered, registered)
        self.assertEqual(classify_key("PaladinRP", "HAMMER").canonical_key, "HAMMER_OF_WRATH")
        self.assertEqual(classify_key("HexerRP", "CURSE_AGONY").canonical_key, "CURSE_AGONY")
        self.assertEqual(classify_key("HexerRP", "PORTAL_SUMMONING").canonical_key, "PORTAL_SUMMONING")

    def test_reviewed_exclusions_override_registry(self):
        for addon, key, expected in (
            ("HexerRP", "SPELL_LOCK", "pet"),
            ("MagierRP", "DETECT_MAGIC", "historical"),
            ("MagierRP", "FROST_BLAST", "historical"),
            ("MagierRP", "FELFIRE", "unverified"),
            ("MagierRP", "PORTAL_DALARAN", "unverified"),
            ("KriegerRP", "ARMOR_CHECK", "narrative"),
            ("KriegerRP", "TACTICAL_MASTERY", "passive"),
            ("PriesterRP", "LIGHTWELL_RENEW", "triggered"),
            ("SchamanenRP", "REINCARNATION", "passive"),
        ):
            with self.subTest(key=key):
                result = classify_key(addon, key, registered=True)
                self.assertFalse(result.allows_cast)
                self.assertEqual(result.category, expected)
                self.assertIn(key, NON_CASTABLE_KEYS[addon])
        self.assertTrue(classify_key("DruidenRP", "COWER", registered=True).allows_cast)
        self.assertTrue(classify_key("MagierRP", "ARMOR_CHECK").allows_cast)

    def test_rp_only_and_cast_filter_share_policy(self):
        path = Path("addons/HexerRP/locales/deDE/Texts.lua")
        files = {path: parse_pools('addon.localeData.deDE.texts = { '
            'SPELL_LOCK = { gruppe = {"Pet"} }, SHADOW_BOLT = { gruppe = {"Shadow"} } }')}
        keys = candidate_keys(files, "HexerRP")
        self.assertEqual(keys, ["SHADOW_BOLT", "SPELL_LOCK"])
        families = parse_registry('add("WARLOCK","SPELL_LOCK",{19244})\n'
                                  'add("WARLOCK","SHADOW_BOLT",{686})\n')
        self.assertEqual(registered_keys(files, families, "HexerRP"), ["SHADOW_BOLT"])
        self.assertEqual(make_rp_command("HexerRP", "SPELL_LOCK", keys), "/wrp spell_lock")
        self.assertEqual(make_rp_command("HexerRP", "SHADOW_BOLT", keys), "/wrp shadow_bolt")
        with self.assertRaises(ValueError):
            make_macro("HexerRP", "Zaubersperre", "SPELL_LOCK", keys)
        row = {"addon":"HexerRP", "spell":"Zaubersperre", "key":"SPELL_LOCK"}
        with self.assertRaises(ValueError):
            export_macros([row], "HexerRP", files, {"HexerRP":"/wrp"})
        self.assertEqual(row["key"], "SPELL_LOCK")  # no migration
        for key in ("UNKNOWN", "SHADOW_BOLT\n/yell"):
            with self.assertRaises(ValueError):
                make_rp_command("HexerRP", key, keys)
        with self.assertRaises(ValueError):
            make_rp_command("HexerRP", "SPELL_LOCK", keys, {"HexerRP":"/wrp\n/cast x"})

    def test_mage_historical_and_generic_pools(self):
        commands = {"MagierRP": "/mrp"}
        for key in ("DETECT_MAGIC","FROST_BLAST","FELFIRE","PORTAL_DALARAN"):
            self.assertEqual(make_rp_command("MagierRP", key, [key], commands), "/mrp " + key.lower())
            with self.assertRaises(ValueError):
                make_macro("MagierRP", "Client name", key, [key], commands)
        for key in ("CREATE_MANA_GEM","PORTAL","TELEPORT"):
            self.assertTrue(classify_key("MagierRP", key).allows_cast)
            self.assertIn("/mrp " + key.lower(), make_macro("MagierRP", "Manueller Name", key, [key], commands))

    def test_manual_unverified_mappings_remain_usable(self):
        self.assertEqual(make_macro("HexerRP", "Dunkler Pakt", "DARK_PACT", ["DARK_PACT"]),
                         "#showtooltip Dunkler Pakt\n/cast Dunkler Pakt\n/wrp dark_pact")
        self.assertEqual(make_macro("HexerRP", "Custom", "CUSTOM", ["CUSTOM"]),
                         "#showtooltip Custom\n/cast Custom\n/wrp custom")


if __name__ == "__main__":
    unittest.main()
