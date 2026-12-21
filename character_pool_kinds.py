"""Presentation and key conventions for personal runtime pools (phase 3).

Only the nine class add-ons expose Ambient/MusicRP selection.  The keys live
in the existing personalTextsByLocale map; no schema or migration is needed.
"""
from __future__ import annotations

ORDINARY = "ordinary"
AMBIENT = "ambient"
MUSIC = "music"
KIND_LABELS = {ORDINARY: "RP-Texte", AMBIENT: "Ambient", MUSIC: "MusicRP"}

# Versioned compatibility baseline, not a discovery of arbitrary Lua.
# See docs/personal-runtime-compatibility.md for source revisions.
# tests/check_personal_runtime.py verifies these keys against the real schedulers.
# The other five class engines consume AMBIENT_DEFAULT only.
AMBIENT_CATEGORIES = {
    "JaegerRP": ("PET", "WEAPON", "TRACKING", "CAMP", "WILDERNESS", "WEATHER",
                 "PROVISIONS", "TROPHY", "BOW", "FIREARM", "WATCH", "TRAVEL"),
    "PaladinRP": ("PRAYER", "OATH", "REFLECTION", "VIGIL", "BLESSING"),
    "DruidenRP": ("NATURE", "BALANCE", "DREAM", "SHAPESHIFT", "SPIRITS"),
    "HexerRP": ("MURMUR", "DISTURBED", "OUTBURST", "DEMONIC_WHISPER",
                "DEMONIC_SAY", "DEMONIC_YELL"),
    "MagierRP": (), "KriegerRP": (), "PriesterRP": (),
    "SchurkenRP": (), "SchamanenRP": (),
}


def available_kinds(addon: str) -> tuple[str, ...]:
    return (ORDINARY, AMBIENT, MUSIC) if addon in AMBIENT_CATEGORIES else (ORDINARY,)


def ambient_keys(addon: str) -> tuple[str, ...]:
    if addon not in AMBIENT_CATEGORIES:
        return ()
    return ("AMBIENT_DEFAULT", *("AMBIENT_" + category
                                 for category in AMBIENT_CATEGORIES[addon]))


def pool_kind(addon: str, key: str) -> str:
    if addon in AMBIENT_CATEGORIES:
        if key.startswith("AMBIENT_"):
            return AMBIENT
        if key.startswith("MUSIC_"):
            return MUSIC
    return ORDINARY


def key_options(addon: str, kind: str, keys=(), registry_keys=()) -> tuple[str, ...]:
    """Options for new pools; unknown existing keys remain inventory-editable."""
    if kind == AMBIENT:
        return ambient_keys(addon)
    if kind == MUSIC and addon in AMBIENT_CATEGORIES:
        existing = {key for key in keys if pool_kind(addon, key) == MUSIC}
        from_registry = {"MUSIC_" + key for key in registry_keys
                         if pool_kind(addon, key) == ORDINARY and len(key) <= 58}
        return tuple(sorted(existing | from_registry))
    if kind == ORDINARY:
        return tuple(sorted({key for key in keys if pool_kind(addon, key) == ORDINARY}))
    return ()


def editor_key(addon: str, kind: str, value: str) -> str:
    """A MusicRP key may be entered with or without the explicit prefix."""
    key = value.strip()
    if kind == MUSIC and key and not key.startswith("MUSIC_"):
        key = "MUSIC_" + key
    return key


def needs_target_free(addon: str, key: str) -> bool:
    # The pinned HexerRP MusicRP selector passes target and demon; the other
    # selectors pass neither. The same cross-repository probe checks this.
    # Unknown Ambient keys may be older manually callable custom keys.
    return key in ambient_keys(addon) or (
        pool_kind(addon, key) == MUSIC and addon != "HexerRP"
    )
