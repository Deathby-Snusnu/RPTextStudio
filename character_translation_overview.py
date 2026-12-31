"""Read-only, direction-specific inventory of a character's personal language pools.

The existing strict collection parser and translation_choices are authoritative.
Presence of a target is not a judgment about translation quality or coverage.
"""
from dataclasses import dataclass

from character_collection import Collection, discover_collection_catalog, read_collection
from character_generation import Catalog, GenerationError
from character_texts import LOCALES, PersonalPool
from character_translation import TranslationChoice, translation_choices

PRESENT = "present"
ELIGIBLE = "eligible"
NO_SOURCE = "no_source"
UNVERIFIED = "unverified"
INCOMPATIBLE = "incompatible"

STATUS_LABELS = {
    PRESENT: "Zielpool vorhanden",
    ELIGIBLE: "Fehlt · übersetzbar",
    NO_SOURCE: "Keine persönlichen Quelltexte",
    UNVERIFIED: "Ziel lokal nicht eindeutig belegt",
    INCOMPATIBLE: "Platzhalter nicht kompatibel",
}


@dataclass(frozen=True)
class TranslationRow:
    key: str
    context: str
    pools: tuple[PersonalPool | None, ...]
    status: str
    choice: TranslationChoice | None

    def pool(self, locale):
        return self.pools[LOCALES.index(locale)]

    @property
    def identity(self):
        return self.key, self.context


@dataclass(frozen=True)
class TranslationOverview:
    collection: Collection
    catalog: Catalog

    def rows(self, source_locale, target_locale):
        if (source_locale not in LOCALES or target_locale not in LOCALES
                or source_locale == target_locale or self.collection.addon != self.catalog.addon):
            raise GenerationError("Unterschiedliche unterstützte Quell- und Zielsprachen wählen.")
        existing = {(p.locale, p.key, p.context): p for p in self.collection.pools}
        targets = {t.identity: t for t in self.catalog.targets}
        offered = {c.target.identity: c for c in translation_choices(
            self.collection, self.catalog, source_locale)}
        rows = []
        for key, context in sorted({(p.key, p.context) for p in self.collection.pools}):
            pools = tuple(existing.get((lang, key, context)) for lang in LOCALES)
            coord = (target_locale, key, context)
            source = existing.get((source_locale, key, context))
            choice = None
            if coord in existing:
                status = PRESENT
            elif source is None or not source.entries:
                status = NO_SOURCE
            elif coord in offered:
                status, choice = ELIGIBLE, offered[coord]
            elif coord not in targets:
                status = UNVERIFIED
            else:
                status = INCOMPATIBLE
            rows.append(TranslationRow(key, context, pools, status, choice))
        return tuple(rows)


def inspect_translations(character, addon, snapshot):
    """Read only the selected character/AddOn and bounded local standard sources.

    Use the same complete localized-branch check as the collection dialog.
    No source discovery is necessary if there are no personal source pools.
    """
    collection = read_collection(character, addon, snapshot)
    catalog = (discover_collection_catalog(character.client_root, addon)
               if collection.pools else Catalog(addon, ()))
    return TranslationOverview(collection, catalog)
