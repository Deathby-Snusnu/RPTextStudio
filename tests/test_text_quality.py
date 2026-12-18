"""Non-destructive source parity and duplicate review contracts."""
import csv
from collections import Counter
from io import StringIO
import os
from pathlib import Path
import unittest

from lua_text import parse_pools
from text_quality import build_quality_report, export_quality_csv, filter_findings, normalized_text


def texts(addon, lang, body, file="Texts.lua"):
    path = Path(addon, "locales", lang, file)
    return path, parse_pools(f'addon.localeData.{lang}.texts = {{ {body} }}')


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.de, pools = texts("KriegerRP", "deDE",
            'CHARGE={gruppe={"Gleich"," Gleich ","*Gleich*","=1+1"}, ziel={"Gleich"}}, '
            'TAUNT={gruppe={"Gleich"}}, REND={gruppe={"Nur DE"}}')
        self.files = dict([(self.de, pools),
            texts("KriegerRP", "enUS", 'CHARGE={gruppe={"Same"},ziel={"Same"}}, TAUNT={gruppe={"Other"}}'),
            texts("MagierRP", "deDE", 'FIREBALL={gruppe={"Gleich"}}'),
            texts("KriegerRP", "frFR", 'CHARGE={gruppe={"Même"},ziel={"Même"}},TAUNT={gruppe={"Autre"}}')])

    def test_exact_source_parity_and_count_difference(self):
        report = build_quality_report(self.files)
        self.assertEqual(report.pool_count,11)
        self.assertEqual(report.text_count,14)
        gaps = filter_findings(report,kind="missing_pool")
        self.assertEqual(len(gaps),1)
        self.assertIn("REND",gaps[0].subject)
        self.assertEqual(gaps[0].languages,("enUS","frFR"))
        unequal = filter_findings(report,kind="count_difference")
        self.assertEqual(len(unequal),1)
        self.assertIn("deDE: 4",unequal[0].detail)
        unavailable = filter_findings(report,kind="unloaded_language")
        self.assertEqual(len(unavailable),1)
        self.assertEqual(unavailable[0].addons,("MagierRP",))
        self.assertEqual(unavailable[0].languages,("enUS","frFR"))
        self.assertFalse(any(f.addons == ("MagierRP",) for f in gaps))

    def test_duplicate_groups_distinguish_ability_reuse_and_local_duplication(self):
        report = build_quality_report(self.files)
        within = filter_findings(report,kind="within_pool")
        self.assertEqual(len(within),1)
        self.assertEqual([x.index for x in within[0].locations],[0,1])
        self.assertEqual([x.text for x in within[0].locations],["Gleich"," Gleich "])
        cross_key = filter_findings(report,kind="across_keys")
        self.assertEqual(len(cross_key),1)
        self.assertIn("CHARGE",cross_key[0].detail)
        self.assertIn("TAUNT",cross_key[0].detail)
        shared = filter_findings(report,kind="across_pools")
        self.assertEqual({f.languages for f in shared},{("enUS",),("frFR",)})
        cross_addon = filter_findings(report,kind="across_addons",addon="MagierRP")
        self.assertEqual(len(cross_addon),1)
        self.assertEqual(cross_addon[0].addons,("KriegerRP","MagierRP"))
        self.assertFalse(filter_findings(report,query="*Gleich*",kind="within_pool"))

    def test_draft_changes_can_remove_duplicate_without_mutation(self):
        key = ("localeData","deDE","texts","CHARGE","gruppe")
        orig = self.files[self.de][key].entries[:]
        report = build_quality_report(self.files,{self.de:{key:["Neu","*Gleich*"]}})
        self.assertFalse(filter_findings(report,kind="within_pool"))
        self.assertEqual(self.files[self.de][key].entries,orig)
        self.assertEqual(report.text_count,12)

    def test_same_language_only_and_normalization(self):
        self.assertEqual(normalized_text("  Cafe\u0301\t! "), "Café !")
        self.assertNotEqual(normalized_text("Hallo"),normalized_text("hallo"))
        self.assertNotEqual(normalized_text("*Hallo*"),normalized_text("Hallo"))
        self.assertNotEqual(normalized_text("Hallo %s"),normalized_text("Hallo %p"))
        report = build_quality_report(dict([
            texts("KriegerRP","deDE",'CHARGE={gruppe={"same"}}'),
            texts("KriegerRP","enUS",'CHARGE={gruppe={"same"}}'),
            texts("KriegerRP","frFR",'CHARGE={gruppe={"same"}}'),
        ]))
        self.assertEqual(report.findings,())

    def test_ambient_expansion_and_core_included(self):
        paths = {
            Path("JaegerRP/locales/deDE/Ambient.lua"):parse_pools(
                'addon.localeData.deDE.ambient={CAMP={"Zelt","Zelt"}}'),
            Path("JaegerRP/locales/enUS/Ambient.lua"):parse_pools(
                'addon.localeData.enUS.ambient={CAMP={"Camp"}}'),
            Path("JaegerRP/locales/deDE/VoicesExpansion.lua"):parse_pools(
                'local root = addon.localeData.deDE\nlocal individual = { AIMED_SHOT = {"Einfall"} }\n'
                'for key, lines in pairs(individual) do add(root.texts[key].gruppe,lines) end'),
            Path("RPChatMod/locales/deDE/General.lua"):parse_pools(
                'addon.localeData.deDE.generalTexts={HELLO={gruppe={"Hallo","Hallo"}}}'),
        }
        report = build_quality_report(paths)
        self.assertEqual(report.addons,("JaegerRP","RPChatMod"))
        self.assertEqual(report.pool_count,4)
        self.assertEqual(len(filter_findings(report,kind="within_pool")),2)
        self.assertEqual(len(filter_findings(report,kind="missing_pool",query="AIMED_SHOT")),1)

    def test_csv_retains_locations_and_neutralizes_formulas(self):
        report = build_quality_report(dict([
            texts("HexerRP","deDE",'FEAR={gruppe={"=1+1","=1+1"}}')
        ]))
        findings = filter_findings(report,kind="within_pool")
        rows = list(csv.reader(StringIO(export_quality_csv(findings)),delimiter=";"))
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[1][3],"'=1+1")
        self.assertEqual(rows[1][-1],"'=1+1")
        self.assertEqual([r[-2] for r in rows[1:]],["1","2"])
        self.assertIn("Texts.lua",rows[1][-3])
        self.assertNotIn("FEAR",export_quality_csv(()))

    def test_pinned_sources(self):
        root = os.environ.get("RP_QUALITY_FIXTURE")
        if not root:
            self.skipTest("Pinned source fixture not configured")
        files = {path:parse_pools(path.read_text(encoding="utf-8-sig"))
                 for path in Path(root).glob("*/locales/*/*.lua")
                 if path.parent.name in ("deDE","enUS","frFR")}
        report = build_quality_report(files)
        self.assertEqual(len(report.addons),10)
        self.assertIn("RPChatMod",report.addons)
        self.assertEqual((report.pool_count,report.text_count),(11304,35203))
        expected = {"missing_pool":74,"count_difference":565,"within_pool":1,
                    "across_keys":33,"across_pools":1370,"across_addons":8}
        self.assertEqual(Counter(f.kind for f in report.findings),expected)
        duplicate = filter_findings(report,kind="within_pool")
        self.assertEqual(duplicate[0].addons,("JaegerRP",))
        self.assertEqual(duplicate[0].locations[0].key[-1],"CAMP")

if __name__ == "__main__":
    unittest.main()
