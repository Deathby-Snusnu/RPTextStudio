"""Read-only, evidence-based inventory for a single selected character.

Source coverage is intentionally limited to the proven generation catalog.
Counts describe stored variants, not effective runtime selection probabilities.
"""
from __future__ import annotations

from dataclasses import dataclass

from character_generation import GenerationError, discover_catalog
from character_texts import (
    ADDONS, LEGACY, LOCALES, Character, CharacterDataError, PersonalPool,
    _safe_path, inventory_from_bytes, personal_file, read_personal_bytes,
)

PRESENT = "present"
PERSONAL_ONLY = "personal_only"
MISSING = "missing"
NO_FILE = "no_file"
UNKNOWN = "unknown"
PARTIAL = "partial"
OLD = "legacy"
STATUS_LABELS = {
    PRESENT: "Eigene + Standard",
    PERSONAL_ONLY: "Eigene · Standard nicht bestätigt",
    MISSING: "Eigene fehlen",
    NO_FILE: "Keine SavedVariables-Datei",
    UNKNOWN: "Persönlicher Bestand unklar",
    PARTIAL: "Eigene gefunden · Teilbestand",
    OLD: "Sprachunabhängiger Altbestand",
}


@dataclass(frozen=True)
class InventoryRow:
    addon: str
    locale: str
    key: str
    context: str
    standard: PersonalPool | None
    personal: PersonalPool | None
    status: str
    personal_complete: bool

    @property
    def identity(self):
        return self.addon, self.locale, self.key, self.context

    @property
    def standard_count(self):
        return str(len(self.standard.entries)) if self.standard else "–"

    @property
    def personal_count(self):
        if self.personal:
            count = str(len(self.personal.entries))
            return count if self.personal_complete else "≥ " + count
        return "0" if self.personal_complete else "?"


@dataclass(frozen=True)
class AddonState:
    addon: str
    installed: bool
    saved_state: str
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class CharacterInventory:
    rows: tuple[InventoryRow, ...]
    addons: tuple[AddonState, ...]
    warnings: tuple[str, ...]


def build_inventory(character: Character) -> CharacterInventory:
    # Validate the selected scope once before probing any filenames.
    personal_file(character, ADDONS[0])
    root = character.client_root / "Interface" / "AddOns"
    local_root = _safe_path(root, directory=True)
    global_warnings = () if local_root else (
        "AddOns-Ordner fehlt oder ist nicht lokal lesbar; Standardquellen nicht bestätigt.",
    )
    rows, addons = [], []
    for addon in ADDONS:
        base = root / addon
        installed = local_root and _safe_path(base, directory=True)
        warnings = []
        source_present = installed
        if local_root and not installed:
            # lstat only under the verified parent; never enter a linked AddOn.
            try:
                base.lstat()
            except FileNotFoundError:
                pass
            except OSError:
                source_present = True
            else:
                source_present = True
            if source_present:
                warnings.append("Installationsordner nicht als lokaler Ordner lesbar.")
        inventory = None
        snapshot = None
        try:
            snapshot = read_personal_bytes(character, addon)
            if snapshot is None and not source_present:
                continue  # no local evidence of relevance to this character
            inventory = inventory_from_bytes(snapshot, addon)
        except (OSError, CharacterDataError, RecursionError):
            saved_state = "unreadable"
            warnings.append("SavedVariables-Datei nicht sicher auswertbar.")
        else:
            saved_state = ("absent" if not inventory.present else
                           "partial" if inventory.warnings else "complete")
            warnings.extend(inventory.warnings)

        standard = {}
        if installed:
            for locale in LOCALES:
                try:
                    catalog = discover_catalog(character.client_root, addon, locale,
                                               include_sources=True)
                except (GenerationError, OSError, RecursionError):
                    warnings.append(f"{locale}: Standardquelle nicht verfügbar.")
                    continue
                warnings.extend(f"{locale}: {warning}" for warning in catalog.warnings)
                if not catalog.source_pools:
                    warnings.append(f"{locale}: keine eindeutig zugeordneten Standardpools.")
                standard.update({(p.locale, p.key, p.context): p for p in catalog.source_pools})
        elif not source_present:
            warnings.append("AddOn nicht lokal installiert; Standardquellen nicht bestätigt.")

        # A concurrent SavedVariables change invalidates all personal counts
        # for this AddOn, rather than reporting false gaps from a stale read.
        if inventory is not None:
            try:
                stable = read_personal_bytes(character, addon) == snapshot
            except (OSError, CharacterDataError):
                stable = False
            if not stable:
                inventory = None
                saved_state = "unreadable"
                warnings.append("SavedVariables während der Inventur geändert. Bitte neu einlesen.")

        personal = {(p.locale, p.key, p.context): p for p in inventory.pools} if inventory else {}
        complete = saved_state in ("absent", "complete")
        for identity in sorted(standard.keys() | personal.keys()):
            source, own = standard.get(identity), personal.get(identity)
            if identity[0] == LEGACY:
                status = OLD
            elif not complete:
                status = PARTIAL if own else UNKNOWN
            elif own:
                status = PRESENT if source else PERSONAL_ONLY
            elif saved_state == "absent":
                status = NO_FILE
            else:
                status = MISSING
            rows.append(InventoryRow(addon, *identity, source, own, status, complete))
        addons.append(AddonState(addon, installed, saved_state, tuple(warnings)))
    return CharacterInventory(tuple(rows), tuple(addons), global_warnings)
