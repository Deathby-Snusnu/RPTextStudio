"""Portable localized personal RP bundles and selective backup recovery.

JSON never carries account, realm, character, or filesystem identity.
Each import/restore targets one explicitly selected character and AddOn;
only the localized personal branch can change, in a single transaction.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import json
import os
import re

from character_texts import (
    ADDONS, LOCALES, MAX_BYTES, MAX_DIRECTORY_ENTRIES, Character, CharacterDataError,
    PersonalPool, _LiteralParser, _safe_path, decode_saved_variables, personal_file,
    read_personal_bytes,
)
from character_text_edit import (
    CONTEXTS, _array_entries, _insert, _literal, _patch_source, _preview_diff, _remove,
    _save_verified_bytes, validate_entries, validate_key,
)

SCHEMA = 1
MAX_POOLS = 1500
MODES = ("missing", "replace")
BRANCH = "personalTextsByLocale"


@dataclass(frozen=True)
class Bundle:
    addon: str
    pools: tuple[PersonalPool, ...]


def _identity(pool):
    return pool.locale, pool.key, pool.context


def _index(pools):
    return {_identity(pool): pool.entries for pool in pools}


def _validate_bundle(bundle):
    if bundle.addon not in ADDONS or len(bundle.pools) > MAX_POOLS:
        raise CharacterDataError("Unbekanntes AddOn oder zu viele persönliche Pools.")
    seen = set()
    for pool in bundle.pools:
        if pool.locale not in LOCALES or pool.context not in CONTEXTS:
            raise CharacterDataError("Unbekannte Sprache oder unbekannter Textkontext.")
        validate_key(pool.key)
        if not pool.entries:
            raise CharacterDataError("Ein importierter Textpool darf nicht leer sein.")
        validate_entries(bundle.addon, pool.context, pool.entries)
        coord = _identity(pool)
        if coord in seen:
            raise CharacterDataError("Doppelter Textpool in der Sammlung.")
        seen.add(coord)


def _strict_pools(db, addon, *, validate_text=False):
    """Reject ambiguous branch/array shapes; never silently skip malformed pools."""
    if BRANCH not in db:
        return ()
    localized = db[BRANCH]
    if not isinstance(localized, dict):
        raise CharacterDataError("Persönliche Sprachsammlung ist keine Tabelle.")
    pools = []
    for locale, mapping in localized.items():
        if locale not in LOCALES or not isinstance(mapping, dict):
            raise CharacterDataError("Unbekannter oder nichtliteraler Sprachzweig.")
        for key, pool in mapping.items():
            validate_key(key)
            direct = _array_entries(pool, allow_contexts=True)
            if direct:
                pools.append(PersonalPool(locale, key, "direkt", direct))
            for context in ("ziel", "gruppe"):
                if context in pool:
                    values = _array_entries(pool[context])
                    if values:
                        pools.append(PersonalPool(locale, key, context, values))
    result = tuple(sorted(pools, key=_identity))
    if len(result) > MAX_POOLS:
        raise CharacterDataError("Zu viele persönliche Pools.")
    if validate_text:
        _validate_bundle(Bundle(addon, result))
    return result


def _parse_db(raw, addon, *, spans=False):
    if addon not in ADDONS:
        raise CharacterDataError("Unbekanntes RP-AddOn.")
    source = decode_saved_variables(raw)
    parser = _LiteralParser(source, capture_spans=spans)
    return source, parser, parser.parse(addon + "_CharacterDB")


def export_bundle(snapshot: bytes, addon: str) -> bytes:
    """Canonical JSON for all localized pools of the selected AddOn only."""
    _, _, db = _parse_db(snapshot, addon)
    bundle = Bundle(addon, _strict_pools(db, addon, validate_text=True))
    data = {"schema": SCHEMA, "addon": bundle.addon,
            "pools": [{"locale": p.locale, "key": p.key, "context": p.context,
                       "entries": list(p.entries)} for p in bundle.pools]}
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise CharacterDataError("Sammlung ist als JSON zu groß.")
    return raw


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CharacterDataError("Mehrdeutige doppelte JSON-Felder.")
        result[key] = value
    return result


def parse_bundle(raw: bytes) -> Bundle:
    if len(raw) > MAX_BYTES:
        raise CharacterDataError("Importdatei ist zu groß.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_pairs)
    except CharacterDataError:
        raise
    except (ValueError, RecursionError) as exc:
        raise CharacterDataError("Ungültige JSON-Sammlung.") from exc
    if (type(data) is not dict or set(data) != {"schema", "addon", "pools"}
            or type(data["schema"]) is not int or data["schema"] != SCHEMA
            or not isinstance(data["addon"], str) or type(data["pools"]) is not list
            or len(data["pools"]) > MAX_POOLS):
        raise CharacterDataError("Nicht unterstütztes Sammlungsformat.")
    pools = []
    for row in data["pools"]:
        if (type(row) is not dict or set(row) != {"locale", "key", "context", "entries"}
                or any(not isinstance(row[k], str) for k in ("locale", "key", "context"))
                or type(row["entries"]) is not list
                or any(not isinstance(x, str) for x in row["entries"])):
            raise CharacterDataError("Ungültiger Textpool in der Sammlung.")
        pools.append(PersonalPool(row["locale"], row["key"], row["context"], tuple(row["entries"])))
    bundle = Bundle(data["addon"], tuple(sorted(pools, key=_identity)))
    _validate_bundle(bundle)
    return bundle


def _limited_read(path, *, reject_hardlinks=False):
    if not _safe_path(path, directory=False):
        raise CharacterDataError("Datei ist nicht als lokale, unverlinkte Datei lesbar.")
    with path.open("rb") as stream:
        if reject_hardlinks:
            info = os.fstat(stream.fileno())
            path_info = path.lstat()
            if (info.st_nlink != 1 or path_info.st_nlink != 1
                    or (info.st_dev, info.st_ino) != (path_info.st_dev, path_info.st_ino)
                    or not _safe_path(path, directory=False)):
                raise CharacterDataError("Datei ist nicht als lokale, unverlinkte Datei lesbar.")
        raw = stream.read(MAX_BYTES + 1)
        if reject_hardlinks and os.fstat(stream.fileno()).st_nlink != 1:
            raise CharacterDataError("Datei ist nicht als lokale, unverlinkte Datei lesbar.")
    if len(raw) > MAX_BYTES:
        raise CharacterDataError("Datei ist zu groß.")
    return raw


def read_bundle(path: Path) -> Bundle:
    path = Path(path).absolute()
    if path.suffix.casefold() != ".json":
        raise CharacterDataError("Bitte eine JSON-Sammlung auswählen.")
    return parse_bundle(_limited_read(path))


def write_bundle(path: Path, raw: bytes) -> None:
    """Exclusive export; never overwrite existing files or follow links."""
    parse_bundle(raw)
    path = Path(path).absolute()
    if path.suffix.casefold() != ".json" or not _safe_path(path.parent, directory=True):
        raise CharacterDataError("Bitte eine neue lokale JSON-Datei auswählen.")
    # Exclusive creation rejects both existing ordinary files and symlinks.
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


def _field_map(table):
    return {f.key: f for f in table.fields}


def _tree_patch(parser, old, new, path=()):
    """Diff literal maps via spans, preserving unrelated existing field bytes."""
    if old == new:
        return []
    table = parser.tables[path]
    fields = _field_map(table)
    patches = []
    added = {key: value for key, value in new.items() if key not in old}
    if added:
        patches.append(_insert(table, added))
    for key, value in old.items():
        field = fields[key]
        if key not in new:
            patches.append(_remove(field))
        elif value != new[key]:
            if isinstance(value, dict) and isinstance(new[key], dict):
                patches.extend(_tree_patch(parser, value, new[key], path + (key,)))
            else:
                patches.append((field.value_start, field.value_end, _literal(new[key])))
    return patches


def _patched_bytes(snapshot, source, parser, old, new, addon):
    if old == new:
        return snapshot
    changed = _patch_source(source, _tree_patch(parser, old, new))
    raw = (b"\xef\xbb\xbf" if snapshot.startswith(b"\xef\xbb\xbf") else b"") + changed.encode("utf-8")
    _, _, checked = _parse_db(raw, addon)
    if checked != new:
        raise CharacterDataError("Nachprüfung fehlgeschlagen: Änderung betrifft weitere Daten.")
    return raw


@dataclass(frozen=True)
class PoolChange:
    """Display-only difference between two verified, localized personal pools."""
    locale: str
    key: str
    context: str
    before: tuple[str, ...] | None
    after: tuple[str, ...] | None

    @property
    def status(self):
        if self.before is None:
            return "Neu"
        if self.after is None:
            return "Entfernt"
        return "Ersetzt"


@dataclass(frozen=True)
class TransferPlan:
    character: Character
    addon: str
    original: bytes
    updated: bytes
    operation: str
    before: tuple[PersonalPool, ...]
    after: tuple[PersonalPool, ...]
    skipped: int = 0
    bundle: Bundle | None = None
    mode: str = ""
    backup_name: str = ""
    backup_raw: bytes | None = None

    @property
    def changed(self):
        return self.original != self.updated

    @property
    def placeholder_changed(self):
        a, b = _index(self.before), _index(self.after)
        def tokens(lines):
            return Counter(t for line in lines for t in re.findall(r"%[sp%]", line))
        return any(tokens(a.get(k, ())) != tokens(b.get(k, ())) for k in set(a) | set(b))

    @property
    def pool_changes(self) -> tuple[PoolChange, ...]:
        """Only actual differences; use the verified plan, never re-read files."""
        a, b = _index(self.before), _index(self.after)
        return tuple(PoolChange(*coord, a.get(coord), b.get(coord))
                     for coord in sorted(a.keys() | b.keys())
                     if a.get(coord) != b.get(coord))

    @property
    def review_description(self):
        a, b = _index(self.before), _index(self.after)
        created = len(b.keys() - a.keys())
        removed = len(a.keys() - b.keys())
        replaced = sum(a[k] != b[k] for k in a.keys() & b.keys())
        action = ("Import – nur fehlende Pools" if self.mode == "missing" else
                  "Import – passende Pools ersetzen") if self.operation == "import" else (
                  "Wiederherstellung nur persönlicher Sprachpools aus " + self.backup_name)
        summary = f"{action}\n{created} neu, {replaced} ersetzt, {removed} entfernt"
        if self.skipped:
            summary += f", {self.skipped} vorhandene Pools übersprungen"
        return summary

    def diff(self):
        return _preview_diff(self.original, self.updated, self.addon)


def _plan_import(character, addon, snapshot, bundle, mode):
    _validate_bundle(bundle)
    if bundle.addon != addon or mode not in MODES:
        raise CharacterDataError("Sammlung passt nicht zum ausgewählten AddOn oder Importmodus.")
    source, parser, old = _parse_db(snapshot, addon, spans=True)
    before = _strict_pools(old, addon)
    existing = _index(before)
    new = deepcopy(old)
    skipped = 0
    for pool in bundle.pools:
        if mode == "missing" and _identity(pool) in existing:
            skipped += 1
            continue
        target = new.setdefault(BRANCH, {}).setdefault(pool.locale, {}).setdefault(pool.key, {})
        values = dict(enumerate(pool.entries, 1))
        if pool.context == "direkt":
            for key in tuple(target):
                if type(key) is int:
                    del target[key]
            target.update(values)
        else:
            target[pool.context] = values
    after = _strict_pools(new, addon)
    updated = _patched_bytes(snapshot, source, parser, old, new, addon)
    if updated != snapshot:
        try:
            _validate_bundle(Bundle(addon, before))
        except CharacterDataError as exc:
            raise CharacterDataError(f"Import gesperrt: Sicherung wäre nicht wiederherstellbar: {exc}") from exc
    return TransferPlan(character, addon, snapshot, updated, "import", before, after,
                        skipped=skipped, bundle=bundle, mode=mode)


def _require_snapshot(character, addon, snapshot, *, read_snapshot=None):
    if snapshot is None:
        raise CharacterDataError("Keine SavedVariables-Datei. Charakter zuerst mit AddOn anmelden.")
    if (read_snapshot or read_personal_bytes)(character, addon) != snapshot:
        raise CharacterDataError("Datei wurde seit dem Einlesen geändert. Bitte neu einlesen.")


def prepare_import(character, addon, snapshot, bundle, *, mode="missing", read_snapshot=None):
    _require_snapshot(character, addon, snapshot, read_snapshot=read_snapshot)
    return _plan_import(character, addon, snapshot, bundle, mode)


def _backup_name(addon, name):
    return isinstance(name, str) and bool(re.fullmatch(
        re.escape(addon) + r"\.lua\.rptextstudio\.[A-Za-z0-9_-]+\.bak", name))


def list_backups(character: Character, addon: str) -> tuple[str, ...]:
    path = personal_file(character, addon)
    names = []
    for i, candidate in enumerate(path.parent.iterdir(), 1):
        if i > MAX_DIRECTORY_ENTRIES:
            raise CharacterDataError("Zu viele Dateien im Charakterordner.")
        if _backup_name(addon, candidate.name) and _safe_path(candidate, directory=False):
            info = candidate.stat()
            if info.st_nlink == 1:
                names.append((info.st_mtime_ns, candidate.name))
    return tuple(name for _, name in sorted(names, reverse=True))


def _read_backup(character, addon, name):
    path = personal_file(character, addon)
    if not _backup_name(addon, name):
        raise CharacterDataError("Sicherung gehört nicht zum gewählten AddOn.")
    return _limited_read(path.parent / name, reject_hardlinks=True)


def _plan_restore(character, addon, snapshot, name, backup):
    source, parser, old = _parse_db(snapshot, addon, spans=True)
    _, _, recovered = _parse_db(backup, addon)
    before = _strict_pools(old, addon)
    # Backups must contain a supported literal localized branch. Other
    # SavedVariables from the backup are deliberately never copied.
    after = _strict_pools(recovered, addon, validate_text=True)
    new = deepcopy(old)
    if BRANCH in recovered:
        new[BRANCH] = deepcopy(recovered[BRANCH])
    else:
        new.pop(BRANCH, None)
    updated = _patched_bytes(snapshot, source, parser, old, new, addon)
    if updated != snapshot:
        try:
            _validate_bundle(Bundle(addon, before))
        except CharacterDataError as exc:
            raise CharacterDataError(
                f"Wiederherstellung gesperrt: Neue Sicherung wäre nicht wiederherstellbar: {exc}"
            ) from exc
    return TransferPlan(character, addon, snapshot, updated, "restore", before, after,
                        backup_name=name, backup_raw=backup)


def prepare_restore(character, addon, snapshot, name):
    _require_snapshot(character, addon, snapshot)
    return _plan_restore(character, addon, snapshot, name, _read_backup(character, addon, name))


def apply_transfer(plan: TransferPlan, *, confirmed_closed: bool, read_snapshot=None):
    if not confirmed_closed:
        raise CharacterDataError("Bitte bestätigen, dass alle WoW-Clients geschlossen sind.")
    if plan.operation == "import" and plan.bundle is not None:
        checked = _plan_import(plan.character, plan.addon, plan.original, plan.bundle, plan.mode)
    elif plan.operation == "restore" and plan.backup_raw is not None:
        if _read_backup(plan.character, plan.addon, plan.backup_name) != plan.backup_raw:
            raise CharacterDataError("Sicherung wurde seit der Vorschau verändert.")
        checked = _plan_restore(plan.character, plan.addon, plan.original, plan.backup_name, plan.backup_raw)
    else:
        raise CharacterDataError("Unbekannte Änderungsvorschau.")
    if checked != plan:
        raise CharacterDataError("Änderungsvorschau ist nicht mehr konsistent.")
    return _save_verified_bytes(plan.character, plan.addon, plan.original, plan.updated,
                                confirmed_closed=confirmed_closed, read_snapshot=read_snapshot)
