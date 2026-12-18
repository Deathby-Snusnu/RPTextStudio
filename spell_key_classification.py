"""Shared, read-only RP key classification for macro tools and future inventories.

Explicit reviewed exceptions are class-scoped. Registry membership is evidence
of a catalogued player action, not proof of live availability or cast success.
Unreviewed keys retain manual mapping compatibility. Never execute Lua.
"""
from dataclasses import dataclass

PALADIN_LEGACY_KEYS = {"HAMMER": "HAMMER_OF_WRATH", "JUDGMENT": "JUDGEMENT"}


def canonical_spell_key(addon: str, key: str) -> str:
    return PALADIN_LEGACY_KEYS.get(key, key) if addon == "PaladinRP" else key


@dataclass(frozen=True)
class KeyClassification:
    category: str
    label: str
    reason: str
    allows_cast: bool
    canonical_key: str
    registered: bool


# Each entry records a reviewed purpose and whether a player /cast macro is
# supported. Existing conservative exclusions are retained even if a future
# registry accidentally includes one of them.
_RULES = {}


def _rules(addon, keys, category, label, reason, allows_cast=False):
    for key in keys.split():
        _RULES[addon, key] = (category, label, reason, allows_cast)


_rules("KriegerRP", "RECKLESS_SWINGS", "active_talent", "Aktives Talent",
       "Aktives Furor-Talent (1329555); Talentwahl und Client-Zaubernamen prüfen.", True)
_rules("KriegerRP", "TACTICAL_MASTERY", "passive", "Passiv",
       "Passives Talent; kein eigenständiger Spielerzauber.")
_rules("KriegerRP", "DEVASTATE", "unverified", "Ungeprüft",
       "Bisherige Cast-Sperre: Forever-Zuordnung nicht belegt.")
_rules("PriesterRP", "LIGHTWELL_RENEW", "triggered", "Ausgelöster Effekt",
       "Lichtbrunnen-Effekt, kein eigenständiger Spielerzauber.")
_rules("SchurkenRP", "DETECT_TRAPS SAFE_FALL POISED", "passive_or_unverified",
       "Passiv / ungeprüft", "Bisherige konservative Cast-Sperre.")
_rules("SchurkenRP", "PICK_LOCK CRIPPLING_POISON DEADLY_POISON INSTANT_POISON MIND_NUMBING_POISON WOUND_POISON BLINDING_POWDER",
       "utility", "Gegenstands-/Hilfsaktion", "Bisherige Cast-Sperre; keine verifizierte Spieler-Cast-Zuordnung.")
_rules("SchamanenRP", "REINCARNATION", "passive", "Passiv",
       "Keine eigenständig wirkbare Spielerfähigkeit im Referenzregister.")
_rules("SchamanenRP", "TOTEMIC_CALL TOTEMIC_PROJECTION", "unverified", "Ungeprüft",
       "Bisherige konservative Cast-Sperre; keine Freigabe durch bloßen Textpool.")
_rules("HexerRP", "SPELL_LOCK", "pet", "Begleiterfähigkeit",
       "Teufelsjäger-Aktion; kein normaler Spieler-Cast. Manueller RP-Befehl bleibt verfügbar.")
_rules("KriegerRP", "ARMOR_CHECK WEAPON_DRILL FORMATION BATTLEFIELD_AID BANNER_OATH AFTER_BATTLE",
       "narrative", "Reine RP-Aktion", "Erzähl- oder Übungstext ohne belegten eigenständigen Zauber.")
_rules("PriesterRP", "BEDSIDE_PRAYER SHRINE_VIGIL CONFESSION LAST_RITES MEDITATION SHADOW_REFLECTION",
       "narrative", "Reine RP-Aktion", "Erzähltext ohne belegten eigenständigen Zauber.")
_rules("MagierRP", "ARCANE_RESEARCH LEYLINE_SENSE WAND_MAINTENANCE PORTAL_ETIQUETTE REAGENT_PREPARATION SPELLBOOK_STUDY STUDY",
       "narrative", "Reine RP-Aktion", "Studien- oder Erzähltext ohne belegten eigenständigen Zauber.")
