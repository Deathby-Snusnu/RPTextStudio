"""Source-only MusicRP and CreativeVoices catalogue and single-literal editor.

Recognises the authored shapes used by the nine class addons. Never executes Lua
or modifies runtime configuration. Unknown data statements block writes to that
file; the executable tail is not interpreted.
"""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import csv
from dataclasses import dataclass, replace
from io import StringIO
import os
from pathlib import Path
import re
import shutil
import tempfile

from lua_text import Token, lex, decode_string, encode_string, ParseError
from project_paths import addons_root
from spell_registry_import import LANGS

KINDS = {
    "base": "MusicRP · Grundpool",
    "append": "MusicRP · Ergänzung",
    "bonus": "MusicRP · Bonusmotiv",
    "creative": "CreativeVoices (ohne Musikbezug)",
}
KEY = re.compile(r"[A-Z][A-Z0-9_]*")
LANG_SET = set(LANGS)


@dataclass(frozen=True)
class Voice:
    path: Path
    kind: str
    lang: str
    key: str
    section: str
    motif: str
    text: str
    start: int
    end: int
    line: int
    metadata: tuple[tuple[str, str], ...] = ()

    @property
    def addon(self):
        return self.path.parent.parent.name

    @property
    def artist(self):
        return dict(self.metadata).get("artist", "")

    @property
    def song(self):
        return dict(self.metadata).get("song", "")


@dataclass(frozen=True)
class VoiceFile:
    path: Path
    raw: bytes
    voices: tuple[Voice, ...]
    warnings: tuple[str, ...]


def _decode(token):
    # The current corpus uses ordinary quoted UTF-8 literals. Do not silently
    # reinterpret decimal/hex/Unicode escapes or unknown Lua escapes.
    if token.kind != "string":
        raise ValueError("kein einfaches Stringliteral")
    if any(match.group(1) not in "abfnrtv\\\"'"
           for match in re.finditer(r"\\(.)", token.value[1:-1], flags=re.S)):
        raise ValueError("nicht unterstützte Lua-Escape-Sequenz")
    return decode_string(token.value)


class _Reader:
    def __init__(self, path, source):
        self.path, self.source, self.ts = path, source, lex(source)
        self.i = 0

    def val(self):
        return self.ts[self.i].value if self.i < len(self.ts) else None

    def take(self, expected=None, kind=None):
        if self.i >= len(self.ts):
            raise ValueError("unerwartetes Dateiende")
        t = self.ts[self.i]
        if (expected is not None and t.value != expected) or (kind and t.kind != kind):
            raise ValueError(f"erwartet: {expected or kind}")
        self.i += 1
        return t

    def dotted(self):
        fields = [self.take(kind="ident").value]
        while self.val() == ".":
            self.take(".")
            fields.append(self.take(kind="ident").value)
        return tuple(fields)

    def table(self, depth=0):
        if depth > 8:
            raise ValueError("zu tiefe Literalstruktur")
        self.take("{")
        items, fields = [], {}
        while self.val() != "}":
            if self.val() == "{":
                raise ValueError("unbenanntes Untertableau")
            if self.i >= len(self.ts):
                raise ValueError("unvollständige Tabelle")
            t = self.ts[self.i]
            if t.kind == "string" and not fields:
                _decode(t)
                items.append(self.take(kind="string"))
            elif t.kind == "ident" and not items:
                name = self.take(kind="ident").value
                self.take("=")
                if name in fields:
                    raise ValueError("doppeltes Tabellenfeld")
                if self.val() == "{":
                    fields[name] = self.table(depth + 1)
                else:
                    value = self.take(kind="string")
                    _decode(value)
                    fields[name] = value
            else:
                raise ValueError("gemischte oder dynamische Tabelle")
            if self.val() in (",", ";"):
                self.take()
            elif self.val() != "}":
                raise ValueError("fehlender Tabellen-Trenner")
        self.take("}")
        return items if items else fields

    def statement_end(self):
        if self.i == len(self.ts):
            return
        prev, nxt = self.ts[self.i - 1], self.ts[self.i]
        if "\n" not in self.source[prev.end:nxt.start] or nxt.kind != "ident":
            raise ValueError("nicht unterstütztes Statement-Ende")
        if nxt.value in {"and", "or"}:
            raise ValueError("dynamischer Ausdruck")

    def voices(self, kind, lang, key, section, motif, entries):
        if lang not in LANG_SET or not KEY.fullmatch(key) or not isinstance(entries, list):
            raise ValueError("unbekannter Sprach-/Schlüssel-/Listenaufbau")
        return [Voice(self.path, kind, lang, key, section, motif, _decode(t),
                      t.start, t.end, self.source.count("\n", 0, t.start) + 1)
                for t in entries]

    def base(self, lang, key, table):
        if isinstance(table, list):
            return self.voices("base", lang, key, "Liste", "", table)
        if not table or not set(table) <= {"gruppe", "ziel"}:
            raise ValueError("unbekannte Ziel-/Gruppenstruktur")
        return [voice for section, entries in table.items()
                for voice in self.voices("base", lang, key, section, "", entries)]


