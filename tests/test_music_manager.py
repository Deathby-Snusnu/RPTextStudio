"""Conservative source contracts and all nine pinned class fixtures."""
from collections import Counter
import csv
from io import StringIO
import multiprocessing
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from music_manager import (parse_voice_file, load_voice_files, filter_voices,
                           export_voices_csv, language_counts, replacement, save_voice)


HEADER = 'local _, addon = ...\n'
BASE = HEADER + '''addon.musicRP = {deDE={}, enUS={}, frFR={}}
addon.musicRPReferences = {FIREBALL={artist="Metallica",song="Fuel"}}
addon.musicRP.deDE.FIREBALL = {gruppe={"Glut", "*winkt*"},ziel={"%s, Feuer!"}}
addon.musicRP.enUS.FIREBALL = {"Fire", "*waves*"}
addon.musicRP.frFR.FIREBALL = {"Feu", "*salue*"}
table.insert(addon.musicRP.enUS.FIREBALL, "Spark")
function addon.ChooseMusicText(key)
    return nil
end
'''
BONUS = HEADER + '''addon.musicRP = {deDE={}, enUS={}, frFR={}}
addon.musicRPReferences = {}
addon.musicRPBonus = {deDE={}, enUS={}, frFR={}}
addon.musicRPBonusReferences = {}
addon.musicRPBonusReferences.M01 = {key="FIRE",artist="Band",song="Song"}
addon.musicRPBonus.deDE.FIRE = addon.musicRPBonus.deDE.FIRE or {}
addon.musicRPBonus.deDE.FIRE[#addon.musicRPBonus.deDE.FIRE+1] = {"Erster", "*winkt*"}
addon.musicRPBonus.deDE.FIRE[#addon.musicRPBonus.deDE.FIRE+1] = {"Zweiter", "*nickt*"}
addon.musicRPBonusReferences.M02 = {key="FIRE",artist="Andere",song="Song 2"}
addon.musicRPBonus.frFR.FIRE = addon.musicRPBonus.frFR.FIRE or {}
addon.musicRPBonus.frFR.FIRE[#addon.musicRPBonus.frFR.FIRE+1] = {"Feu", "*salue*"}
'''
CREATIVE = HEADER + '''local entries = {
    FIREBALL={deDE={"Glut"},enUS={"Fire"},frFR={"Feu"}},
}
for key, translations in pairs(entries) do
end
'''


def _concurrent_save(path, text, started, done, results, ready=None, release=None):
    source = parse_voice_file(path, BASE.encode())
    original_replace = os.replace

    def paused_replace(src, dst):
        ready.set()
        if not release.wait(10):
            raise TimeoutError("Timed out waiting to replace the source")
        original_replace(src, dst)

    try:
        started.set()
        if ready is not None:
            with patch("music_manager.os.replace", side_effect=paused_replace):
                save_voice(source, source.voices[0], text)
        else:
            save_voice(source, source.voices[0], text)
        results.put((text, "saved"))
    except Exception as exc:
        results.put((text, type(exc).__name__))
    finally:
        done.set()


