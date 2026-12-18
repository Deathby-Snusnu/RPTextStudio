"""Read-only inventory of literal editor sources; never executes Lua."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from collections import Counter, defaultdict
import csv
from io import StringIO

from addon_catalog import load_catalog
from source_index import source_index
from spell_key_classification import canonical_spell_key, classify_key
from spell_registry_import import LANGS, visible_keys


@dataclass(frozen=True)
class Source:
    path: Path
    key: tuple[str, ...]
    role: str
    count: int


@dataclass(frozen=True)
class InventoryRow:
    addon: str
    key: str
    category: str
    reason: str
    registered: bool | None
    ids: tuple[int, ...]
    visible: tuple[str, ...]
    loaded: tuple[str, ...]
    counts: tuple[int, ...]
    sources: tuple[Source, ...]

    @property
    def missing(self):
        """Missing visible text only in languages with loaded literal sources."""
        return tuple(lang for lang in self.loaded if lang not in self.visible)

    @property
    def unavailable(self):
        return tuple(lang for lang in LANGS if lang not in self.loaded)


@dataclass(frozen=True)
class ClassSummary:
    addon: str
    pool_counts: tuple[int, ...]
    text_counts: tuple[int, ...]
    loaded: tuple[str, ...]
    registered: int | None
    fully_visible: int | None


@dataclass(frozen=True)
class Inventory:
    summaries: tuple[ClassSummary, ...]
    rows: tuple[InventoryRow, ...]
    registry_loaded: bool


def build_inventory(files, families=None, changes=None):
    """Snapshot all supported class sources including unsaved edits.

    The totals count each parsed source pool once (aliases do not create
    extra copies). Source associations are advisory; visibility matches the
    macro manager's nonempty literal candidates. A source may supply more
    than one runtime pool; inherited and dynamically generated content is
    intentionally not evaluated. Missing source languages aren't proof of
    missing in-game text.
    """
    addons = sorted(entry.id for entry in load_catalog() if entry.classes)
    snapshot = {}
    totals = defaultdict(Counter)
    loaded = defaultdict(set)
    for path, pools in files.items():
        path = Path(path)
        lang = path.parent.name
        if (len(path.parts) < 4 or lang not in LANGS or
                path.parent.parent.name != "locales"):
            continue
        addon = path.parent.parent.parent.name
        if addon not in addons:
            continue
        overrides = (changes or {}).get(path, {})
        edited = {key: replace(pool, entries=list(overrides[key]))
                  if key in overrides else pool for key, pool in pools.items()}
        snapshot[path] = edited
        if edited:
            loaded[addon].add(lang)
        totals[addon, lang]["pools"] += len(edited)
        totals[addon, lang]["texts"] += sum(len(pool.entries) for pool in edited.values())

    index = source_index(snapshot)
    associated = defaultdict(list)
    for (addon, key), references in index.items():
        identity = (addon, canonical_spell_key(addon, key))
        for path, pool_key, role in references:
            associated[identity].append(Source(path, pool_key, role, len(snapshot[path][pool_key].entries)))
    visible_by_lang = visible_keys(snapshot, set(addons))
    visible = defaultdict(set)
    for (addon, lang), keys in visible_by_lang.items():
        for key in keys:
            visible[addon, canonical_spell_key(addon, key)].add(lang)
    registry = {(family.addon, family.key): family for family in families or ()
                if family.addon in addons}
    identities = sorted(set(registry) | set(associated) | set(visible))
    rows = []
    for addon, key in identities:
        identity = (addon, key)
        family = registry.get(identity)
        status = None if families is None else family is not None
        classification = classify_key(addon, key, registered=bool(status))
        sources = tuple(sorted(associated.get(identity, []), key=lambda s: (s.path, s.key, s.role)))
        counts = tuple(sum(source.count for source in sources if source.path.parent.name == lang)
                       for lang in LANGS)
        rows.append(InventoryRow(addon, key, classification.label, classification.reason,
                                 status, family.ids + family.variants if family else (),
                                 tuple(lang for lang in LANGS if lang in visible[identity]),
                                 tuple(lang for lang in LANGS if lang in loaded[addon]),
                                 counts, sources))
    summaries = tuple(ClassSummary(
        addon,
        tuple(totals[addon, lang]["pools"] for lang in LANGS),
        tuple(totals[addon, lang]["texts"] for lang in LANGS),
        tuple(lang for lang in LANGS if lang in loaded[addon]),
        None if families is None else sum(row.addon == addon and row.registered is True for row in rows),
        None if families is None else sum(row.addon == addon and row.registered is True
                                          and row.visible == LANGS for row in rows))
        for addon in addons)
    return Inventory(summaries, tuple(rows), families is not None)


def filter_rows(inventory, addon="", query="", mode="all"):
    """Modes: all, registered, nonregistered, gaps (loaded language only)."""
    if mode not in {"all", "registered", "nonregistered", "gaps"}:
        raise ValueError("Unbekannter Inventurfilter.")
    query = query.strip().casefold()
    return tuple(row for row in inventory.rows
                 if (not addon or row.addon == addon)
                 and (not query or query in row.key.casefold() or query in row.category.casefold()
                      or query in " ".join(map(str, row.ids)))
                 and (mode == "all" or
                      (mode == "registered" and row.registered is True) or
                      (mode == "nonregistered" and row.registered is False) or
                      (mode == "gaps" and row.registered is True and bool(row.missing))))


def row_values(row):
    state = "Ja" if row.registered is True else "Nein" if row.registered is False else "—"
    return (row.addon, row.key, row.category, state,
            ", ".join(map(str, row.ids)),
            *(str(n) if lang in row.loaded else "—" for lang, n in zip(LANGS, row.counts)),
            ", ".join(row.visible), ", ".join(row.missing), ", ".join(row.unavailable))


HEADERS = ("AddOn", "RP-Schlüssel", "Kategorie", "Registry", "Zauber-IDs",
           "DE Quellenzeilen", "EN Quellenzeilen", "FR Quellenzeilen",
           "Sichtbare Textsprachen", "Nicht sichtbare Sprachen", "Nicht geladene Sprachen")


def export_csv(rows):
    """Semicolon-delimited UTF-8 table for the currently selected ability rows."""
    stream = StringIO(newline="")
    writer = csv.writer(stream, delimiter=";")
    writer.writerow(HEADERS)
    writer.writerows(row_values(row) for row in rows)
    return stream.getvalue()
