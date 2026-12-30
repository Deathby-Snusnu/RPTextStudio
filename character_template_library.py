"""Private, app-local reusable style and lore-profile templates.

Templates are unbound snapshots, not live references to characters. There is
no SavedVariables, credential, relationship-address-book or network access.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace
import json
import os
from pathlib import Path
import tempfile
import unicodedata

from character_profiles import (
    CharacterProfile, CharacterStyle, ProfileError, FORMAT as PROFILE_FORMAT,
    SCHEMA as PROFILE_SCHEMA, MAX_BYTES as PROFILE_MAX_BYTES,
    validate_profile, parse_profile, serialize_profile, _check_directory,
    _profile_lock, _unique_pairs,
)
from character_texts import _safe_path
from wow_installations import settings_path

LIBRARY_FORMAT = "rptextstudio-template-library"
STYLE_FORMAT = "rptextstudio-style-template"
SCHEMA = 1
MAX_TEMPLATES = 128
MAX_LIBRARY_BYTES = 4 * 1024 * 1024
MAX_TEMPLATE_BYTES = PROFILE_MAX_BYTES


@dataclass(frozen=True)
class StyleTemplate:
    name: str
    style: CharacterStyle
    speech: str = ""


@dataclass(frozen=True)
class ProfileTemplate:
    name: str
    profile: CharacterProfile


Template = StyleTemplate | ProfileTemplate


@dataclass(frozen=True)
class LibrarySnapshot:
    entries: tuple[Template, ...] = ()
    raw: bytes | None = None


# Starting points only: no character identity, class, names or lore.
BUILTIN_STYLES = (
    StyleTemplate("Ausgewogen", CharacterStyle()),
    StyleTemplate("Rustikal", CharacterStyle(70, 65, 30, 45, 50, 45),
                  "Bodenständig, kernig und herzlich. Anschauliche Vergleiche aus dem Handwerk; kurze, natürliche Sätze."),
    StyleTemplate("Episch", CharacterStyle(20, 15, 85, 65, 15, 55),
                  "Würdevoll und bildhaft, mit einem Gefühl für Verantwortung und große Taten. Pathos gezielt einsetzen."),
    StyleTemplate("Sarkastisch", CharacterStyle(75, 25, 20, 40, 90, 30),
                  "Trockener Humor, unerwartete Wendungen und freundliche Sticheleien. Nicht jede Zeile muss eine Pointe sein."),
    StyleTemplate("Naturverbunden", CharacterStyle(35, 15, 55, 60, 15, 75),
                  "Aufmerksam und ruhig; Bilder von Wind, Boden, Jahreszeiten und Tieren. Auch einfache Alltagssprache verwenden."),
)


def name_key(name: str) -> str:
    return unicodedata.normalize("NFKC", name).strip().casefold()


def validate_template(entry: Template) -> None:
    if type(entry) not in (StyleTemplate, ProfileTemplate):
        raise ProfileError("Ungültige Vorlage.")
    name = entry.name
    if (type(name) is not str or not name.strip() or name != name.strip() or len(name) > 80
            or any(unicodedata.category(c) in {"Cc", "Cs", "Cf"} for c in name)):
        raise ProfileError("Vorlagenname: 1 bis 80 Zeichen, ohne Rand-Leerzeichen oder Steuerzeichen.")
    if type(entry) is StyleTemplate:
        validate_profile(CharacterProfile("Stilvorlage", speech=entry.speech, style=entry.style))
    else:
        validate_profile(entry.profile)


def validate_entries(entries: tuple[Template, ...]) -> None:
    if type(entries) is not tuple or len(entries) > MAX_TEMPLATES:
        raise ProfileError(f"Maximal {MAX_TEMPLATES} eigene Vorlagen.")
    seen = {name_key(entry.name) for entry in BUILTIN_STYLES}
    for entry in entries:
        validate_template(entry)
        key = name_key(entry.name)
        if key in seen:
            raise ProfileError("Vorlagenname bereits vergeben (auch eingebaute Stile).")
        seen.add(key)


def from_draft(name: str, draft: CharacterProfile, *, style_only: bool,
               include_speech: bool = False) -> Template:
    # A style capture does not require the other profile fields to be valid,
    # and never copies them.
    entry = (StyleTemplate(name, draft.style, draft.speech if include_speech else "")
             if style_only else ProfileTemplate(name, draft))
    validate_template(entry)
    return entry


def apply_template(draft: CharacterProfile, entry: Template, *, include_speech: bool = False,
                   keep_name: bool = True) -> CharacterProfile:
    """Pure draft transformation; no storage or client modifications."""
    validate_template(entry)
    if type(entry) is StyleTemplate:
        return replace(draft, style=entry.style,
                       speech=entry.speech if include_speech else draft.speech)
    return replace(entry.profile, name=draft.name) if keep_name else entry.profile


def _json(raw: bytes, limit: int):
    if type(raw) is not bytes or len(raw) > limit:
        raise ProfileError("Vorlagendatei ist zu groß oder nicht lesbar.")
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_pairs)
    except ProfileError:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ProfileError("Ungültige JSON-Vorlagendatei.") from exc


def _encode(data, limit: int) -> bytes:
    raw = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    if len(raw) > limit:
        raise ProfileError("Vorlagendatei ist zu groß.")
    return raw


def _style(data) -> CharacterStyle:
    if type(data) is not dict or set(data) != {f.name for f in fields(CharacterStyle)}:
        raise ProfileError("Unbekannte oder fehlende Stilregler.")
    return CharacterStyle(**data)


def _entry_data(entry: Template):
    if type(entry) is StyleTemplate:
        return {"kind": "style", "name": entry.name, "style": asdict(entry.style), "speech": entry.speech}
    return {"kind": "profile", "name": entry.name, "profile": asdict(entry.profile)}


def _entry(data) -> Template:
    if type(data) is not dict:
        raise ProfileError("Ungültiger Vorlageneintrag.")
    if data.get("kind") == "style" and set(data) == {"kind", "name", "style", "speech"}:
        entry = StyleTemplate(data["name"], _style(data["style"]), data["speech"])
    elif data.get("kind") == "profile" and set(data) == {"kind", "name", "profile"}:
        profile = parse_profile(_encode({"format": PROFILE_FORMAT, "schema": PROFILE_SCHEMA,
                                         "profile": data["profile"]}, MAX_TEMPLATE_BYTES))
        entry = ProfileTemplate(data["name"], profile)
    else:
        raise ProfileError("Unbekannte oder fehlende Vorlagenfelder.")
    validate_template(entry)
    return entry


def encode_library(entries: tuple[Template, ...]) -> bytes:
    validate_entries(entries)
    return _encode({"format": LIBRARY_FORMAT, "schema": SCHEMA,
                    "entries": [_entry_data(entry) for entry in entries]}, MAX_LIBRARY_BYTES)


def decode_library(raw: bytes) -> tuple[Template, ...]:
    data = _json(raw, MAX_LIBRARY_BYTES)
    if (type(data) is not dict or set(data) != {"format", "schema", "entries"}
            or data["format"] != LIBRARY_FORMAT or type(data["schema"]) is not int
            or data["schema"] != SCHEMA or type(data["entries"]) is not list
            or len(data["entries"]) > MAX_TEMPLATES):
        raise ProfileError("Unbekannte oder ungültige Vorlagenbibliothek.")
    try:
        entries = tuple(_entry(item) for item in data["entries"])
        validate_entries(entries)
    except (UnicodeError, ValueError, RecursionError, TypeError) as exc:
        if isinstance(exc, ProfileError):
            raise
        raise ProfileError("Ungültiger Vorlageneintrag.") from exc
    return entries


def serialize_template(entry: Template) -> bytes:
    """Portable style JSON or the existing portable character-profile JSON."""
    validate_template(entry)
    if type(entry) is ProfileTemplate:
        return serialize_profile(entry.profile)
    return _encode({"format": STYLE_FORMAT, "schema": SCHEMA,
                    "name": entry.name, "style": asdict(entry.style), "speech": entry.speech},
                   MAX_TEMPLATE_BYTES)


def parse_template(raw: bytes) -> Template:
    data = _json(raw, MAX_TEMPLATE_BYTES)
    if type(data) is dict and data.get("format") == PROFILE_FORMAT:
        profile = parse_profile(raw)
        # A profile RP name may have 120 characters; the library label is
        # only a suggested, independent name, and must be explicitly chosen.
        name = "".join(c for c in profile.name if unicodedata.category(c) not in {"Cc", "Cs", "Cf"})
        return ProfileTemplate(name.strip()[:80].strip() or "Importiertes Profil", profile)
    if (type(data) is not dict or set(data) != {"format", "schema", "name", "style", "speech"}
            or data["format"] != STYLE_FORMAT or type(data["schema"]) is not int
            or data["schema"] != SCHEMA):
        raise ProfileError("Keine unterstützte Stil- oder Charakterprofildatei.")
    entry = StyleTemplate(data["name"], _style(data["style"]), data["speech"])
    validate_template(entry)
    return entry


def library_path(directory: Path | None = None) -> Path:
    return ((Path(directory) / "template_library.json") if directory is not None
            else settings_path().with_name("character_template_library.json")).absolute()


def _read(path: Path, limit: int) -> bytes | None:
    if not _check_directory(path.parent):
        return None
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not _safe_path(path, directory=False) or info.st_nlink != 1:
        raise ProfileError("Vorlagendatei ist keine lokale, unverlinkte Datei.")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ProfileError("Vorlagendatei ist zu groß.")
    return raw


def read_template_file(path: Path) -> Template:
    path = Path(path).absolute()
    if path.suffix.casefold() != ".json":
        raise ProfileError("Bitte eine JSON-Vorlagendatei auswählen.")
    raw = _read(path, MAX_TEMPLATE_BYTES)
    if raw is None:
        raise ProfileError("Vorlagendatei nicht gefunden.")
    return parse_template(raw)


def write_template_file(path: Path, entry: Template) -> None:
    path = Path(path).absolute()
    raw = serialize_template(entry)
    if path.suffix.casefold() != ".json" or not _check_directory(path.parent):
        raise ProfileError("Bitte eine neue lokale JSON-Datei auswählen.")
    created = False
    try:
        with path.open("xb") as stream:
            created = True
            stream.write(raw)
            stream.flush()
    except OSError:
        if created:
            path.unlink(missing_ok=True)
        raise


def load_library(directory: Path | None = None) -> LibrarySnapshot:
    raw = _read(library_path(directory), MAX_LIBRARY_BYTES)
    return LibrarySnapshot(decode_library(raw) if raw is not None else (), raw)


def save_library(entries: tuple[Template, ...], expected: LibrarySnapshot,
                 directory: Path | None = None) -> LibrarySnapshot:
    if type(expected) is not LibrarySnapshot:
        raise ProfileError("Vorlagenbibliothek wurde nicht eingelesen.")
    raw = encode_library(entries)
    path = library_path(directory)
    with _profile_lock(path):
        if _read(path, MAX_LIBRARY_BYTES) != expected.raw:
            raise ProfileError("Bibliothek wurde inzwischen geändert. Bitte neu einlesen.")
        if raw == expected.raw:
            return expected
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", prefix=".template-", suffix=".tmp",
                                             dir=path.parent, delete=False) as stream:
                temp = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            if _read(path, MAX_LIBRARY_BYTES) != expected.raw:
                raise ProfileError("Bibliothek wurde inzwischen geändert. Bitte neu einlesen.")
            temp.replace(path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
    return LibrarySnapshot(entries, raw)