def _reference(fields):
    if not isinstance(fields, dict) or not all(isinstance(t, Token) for t in fields.values()):
        raise ValueError("unbekannter Metadatenaufbau")
    if not {"artist", "song"} <= fields.keys():
        raise ValueError("Künstler oder Titel fehlt")
    return tuple((name, _decode(t)) for name, t in fields.items())


def parse_voice_file(path, raw):
    """Parse only known literal statements, preserving each exact source span."""
    path = Path(path)
    try:
        # Keep BOM and CRLF offsets intact. UTF-8 BOM is restored on write.
        source = raw.decode("utf-8-sig")
        r = _Reader(path, source)
        rows, warnings, refs, bonuses = [], [], {}, {}
        active_bonus = None
        extra_counts = Counter()
        seen_base, seen_bonus, init_bonus, init_roots = set(), set(), set(), set()
        r.take("local"); r.take("_"); r.take(","); r.take("addon"); r.take("=")
        for _ in range(3):
            r.take(".")
        r.statement_end()
        if path.name == "CreativeVoices.lua":
            r.take("local"); r.take("entries"); r.take("=")
            entries = r.table()
            r.statement_end()
            for key, translations in entries.items():
                for lang, texts in translations.items():
                    rows.extend(r.voices("creative", lang, key, "Liste", "", texts))
            if r.val() not in ("for", None):
                raise ValueError("unbekannter CreativeVoices-Programmteil")
        else:
            while r.val() is not None and r.val() != "function":
                start = r.i
                try:
                    fields = r.dotted()
                    if fields == ("table", "insert"):
                        r.take("(")
                        target = r.dotted()
                        r.take(",")
                        t = r.take(kind="string")
                        r.take(")")
                        if len(target) != 4 or target[:2] != ("addon", "musicRP"):
                            raise ValueError("unbekanntes Ergänzungsziel")
                        if target[2:] not in seen_base:
                            raise ValueError("Ergänzung ohne Grundpool")
                        new = r.voices("append", target[2], target[3], "Liste", "", [t])
                    else:
                        bonus_append = r.val() == "["
                        if bonus_append:
                            r.take("["); r.take("#")
                            if r.dotted() != fields:
                                raise ValueError("abweichendes Bonusziel")
                            r.take("+"); r.take("1"); r.take("]")
                        r.take("=")
                        new = []
                        if fields in (("addon", "musicRP"), ("addon", "musicRPBonus")):
                            value = r.table()
                            if (fields in init_roots or set(value) != LANG_SET
                                    or any(value.values())):
                                raise ValueError("unbekannte Initialisierung")
                            init_roots.add(fields)
                        elif fields[:2] == ("addon", "musicRPReferences") and len(fields) in (2, 3):
                            value = r.table()
                            if len(fields) == 3:
                                value = {fields[2]: value}
                            elif fields in init_roots:
                                raise ValueError("mehrfache Referenzinitialisierung")
                            else:
                                init_roots.add(fields)
                            for key, ref in value.items():
                                if key in refs:
                                    raise ValueError("mehrfache Referenz")
                                refs[key] = _reference(ref)
                        elif fields[:2] == ("addon", "musicRPBonusReferences") and len(fields) in (2, 3):
                            value = r.table()
                            if len(fields) == 3:
                                active_bonus = fields[2]
                                if active_bonus in bonuses:
                                    raise ValueError("mehrfaches Bonusmotiv")
                                bonuses[active_bonus] = _reference(value)
                            elif value or fields in init_roots:
                                raise ValueError("unbekannte Bonusreferenzinitialisierung")
                            else:
                                init_roots.add(fields)
                        elif len(fields) == 4 and fields[:2] == ("addon", "musicRP") and not bonus_append:
                            lang, key = fields[2:]
                            if (lang, key) in seen_base:
                                raise ValueError("mehrfache Grundpoolzuweisung")
                            new = r.base(lang, key, r.table())
                            seen_base.add((lang, key))
                        elif len(fields) == 4 and fields[:2] == ("addon", "musicRPBonus"):
                            lang, key = fields[2:]
                            if bonus_append:
                                if (lang, key) not in init_bonus:
                                    raise ValueError("Bonuspool nicht initialisiert")
                                if (active_bonus and dict(bonuses[active_bonus]).get("key") == key
                                        and (active_bonus, lang) not in seen_bonus):
                                    motif = active_bonus
                                    seen_bonus.add((motif, lang))
                                else:
                                    # Additional bonus pairs without their own reference;
                                    # never attach the preceding motif's artist/song.
                                    extra_counts[lang, key] += 1
                                    motif = f"Zusatz {extra_counts[lang, key]} (ohne Referenz)"
                                new = r.voices("bonus", lang, key, "gruppe", motif, r.table())
                            else:
                                if r.dotted() != fields:
                                    raise ValueError("abweichende Bonusinitialisierung")
                                r.take("or")
                                if r.table():
                                    raise ValueError("nichtleere Bonusinitialisierung")
                                init_bonus.add((lang, key))
                        else:
                            raise ValueError("unbekanntes Datenstatement")
                    r.statement_end()
                    rows.extend(new)
                except (ValueError, TypeError, AttributeError) as exc:
                    line = source.count("\n", 0, r.ts[start].start) + 1
                    warnings.append(f"Zeile {line}: {exc}")
                    # Never guess offsets after an unsupported statement.
                    break
            rows = [replace(v, metadata=(bonuses.get(v.motif, ()) if v.kind == "bonus"
                                        else refs.get(v.key, ()))) for v in rows]
            for v in rows:
                if not v.metadata and v.kind != "bonus":
                    warnings.append(f"Zeile {v.line}: Referenz für {v.key} nicht sichtbar")
                    break
        if not rows:
            warnings.append("Keine unterstützten Textliterale gefunden.")
        return VoiceFile(path, raw, tuple(rows), tuple(warnings))
    except (ValueError, UnicodeError, ParseError, AttributeError, TypeError) as exc:
        return VoiceFile(path, raw, (), (str(exc),))