class MusicManagerTests(unittest.TestCase):
    def parse(self, source=BASE, name="MusicRP.lua"):
        return parse_voice_file(Path("MagierRP/music", name), source.encode("utf-8"))

    def test_literal_shapes_and_search(self):
        f = self.parse()
        self.assertFalse(f.warnings)
        self.assertEqual(len(f.voices), 8)
        self.assertEqual(Counter(v.kind for v in f.voices), {"base": 7, "append": 1})
        self.assertEqual([v.text for v in filter_voices([f], lang="enUS", query="metallica")],
                         ["Fire", "*waves*", "Spark"])
        self.assertEqual(language_counts([f], f.voices[0]), {"deDE": 3, "enUS": 3, "frFR": 2})
        self.assertEqual(f.voices[2].section, "ziel")

    def test_bonus_metadata_and_unlabelled_extras(self):
        f = self.parse(BONUS)
        self.assertFalse(f.warnings)
        self.assertEqual([(v.motif, v.artist) for v in f.voices[::2]],
                         [("M01", "Band"), ("Zusatz 1 (ohne Referenz)", ""), ("M02", "Andere")])
        self.assertEqual(len(filter_voices([f], query="Andere")), 2)

    def test_creative_not_music(self):
        f = self.parse(CREATIVE, "CreativeVoices.lua")
        self.assertFalse(f.warnings)
        self.assertEqual(len(f.voices), 3)
        self.assertTrue(all(v.kind == "creative" and not v.metadata for v in f.voices))

    def test_exact_literal_replacement_with_bom_crlf_and_escaping(self):
        raw = b"\xef\xbb\xbf" + BASE.replace("\n", "\r\n").encode()
        f = parse_voice_file(Path("MagierRP/music/MusicRP.lua"), raw)
        voice = f.voices[2]
        text = '%s, "Glut" und \\Feuer!'
        result = replacement(f, voice, text)
        self.assertEqual(result, raw.replace(b'"%s, Feuer!"', b'"%s, \\"Glut\\" und \\\\Feuer!"'))
        self.assertEqual(parse_voice_file(f.path, result).voices[2].text, text)
        self.assertEqual(replacement(f, voice, voice.text), raw)

    def test_reject_invalid_or_changed_semantics(self):
        f = self.parse()
        for value in ("Feuer!", "%s %s Feuer", "%q %s", "%s\nFeuer", "/say %s", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replacement(f, f.voices[2], value)
        with self.assertRaises(ValueError):
            replacement(f, f.voices[1], "ohne Sterne")
        # Unsupported expression prior to the runtime tail is never edited.
        unsafe = self.parse(BASE.replace('table.insert(addon.musicRP.enUS.FIREBALL, "Spark")',
                                         'table.insert(addon.musicRP.enUS.FIREBALL, "Spark" .. suffix)'))
        self.assertTrue(unsafe.warnings)
        with self.assertRaises(ValueError):
            replacement(unsafe, unsafe.voices[0], "Neuer Text")

    def test_comments_and_dynamic_escapes(self):
        good = self.parse(BASE.replace('table.insert', '-- table.insert(fake, "x")\ntable.insert', 1))
        self.assertEqual(len(good.voices), 8)
        bad = self.parse(BASE.replace('"Glut"', r'"Glut\x21"'))
        self.assertTrue(bad.warnings)

    def test_backup_stale_and_atomic_save(self):
        with TemporaryDirectory() as temp:
            path = Path(temp, "MagierRP", "music", "MusicRP.lua")
            path.parent.mkdir(parents=True)
            path.write_bytes(BASE.encode())
            f = load_voice_files(Path(temp))[0]
            self.assertIsNone(save_voice(f, f.voices[0], f.voices[0].text))
            backup = save_voice(f, f.voices[0], "Funken")
            self.assertEqual(backup.read_bytes(), BASE.encode())
            self.assertEqual(load_voice_files(Path(temp))[0].voices[0].text, "Funken")
            with self.assertRaises(ValueError):
                save_voice(f, f.voices[0], "Alt")
            self.assertEqual(len(list(path.parent.glob("*.bak"))), 1)
            self.assertFalse(list(path.parent.glob("*.tmp")))

    def test_concurrent_saves_reject_stale_snapshot(self):
        with TemporaryDirectory() as temp:
            path = Path(temp, "MusicRP.lua")
            path.write_bytes(BASE.encode())
            ctx = multiprocessing.get_context("spawn")
            ready, release = ctx.Event(), ctx.Event()
            started1, started2 = ctx.Event(), ctx.Event()
            done1, done2 = ctx.Event(), ctx.Event()
            results = ctx.Queue()
            first = ctx.Process(target=_concurrent_save,
                                args=(path, "Funken", started1, done1, results, ready, release))
            second = ctx.Process(target=_concurrent_save,
                                 args=(path, "Flamme", started2, done2, results))
            first.start()
            try:
                self.assertTrue(ready.wait(10))
                second.start()
                self.assertTrue(started2.wait(10))
                self.assertFalse(done2.wait(1), "second save bypassed the first writer's lock")
            finally:
                release.set()
                first.join(10)
                if second.pid is not None:
                    second.join(10)
                for process in (first, second):
                    if process.is_alive():
                        process.terminate()
                        process.join()
            self.assertEqual(first.exitcode, 0)
            self.assertEqual(second.exitcode, 0)
            self.assertCountEqual([results.get(timeout=5), results.get(timeout=5)],
                                  [("Funken", "saved"), ("Flamme", "ValueError")])
            self.assertEqual(parse_voice_file(path, path.read_bytes()).voices[0].text, "Funken")
            backups = list(path.parent.glob("*.bak"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), BASE.encode())

    def test_csv_formula_neutralized(self):
        f = self.parse(BASE.replace('"Glut"', '"=1+1"'))
        row = list(csv.reader(StringIO(export_voices_csv(f.voices)), delimiter=";"))[1]
        self.assertEqual(row[-1], "'=1+1")
        self.assertEqual(row[7:9], ["Metallica", "Fuel"])

    def test_all_nine_pinned_sources(self):
        root = os.environ.get("RP_MUSIC_FIXTURE")
        if not root:
            self.skipTest("RP_MUSIC_FIXTURE nicht gesetzt")
        files = load_voice_files(Path(root))
        self.assertEqual(len(files), 13)
        self.assertTrue(all(not f.warnings for f in files), [(f.path, f.warnings) for f in files])
        rows = [v for f in files for v in f.voices]
        self.assertEqual(len({v.addon for v in rows}), 9)
        self.assertEqual(Counter(v.kind for v in rows),
                         {"base": 399, "append": 108, "bonus": 132, "creative": 132})
        self.assertEqual(Counter(v.lang for v in rows), {"deDE": 257, "enUS": 257, "frFR": 257})
        self.assertEqual(len({v.artist for v in rows if v.artist}), 16)
        self.assertEqual(len({(v.artist, v.song) for v in rows if v.artist}), 35)
        self.assertEqual(len([v for v in rows if v.kind == "bonus" and not v.metadata]), 12)
        # Reparse a prospective edit for each kind in each real source file.
        for f in files:
            for kind in set(v.kind for v in f.voices):
                v = next(v for v in f.voices if v.kind == kind)
                edit = v.text[:-1] + " Test.*" if v.text.endswith("*") else v.text + " Test."
                with self.subTest(file=f.path, kind=kind):
                    self.assertNotEqual(replacement(f, v, edit), f.raw)
