"""Read-only comparison and append-only transfer of evidenced local standard pools.

The catalog's conservative literal-source mapping is shared with the generation
workshop. No Lua execution, dynamic runtime evaluation or network request.
"""
from __future__ import annotations

from dataclasses import dataclass

from character_generation import GenerationError, discover_catalog
from character_text_edit import prepare_edit
from character_texts import (
    ADDONS, LOCALES, Character, CharacterDataError, PersonalPool,
    inventory_from_bytes, read_personal_bytes,
)


@dataclass(frozen=True)
class ComparisonRow:
    key: str
    context: str
    standard: PersonalPool | None
    personal: PersonalPool | None


@dataclass(frozen=True)
class Comparison:
    character: Character
    addon: str
    locale: str
    snapshot: bytes | None
    rows: tuple[ComparisonRow, ...]
    warnings: tuple[str, ...]
    personal_complete: bool


def compare_pools(character: Character, addon: str, locale: str,
                  snapshot: bytes | None) -> Comparison:
    if addon not in ADDONS or locale not in LOCALES:
        raise CharacterDataError("Unbekanntes AddOn oder unbekannte Sprache.")
    if read_personal_bytes(character, addon) != snapshot:
        raise CharacterDataError("Persönliche Datei wurde geändert. Bitte neu einlesen.")
    inventory = inventory_from_bytes(snapshot, addon)
    warnings = list(inventory.warnings)
    try:
        catalog = discover_catalog(character.client_root, addon, locale, include_sources=True)
        standard = {(p.key, p.context): p for p in catalog.source_pools}
        warnings.extend(catalog.warnings)
    except (GenerationError, OSError) as exc:
        warnings.append(f"Standardquellen nicht verfügbar: {exc}")
        standard = {}
    personal = {(p.key, p.context): p for p in inventory.pools if p.locale == locale}
    rows = tuple(ComparisonRow(key, context, standard.get((key, context)),
                               personal.get((key, context)))
                 for key, context in sorted(standard.keys() | personal.keys()))
    return Comparison(character, addon, locale, snapshot, rows, tuple(warnings),
                      not inventory.warnings)


def verify_standard(comparison: Comparison, row: ComparisonRow) -> None:
    """Reject stale or ambiguous source data before review and before saving."""
    if row not in comparison.rows or row.standard is None:
        raise CharacterDataError("Keine bestätigte Standardquelle für diesen Pool.")
    try:
        fresh = discover_catalog(comparison.character.client_root, comparison.addon,
                                 comparison.locale, include_sources=True)
    except (GenerationError, OSError) as exc:
        raise CharacterDataError("Standardquelle nicht mehr verfügbar. Bitte neu einlesen.") from exc
    if row.standard not in fresh.source_pools:
        raise CharacterDataError("Standardquelle wurde geändert oder ist nicht mehr eindeutig. Bitte neu einlesen.")


def prepare_append(comparison: Comparison, row: ComparisonRow, indices):
    """Prepare a reviewed single-pool edit, never replace existing variants.

    Indices refer to the displayed, independently reverified literal source.
    Exact duplicates are skipped. The normal editor validates every line,
    including placeholder/context rules, and guards the target snapshot.
    """
    verify_standard(comparison, row)
    selected = tuple(indices)
    if (not selected or any(type(i) is not int or not 0 <= i < len(row.standard.entries)
                            for i in selected)):
        raise CharacterDataError("Bitte gültige Standardvarianten auswählen.")
    before = row.personal.entries if row.personal else ()
    entries = list(before)
    seen = set(before)
    for i in sorted(set(selected)):
        line = row.standard.entries[i]
        if line not in seen:
            entries.append(line)
            seen.add(line)
    if tuple(entries) == before:
        raise CharacterDataError("Alle ausgewählten Varianten sind bereits persönlich vorhanden.")
    plan = prepare_edit(comparison.character, comparison.addon, comparison.locale,
                        row.key, row.context, comparison.snapshot, entries,
                        create_only=row.personal is None)
    if plan.before != before:
        raise CharacterDataError("Persönlicher Pool nicht eindeutig. Bitte neu einlesen.")
    return plan
