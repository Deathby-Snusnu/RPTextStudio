"""Portable, bounded RP character packages. No local identities or credentials.

The file is data, never Lua to execute. The only persisted game settings
supported by this format are personal text priority and known output locales.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path

from character_contacts import MAX_CONTACTS, load_book
from character_profiles import (
    CharacterProfile, ProfileError, parse_profile, serialize_profile, load_profile,
)
from character_relationships import RelatedCharacter, _name_key, related_payload
from character_text_edit import validate_entries
from character_text_priority import read_priority, runtime_supported
from character_text_transfer import (
    Bundle, SCHEMA as BUNDLE_SCHEMA, _parse_db, export_bundle, parse_bundle,
)
from character_texts import (
    ADDONS, LOCALES, MAX_BYTES, Character, CharacterDataError, PersonalPool,
    _safe_path, personal_file, read_personal_bytes,
)

FORMAT = "rptextstudio-character-package"
SCHEMA = 1
MAX_PACKAGE_BYTES = 24 * 1024 * 1024
LANGUAGE_FIELD = "outputLanguage"


@dataclass(frozen=True)
class AddonPackage:
    addon: str
    pools: tuple[PersonalPool, ...] | None = None
    priority: int | None = None
    output_language: str | None = None


@dataclass(frozen=True)
class CharacterPackage:
    profile: CharacterProfile | None = None
    contacts: tuple[RelatedCharacter, ...] | None = None
    addons: tuple[AddonPackage, ...] = ()


@dataclass(frozen=True)
class PackageScan:
    package: CharacterPackage
    warnings: tuple[str, ...]


def _pairs(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise CharacterDataError("Doppelte JSON-Felder im Charakterpaket.")
        data[key] = value
    return data


def _json_bytes(data):
    try:
        # Compact nested objects keep large multilingual packages bounded.
        return (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise CharacterDataError("Ungültige JSON-Paketdaten.") from exc


def _contact_data(item):
    return {"name": item.name, "relationship": item.relationship, "fields": dict(item.fields)}


def validate_contacts(contacts, subject=None):
    if type(contacts) is not tuple or len(contacts) > MAX_CONTACTS:
        raise CharacterDataError("Zu viele Bezugspersonen im Charakterpaket.")
    seen = set()
    for item in contacts:
        try:
            related_payload((item,), subject_name=subject)
        except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
            raise CharacterDataError(f"Ungültige Bezugsperson: {exc}") from exc
        name = _name_key(item.name)
        if name in seen:
            raise CharacterDataError("Doppelter RP-Name im Charakterpaket.")
        seen.add(name)


def _bundle_data(addon, pools):
    return {"schema": BUNDLE_SCHEMA, "addon": addon,
            "pools": [{"locale": p.locale, "key": p.key, "context": p.context,
                       "entries": list(p.entries)} for p in pools]}


def _validate_pools(addon, pools):
    if type(pools) is not tuple or any(type(p) is not PersonalPool or type(p.entries) is not tuple for p in pools):
        raise CharacterDataError("Ungültige persönliche Pools im Charakterpaket.")
    raw = _json_bytes(_bundle_data(addon, pools))
    if len(raw) > MAX_BYTES:
        raise CharacterDataError("AddOn-Sammlung im Paket ist zu groß.")
    parsed = parse_bundle(raw)
    # The standalone collection format intentionally has a compatibility
    # subset. For package writes enforce the key-specific runtime rules too.
    for pool in parsed.pools:
        validate_entries(addon, pool.context, pool.entries, key=pool.key)
    return parsed.pools


def validate_package(package):
    if type(package) is not CharacterPackage or type(package.addons) is not tuple:
        raise CharacterDataError("Ungültiges Charakterpaket.")
    if package.profile is not None:
        serialize_profile(package.profile)
    if package.contacts is not None:
        validate_contacts(package.contacts, package.profile.name if package.profile else None)
    if len(package.addons) > len(ADDONS):
        raise CharacterDataError("Zu viele AddOns im Charakterpaket.")
    seen = set()
    for entry in package.addons:
        if type(entry) is not AddonPackage or entry.addon not in ADDONS or entry.addon in seen:
            raise CharacterDataError("Unbekanntes oder doppeltes AddOn im Charakterpaket.")
        seen.add(entry.addon)
        if entry.pools is not None:
            _validate_pools(entry.addon, entry.pools)
        if entry.priority is not None and (type(entry.priority) is not int or not 0 <= entry.priority <= 100):
            raise CharacterDataError("Ungültige Textpriorität im Charakterpaket.")
        if entry.output_language is not None and entry.output_language not in LOCALES:
            raise CharacterDataError("Unbekannte Ausgabesprache im Charakterpaket.")
        if entry.pools is None and entry.priority is None and entry.output_language is None:
            raise CharacterDataError("Leerer AddOn-Eintrag im Charakterpaket.")


def encode_package(package):
    validate_package(package)
    data = {
        "format": FORMAT, "schema": SCHEMA,
        "profile": json.loads(serialize_profile(package.profile)) if package.profile is not None else None,
        "contacts": [_contact_data(item) for item in package.contacts] if package.contacts is not None else None,
        "addons": [{"addon": e.addon, "pools": _bundle_data(e.addon, e.pools)["pools"] if e.pools is not None else None,
                    "priority": e.priority, "output_language": e.output_language} for e in package.addons],
    }
    raw = _json_bytes(data)
    if len(raw) > MAX_PACKAGE_BYTES:
        raise CharacterDataError("Charakterpaket ist zu groß.")
    return raw


def decode_package(raw):
    if type(raw) is not bytes or len(raw) > MAX_PACKAGE_BYTES:
        raise CharacterDataError("Charakterpaket ist zu groß oder nicht lesbar.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_pairs)
        if (type(data) is not dict or set(data) != {"format", "schema", "profile", "contacts", "addons"}
                or data["format"] != FORMAT or type(data["schema"]) is not int or data["schema"] != SCHEMA
                or type(data["addons"]) is not list or len(data["addons"]) > len(ADDONS)):
            raise CharacterDataError("Unbekanntes Charakterpaketformat.")
        profile = parse_profile(_json_bytes(data["profile"])) if data["profile"] is not None else None
        contacts = None
        if data["contacts"] is not None:
            if type(data["contacts"]) is not list or len(data["contacts"]) > MAX_CONTACTS:
                raise CharacterDataError("Ungültige Bezugspersonen im Charakterpaket.")
            contacts = []
            for item in data["contacts"]:
                if type(item) is not dict or set(item) != {"name", "relationship", "fields"} or type(item["fields"]) is not dict:
                    raise CharacterDataError("Unbekannte oder fehlende Beziehungsfelder.")
                contacts.append(RelatedCharacter(item["name"], item["relationship"], tuple(item["fields"].items())))
            contacts = tuple(contacts)
        addons = []
        for entry in data["addons"]:
            if (type(entry) is not dict or set(entry) != {"addon", "pools", "priority", "output_language"}
                    or type(entry["addon"]) is not str or entry["addon"] not in ADDONS):
                raise CharacterDataError("Ungültiger AddOn-Eintrag im Charakterpaket.")
            addon = entry["addon"]
            pools = None
            if entry["pools"] is not None:
                pools = parse_bundle(_json_bytes({"schema": BUNDLE_SCHEMA, "addon": addon, "pools": entry["pools"]})).pools
            addons.append(AddonPackage(addon, pools, entry["priority"], entry["output_language"]))
        package = CharacterPackage(profile, contacts, tuple(addons))
        validate_package(package)
        return package
    except CharacterDataError:
        raise
    except (ValueError, UnicodeError, TypeError, RecursionError) as exc:
        raise CharacterDataError(f"Ungültiges Charakterpaket: {exc}") from exc


def read_package(path):
    path = Path(path).absolute()
    if path.suffix.casefold() != ".json" or not _safe_path(path, directory=False) or path.lstat().st_nlink != 1:
        raise CharacterDataError("Bitte eine lokale, unverlinkte JSON-Paketdatei auswählen.")
    with path.open("rb") as stream:
        return decode_package(stream.read(MAX_PACKAGE_BYTES + 1))


def write_package(path, package):
    path = Path(path).absolute()
    raw = encode_package(package)
    if path.suffix.casefold() != ".json" or not _safe_path(path.parent, directory=True):
        raise CharacterDataError("Bitte eine neue lokale JSON-Datei auswählen.")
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


def read_package_personal_bytes(character, addon):
    """Package paths must be local and not hardlinked to another inventory."""
    path = personal_file(character, addon)
    def check_link_count():
        try:
            if path.lstat().st_nlink != 1:
                raise CharacterDataError("SavedVariables-Datei ist verlinkt.")
        except FileNotFoundError:
            pass
    check_link_count()
    raw = read_personal_bytes(character, addon)
    check_link_count()
    return raw


def scan_character(character: Character, directory=None):
    """Read only explicitly selected character. Report skipped components."""
    personal_file(character, ADDONS[0])
    warnings = []
    profile = None
    contacts = None
    try:
        profile = load_profile(character, directory).profile
    except (OSError, ProfileError):
        warnings.append("Profil nicht sicher auswertbar; Profil und Bezugspersonen ausgelassen.")
    else:
        try:
            book = load_book(character, directory, subject_name=profile.name if profile else character.name)
            contacts = tuple(c.related for c in book.book.contacts) or None
            if contacts is not None:
                validate_contacts(contacts, profile.name if profile else character.name)
        except (OSError, ValueError):
            contacts = None
            warnings.append("Bezugspersonen nicht sicher auswertbar; ausgelassen.")
    addons = []
    for addon in ADDONS:
        try:
            snapshot = read_package_personal_bytes(character, addon)
            if snapshot is None:
                continue
            _, _, db = _parse_db(snapshot, addon)
        except (OSError, CharacterDataError, RecursionError):
            warnings.append(f"{addon}: SavedVariables nicht sicher auswertbar; ausgelassen.")
            continue
        pools = priority = language = None
        try:
            pools = _validate_pools(addon, parse_bundle(export_bundle(snapshot, addon)).pools) or None
        except (OSError, CharacterDataError, RecursionError):
            warnings.append(f"{addon}: persönliche Texte nicht vollständig übertragbar; Texte ausgelassen.")
        value = read_priority(snapshot, addon)
        if value.state == "valid" or (value.state == "default" and runtime_supported(character.client_root, addon)):
            priority = value.value
        elif value.state == "invalid":
            warnings.append(f"{addon}: ungültige Priorität; ausgelassen.")
        language = db.get(LANGUAGE_FIELD)
        if language not in LOCALES:
            if language is not None:
                warnings.append(f"{addon}: unbekannte Ausgabesprache; ausgelassen.")
            language = None
        try:
            if read_package_personal_bytes(character, addon) != snapshot:
                raise CharacterDataError("Datei geändert.")
        except (OSError, CharacterDataError):
            warnings.append(f"{addon}: während des Einlesens geändert; ausgelassen.")
            continue
        if pools is not None or priority is not None or language is not None:
            addons.append(AddonPackage(addon, pools, priority, language))
    package = CharacterPackage(profile, contacts, tuple(addons))
    validate_package(package)
    return PackageScan(package, tuple(warnings))


@dataclass(frozen=True)
class Component:
    kind: str
    addon: str
    value: object

    @property
    def identity(self):
        return self.kind, self.addon

    @property
    def label(self):
        return {"profile": "Charakterprofil", "contacts": "Bezugspersonen",
                "pools": "Persönliche Texte", "priority": "Textpriorität",
                "output_language": "Ausgabesprache"}[self.kind]

    @property
    def description(self):
        if self.kind == "profile":
            return self.value.name
        if self.kind == "contacts":
            return f"{len(self.value)} Personen"
        if self.kind == "pools":
            locales = ", ".join(l for l in LOCALES if any(p.locale == l for p in self.value))
            return f"{len(self.value)} Pools · {sum(len(p.entries) for p in self.value)} Varianten · {locales}"
        return f"{self.value} %" if self.kind == "priority" else self.value


def components(package):
    rows = []
    if package.profile is not None:
        rows.append(Component("profile", "", package.profile))
    if package.contacts:
        rows.append(Component("contacts", "", package.contacts))
    for entry in package.addons:
        for kind in ("pools", "priority", "output_language"):
            value = getattr(entry, kind)
            if value is not None and (kind != "pools" or value):
                rows.append(Component(kind, entry.addon, value))
    return tuple(rows)


def subset_package(package, identities):
    chosen = set(identities)
    available = {c.identity for c in components(package)}
    if not chosen or not chosen <= available:
        raise CharacterDataError("Bitte gültige Paketbestandteile auswählen.")
    addons = []
    for entry in package.addons:
        parts = {kind: getattr(entry, kind) if (kind, entry.addon) in chosen else None
                 for kind in ("pools", "priority", "output_language")}
        if any(value is not None for value in parts.values()):
            addons.append(AddonPackage(entry.addon, **parts))
    return CharacterPackage(package.profile if ("profile", "") in chosen else None,
                            package.contacts if ("contacts", "") in chosen else None,
                            tuple(addons))


def component_preview(component):
    if component.kind == "profile":
        data = asdict(component.value)
    elif component.kind == "contacts":
        data = [_contact_data(item) for item in component.value]
    elif component.kind == "pools":
        data = _bundle_data(component.addon, component.value)["pools"]
    else:
        return str(component.value)
    return json.dumps(data, ensure_ascii=False, indent=2)
