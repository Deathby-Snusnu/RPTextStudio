"""Display-only labels and search for the personal RP text workspace."""
from character_texts import LEGACY
from character_pool_kinds import ORDINARY, AMBIENT, MUSIC, KIND_LABELS

LANGUAGE_LABELS = {
    "deDE": "Deutsch (deDE)", "enUS": "Englisch (enUS)", "frFR": "Französisch (frFR)",
    LEGACY: "Sprachunabhängig (Altbestand)",
}
AREA_LABELS = {
    ORDINARY: "Allgemeine RP-Texte",
    AMBIENT: "Umgebungstexte (Ambient)",
    MUSIC: "Musikbezogene RP-Texte (MusicRP)",
}
CONTEXT_LABELS = {"direkt": "Direkt", "ziel": "Ziel", "gruppe": "Gruppe"}


def readable_key(key: str) -> str:
    """Format the literal key only; do not infer a localized ability name."""
    return key.replace("_", " ")


def matches_pool(pool, area: str, needle: str, *, friendly=False) -> bool:
    """Keep the original key/entries searchable; add display labels in user mode."""
    if not needle:
        return True
    values = (pool.key, *pool.entries)
    if friendly:
        values += (readable_key(pool.key), pool.locale, LANGUAGE_LABELS.get(pool.locale, pool.locale),
                   pool.context, CONTEXT_LABELS.get(pool.context, pool.context),
                   AREA_LABELS.get(area, KIND_LABELS.get(area, area)))
    return any(needle in value.casefold() for value in values)