def load_voice_files(root):
    directory = addons_root(Path(root))
    result = []
    for name in ("MusicRP.lua", "CreativeVoices.lua"):
        for path in sorted(directory.glob(f"*/music/{name}")):
            try:
                result.append(parse_voice_file(path, path.read_bytes()))
            except OSError as exc:
                result.append(VoiceFile(path, b"", (), (str(exc),)))
    return tuple(result)


def filter_voices(files, addon="", lang="", kind="", query=""):
    needle = query.strip().casefold()
    return tuple(v for file in files for v in file.voices
                 if (not addon or v.addon == addon)
                 and (not lang or v.lang == lang)
                 and (not kind or v.kind == kind)
                 and (not needle or needle in " ".join((v.key, v.text, v.section, v.motif,
                        *(value for _, value in v.metadata))).casefold()))


def language_counts(files, voice):
    """Visible source variants for the same key and motif, not translations."""
    return Counter(v.lang for f in files for v in f.voices
                   if (v.addon, v.key, v.motif, v.kind == "creative") ==
                      (voice.addon, voice.key, voice.motif, voice.kind == "creative"))


def export_voices_csv(voices):
    out = StringIO(newline="")
    writer = csv.writer(out, delimiter=";")
    writer.writerow(("AddOn", "Quelle", "Art", "Sprache", "RP-Schlüssel", "Pool",
                     "Motiv", "Künstler", "Titel", "Thema", "Rasse", "Zeile", "Text"))
    for v in voices:
        metadata = dict(v.metadata)
        fields = (v.addon, v.path.name, KINDS[v.kind], v.lang, v.key, v.section,
                  v.motif, v.artist, v.song, metadata.get("theme", ""), metadata.get("race", ""),
                  str(v.line), v.text)
        writer.writerow(["'" + s if s.lstrip().startswith(("=", "+", "-", "@"))
                         or s.startswith(("\r", "\n", "\t")) else s for s in fields])
    return out.getvalue()