# Mage audit: later Forever build evidence, not merely the older beta data.
_rules("MagierRP", "DETECT_MAGIC FROST_BLAST", "historical", "Historisch / entfernt",
       "In Forever entfernt; alter Textpool bleibt als manuelle RP-Aktion erhalten.")
_rules("MagierRP", "FELFIRE PORTAL_DALARAN", "unverified", "Ungeprüft / nur RP",
       "Kein bestätigter aktueller Spieler-Lernweg; keine automatische Cast-Freigabe.")
_rules("MagierRP", "CREATE_MANA_GEM PORTAL TELEPORT", "generic", "Allgemeiner RP-Pool",
       "Kein eindeutiger Zauber. Konkreten Edelstein- oder Ortszauber bevorzugen; bestehende manuelle Zuordnungen bleiben möglich.", True)
_rules("MagierRP", "ARCANE_WRATH", "active_talent", "Aktives Talent",
       "Aktives Magiertalent; Talentwahl und Client-Zaubernamen prüfen.", True)
_rules("MagierRP", "COMPREHEND_SCROLL", "utility", "Aktive Hilfsfähigkeit",
       "Erlernbare Scroll-Hilfsfähigkeit; Interaktion mit dem Gegenstand im Client prüfen.", True)
_rules("MagierRP", "POLYMORPH_COW", "unverified", "Datensatz / Lernweg offen",
       "Zauber-ID und Lehrbuch im Datensatz; tatsächliche Erlernbarkeit im Client vor dem Cast prüfen.", True)
_rules("HexerRP", "DARK_PACT CURSE_SHADOW FEL_ARMOR", "historical", "Historisch / ungeprüft",
       "Historischer Textpool; aktuelle Forever-Verfügbarkeit separat prüfen.", True)
_rules("HexerRP", "CURSE_AGONY PORTAL_SUMMONING", "unverified", "Eigenständiger RP-Pool / ungeprüft",
       "Nicht mit Omen der Pein oder Beschwörungsritual gleichsetzen. Client-Zuordnung prüfen.", True)
_rules("HexerRP", "AMPLIFY_CURSE", "active_talent", "Aktives Talent",
       "Belegte aktive Talentfähigkeit; Client-Zaubernamen und Talentwahl prüfen.", True)
_rules("DruidenRP", "BERSERK", "active_talent", "Aktives Talent",
       "Belegte aktive Talentfähigkeit; Client-Zaubernamen und Talentwahl prüfen.", True)

# Compatibility export for existing callers. The single policy lives above.
NON_CASTABLE_KEYS = {}
for (addon, key), (_, _, _, allows_cast) in _RULES.items():
    if not allows_cast:
        NON_CASTABLE_KEYS.setdefault(addon, set()).add(key)


def classify_key(addon: str, key: str, *, registered: bool = False) -> KeyClassification:
    """Classify one class-scoped key; registered refers to its canonical family."""
    canonical = canonical_spell_key(addon, key)
    if canonical != key:
        target = classify_key(addon, canonical, registered=registered)
        return KeyClassification("alias", "Kompatibilitätsalias",
                                 "Originalschlüssel: " + canonical + ". " + target.reason,
                                 target.allows_cast, canonical, registered)
    rule = _RULES.get((addon, key))
    if rule is not None:
        category, label, reason, allows_cast = rule
    elif registered:
        category, label, reason, allows_cast = (
            "registered", "Registrierter Spielerzauber",
            "In der lokalen Registry belegt; keine Live-Cast-Bestätigung.", True)
    else:
        category, label, reason, allows_cast = (
            "unverified", "Ungeprüft",
            "Keine bekannte Klassifizierung oder lokale Registry-Zuordnung. Client-Zaubername manuell prüfen.", True)
    return KeyClassification(category, label, reason, allows_cast, canonical, registered)
