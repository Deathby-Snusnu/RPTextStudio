"""Read the local RPChatMod literal registry. Never execute Lua or contact WoW."""
from dataclasses import dataclass
from pathlib import Path
import re
from addon_catalog import load_catalog
from lua_text import lex, ParseError
from project_paths import addons_root
from spell_manager import candidate_keys, make_macro
from spell_key_classification import classify_key

MAX_BYTES = 1024 * 1024
LANGS = ("deDE", "enUS", "frFR")
ROW = re.compile(r'add\(\s*"([A-Z]+)"\s*,\s*"([A-Z][A-Z0-9_]*)"\s*,\s*\{([0-9,\s]+)\}\s*(?:,\s*(true|false)\s*(?:,\s*\{([0-9,\s]+)\}\s*)?)?\)')

@dataclass(frozen=True)
class Family:
    class_token: str
    addon: str | None
    key: str
    ids: tuple[int, ...]
    ranked: bool
    variants: tuple[int, ...]

    def rank(self, spell_id):
        return self.ids.index(spell_id) + 1 if self.ranked and spell_id in self.ids else None

def parse_registry(source: str) -> tuple[Family, ...]:
    """Accept literal registry rows only, including unranked variants.

    The Lua lexer excludes comments and strings from row detection. Unknown
    class tokens, malformed rows and duplicate families/IDs fail closed.
    This is a data importer, not a Lua interpreter or runtime proof.
    """
    if len(source.encode("utf-8")) > MAX_BYTES:
        raise ValueError("SpellRegistry zu groß.")
    owners = {}
    for entry in load_catalog():
        for token in entry.classes:
            if token in owners:
                raise ValueError("Mehrdeutige Klassenzuordnung.")
            owners[token] = entry.id
    try:
        tokens = lex(source)
    except ParseError as exc:
        raise ValueError("Ungültige Lua-Registry.") from exc
    families, seen, keys = [], set(), set()
    def numbers(raw):
        if raw is None:
            return ()
        if not re.fullmatch(r'\s*[0-9]+\s*(?:,\s*[0-9]+\s*)*', raw):
            raise ValueError("Ungültige ID-Liste.")
        ids = tuple(int(v.strip()) for v in raw.split(","))
        if any(not 0 < v <= 2147483647 for v in ids):
            raise ValueError("Ungültige Zauber-ID.")
        return ids
    for i, token in enumerate(tokens):
        if token.kind != "ident" or token.value != "add":
            continue
        if i and tokens[i-1].value == "function":
            continue
        if i+1 >= len(tokens) or tokens[i+1].value != "(":
            continue
        start = source.rfind("\n", 0, token.start) + 1
        end = source.find("\n", token.start)
        last = i
        while last + 1 < len(tokens) and (end < 0 or tokens[last + 1].start < end):
            last += 1
        line = source[start:tokens[last].end].strip()
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError("Nicht unterstützte SpellRegistry-Zeile: " + line[:120])
        klass, key, raw, ranked, variants = match.groups()
        if klass not in owners and klass not in {"PROFESSION", "RACIAL"}:
            raise ValueError("Unbekannte Registry-Klasse: " + klass)
        ids, extra = numbers(raw), numbers(variants)
        if (klass, key) in keys or any(v in seen for v in ids+extra) or len(set(ids+extra)) != len(ids+extra):
            raise ValueError("Doppelte Registry-ID oder Familie: " + key)
        keys.add((klass,key)); seen.update(ids+extra)
        families.append(Family(klass, owners.get(klass), key, ids, ranked == "true", extra))
    if not families:
        raise ValueError("Keine unterstützten SpellRegistry-Einträge gefunden.")
    return tuple(families)

def load_registry(root: Path) -> tuple[Family, ...] | None:
    path = addons_root(root) / "RPChatMod/core/SpellRegistry.lua"
    if not path.is_file():
        return None
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES+1)
    if len(raw) > MAX_BYTES:
        raise ValueError("SpellRegistry zu groß.")
    return parse_registry(raw.decode("utf-8-sig"))

def visible_keys(files, addons):
    grouped = {}
    for source, pools in files.items():
        path = Path(source)
        if path.parent.name in LANGS and path.parent.parent.name == "locales":
            addon = path.parent.parent.parent.name
            if addon in addons:
                grouped.setdefault((addon, path.parent.name), {})[source] = {
                    k: v for k, v in pools.items() if getattr(v, "entries", None)}
    return {(addon, lang): set(candidate_keys(pools, addon))
            for (addon, lang), pools in grouped.items()}

def coverage(files, family, visible=None):
    """Report editor-visible keys, not live runtime or spell availability."""
    if family.addon is None:
        return ()
    if visible is None:
        visible = visible_keys(files, {family.addon})
    return tuple(lang for lang in LANGS if family.key in visible.get((family.addon, lang), ()))

def registered_keys(files, families, addon, visible=None):
    if visible is None:
        visible = visible_keys(files, {addon})
    return sorted(f.key for f in families if f.addon == addon and coverage(files,f,visible)
                  and classify_key(addon, f.key, registered=True).allows_cast)

def export_macros(rows, addon, files, commands):
    """Separate, labelled macros. Validate all rows before producing output."""
    keys = candidate_keys(files, addon)
    blocks = []
    for row in rows:
        if row["addon"] == addon:
            macro = make_macro(addon,row["spell"],row["key"],keys,commands=commands)
            blocks.append(f"=== {row['key']} ===\n{macro}")
    if not blocks:
        raise ValueError("Keine gespeicherten Zuordnungen für dieses AddOn.")
    return "\n\n".join(blocks)