def _placeholders(text):
    if "%" in re.sub(r"%(?:%|s|p)", "", text):
        raise ValueError("Nicht unterstützter %-Platzhalter.")
    return Counter(re.findall(r"%(?:%|s|p)", text))


def replacement(file, voice, text):
    """Return edited bytes; preserve every byte outside the selected literal."""
    if file.warnings or voice not in file.voices:
        raise ValueError("Quelle nicht eindeutig oder unvollständig erkannt.")
    if not text.strip() or any(ord(c) < 32 or ord(c) == 127 for c in text):
        raise ValueError("Ein nichtleerer, einzeiliger Text ist erforderlich.")
    if text.startswith("/") or text.strip().startswith("/"):
        raise ValueError("RP-Text statt Slash-Befehl eingeben.")
    if _placeholders(text) != _placeholders(voice.text):
        raise ValueError("Platzhalter müssen unverändert bleiben.")
    if (text.startswith("*"), text.endswith("*")) != (voice.text.startswith("*"), voice.text.endswith("*")):
        raise ValueError("Die /say- bzw. *Emote*-Kennzeichnung muss erhalten bleiben.")
    if text == voice.text:
        return file.raw
    source = file.raw.decode("utf-8-sig")
    changed = source[:voice.start] + encode_string(text) + source[voice.end:]
    data = (b"\xef\xbb\xbf" if file.raw.startswith(b"\xef\xbb\xbf") else b"") + changed.encode("utf-8")
    checked = parse_voice_file(file.path, data)
    expected = [(v.kind, v.lang, v.key, v.section, v.motif, v.metadata,
                 text if v == voice else v.text) for v in file.voices]
    actual = [(v.kind, v.lang, v.key, v.section, v.motif, v.metadata, v.text) for v in checked.voices]
    if checked.warnings or expected != actual:
        raise ValueError("Nachprüfung der Quelldatei fehlgeschlagen.")
    return data


@contextmanager
def _voice_file_lock(path):
    with path.with_name(f".{path.name}.lock").open("a+b") as stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def save_voice(file, voice, text):
    """Explicit, single-file save with stale-source check and unique backup."""
    data = replacement(file, voice, text)
    with _voice_file_lock(file.path):
        return _save_voice_locked(file, data)


def _save_voice_locked(file, data):
    path = file.path
    if path.is_symlink() or path.read_bytes() != file.raw:
        raise ValueError("Quelldatei wurde außerhalb des Managers geändert. Neu laden.")
    if data == file.raw:
        return None
    with tempfile.NamedTemporaryFile(prefix=path.name + ".", suffix=".bak",
                                     dir=path.parent, delete=False) as backup:
        backup.write(file.raw)
        backup_path = Path(backup.name)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(prefix=path.name + ".", suffix=".tmp",
                                         dir=path.parent, delete=False) as output:
            tmp = Path(output.name)
            output.write(data)
        shutil.copymode(path, tmp)
        if path.read_bytes() != file.raw:
            raise ValueError("Quelldatei wurde während des Speicherns geändert. Neu laden.")
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return backup_path
