"""Literal inventory and source spans for character-specific WoW SavedVariables.

Never executes Lua, reads account-wide SavedVariables, or writes game files.
Unsupported serialization is reported instead of guessing at its contents.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import stat

from lua_text import lex, ParseError
from wow_detection import _local_root

ADDONS = (
    "RPChatMod", "JaegerRP", "PaladinRP", "DruidenRP", "HexerRP",
    "MagierRP", "KriegerRP", "PriesterRP", "SchurkenRP", "SchamanenRP",
)
LOCALES = ("deDE", "enUS", "frFR")
LEGACY = "sprachunabhängig"
MAX_BYTES = 1024 * 1024
MAX_TOKENS = 100_000
MAX_DIRECTORY_ENTRIES = 20_000
MAX_DEPTH = 32
_KEY = re.compile(r"[A-Z][A-Z0-9_]*\Z")
_NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
_ESCAPES = {"a": "\a", "b": "\b", "f": "\f", "n": "\n",
            "r": "\r", "t": "\t", "v": "\v", "\\": "\\", '"': '"', "'": "'"}


class CharacterDataError(ValueError):
    """SavedVariables cannot be interpreted safely as supported literal data."""


@dataclass(frozen=True)
class Character:
    client_root: Path
    account: str
    realm: str
    name: str

    @property
    def saved_variables(self) -> Path:
        return (self.client_root / "WTF" / "Account" / self.account /
                self.realm / self.name / "SavedVariables")


@dataclass(frozen=True)
class PersonalPool:
    locale: str
    key: str
    context: str
    entries: tuple[str, ...]


@dataclass(frozen=True)
class PersonalInventory:
    pools: tuple[PersonalPool, ...]
    warnings: tuple[str, ...]
    present: bool


def _safe_path(path: Path, *, directory: bool) -> bool:
    """Reject symlinks, Windows reparse points, and non-local paths."""
    if not _local_root(path):
        return False
    try:
        for component in (*reversed(path.parents), path):
            info = component.lstat()
            if stat.S_ISLNK(info.st_mode) or (
                getattr(info, "st_file_attributes", 0) &
                getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
            ):
                return False
        return stat.S_ISDIR(path.lstat().st_mode) if directory else stat.S_ISREG(path.lstat().st_mode)
    except OSError:
        return False


def discover_characters(client_root: Path) -> tuple[Character, ...]:
    """Use the exact client/account/realm/character structure, without recursion."""
    root = Path(client_root).absolute()
    if not _safe_path(root, directory=True):
        raise CharacterDataError("WoW-Client ist nicht als lokaler Ordner lesbar.")
    accounts = root / "WTF" / "Account"
    for folder in (accounts.parent, accounts):
        try:
            folder.lstat()
        except FileNotFoundError:
            return ()
        if not _safe_path(folder, directory=True):
            raise CharacterDataError("WTF/Account ist nicht als lokaler Ordner lesbar.")
    seen = 0

    def folders(parent):
        nonlocal seen
        for child in parent.iterdir():
            seen += 1
            if seen > MAX_DIRECTORY_ENTRIES:
                raise CharacterDataError("Zu viele Verzeichniseinträge in WTF/Account.")
            if child.name.casefold() != "savedvariables" and _safe_path(child, directory=True):
                yield child

    characters = []
    for account in folders(accounts):
        for realm in folders(account):
            for char in folders(realm):
                if _safe_path(char / "SavedVariables", directory=True):
                    characters.append(Character(root, account.name, realm.name, char.name))
    return tuple(sorted(characters, key=lambda c: (c.name.casefold(), c.realm.casefold(), c.account.casefold(),
                                                  c.name, c.realm, c.account)))


def _decode(raw: str) -> str:
    """Decode supported Lua quoted strings, including decimal byte escapes."""
    data = bytearray()
    i = 1
    while i < len(raw) - 1:
        ch = raw[i]
        i += 1
        if ch != "\\":
            if ch in "\r\n":
                raise CharacterDataError("Unzulässiger Zeilenumbruch in Lua-String.")
            data.extend(ch.encode("utf-8"))
            continue
        if i >= len(raw) - 1:
            raise CharacterDataError("Unvollständige Lua-Escape-Sequenz.")
        ch = raw[i]
        i += 1
        if ch in _ESCAPES:
            data.extend(_ESCAPES[ch].encode())
        elif ch.isascii() and ch.isdigit():
            digits = ch
            while i < len(raw) - 1 and len(digits) < 3 and raw[i].isascii() and raw[i].isdigit():
                digits += raw[i]
                i += 1
            if int(digits) > 255:
                raise CharacterDataError("Ungültige Lua-Byte-Escape-Sequenz.")
            data.append(int(digits))
        elif ch in "\r\n":
            if ch == "\r" and i < len(raw) - 1 and raw[i] == "\n":
                i += 1
            data.append(10)
        else:
            raise CharacterDataError("Nicht unterstützte Lua-Escape-Sequenz.")
    try:
        return data.decode("utf-8")
    except UnicodeError as exc:
        raise CharacterDataError("Lua-String enthält ungültige UTF-8-Daten.") from exc


@dataclass(frozen=True)
class FieldSpan:
    key: str | int
    start: int
    value_start: int
    value_end: int
    end: int


@dataclass(frozen=True)
class TableSpan:
    opener_end: int
    closer_start: int
    fields: tuple[FieldSpan, ...]


class _LiteralParser:
    """Parse only a single literal global assignment, with bounded recursion."""

    def __init__(self, source, *, capture_spans=False):
        self.source = source
        self.capture_spans = capture_spans
        self.tables = {}
        try:
            self.tokens = lex(source)
        except ParseError as exc:
            raise CharacterDataError(str(exc)) from exc
        if len(self.tokens) > MAX_TOKENS:
            raise CharacterDataError("Zu viele Lua-Tokens.")
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def is_value(self, value):
        token = self.peek()
        return token is not None and token.value == value

    def pop(self):
        token = self.peek()
        if token is None:
            raise CharacterDataError("Unerwartetes Dateiende.")
        self.i += 1
        return token

    def expect(self, value):
        if not self.is_value(value):
            raise CharacterDataError(f"Erwartet: {value}")
        return self.pop()

    def parse(self, expected):
        self.expect(expected)
        self.expect("=")
        result = self.table(0, ())
        if self.is_value(";"):
            self.pop()
        if self.peek() is not None:
            raise CharacterDataError("Weitere Lua-Anweisungen werden nicht unterstützt.")
        return result

    def value(self, depth, path=None):
        token = self.peek()
        if token is None:
            raise CharacterDataError("Unvollständiger Lua-Wert.")
        if token.value == "{":
            return self.table(depth, path)
        if token.kind == "string":
            return _decode(self.pop().value)
        if token.value in ("true", "false", "nil"):
            return {"true": True, "false": False, "nil": None}[self.pop().value]
        match = _NUMBER.match(self.source, token.start)
        if match:
            end = match.end()
            while self.peek() is not None and self.peek().start < end:
                if self.pop().end > end:
                    raise CharacterDataError("Ungültiger numerischer Lua-Wert.")
            raw = match.group()
            # Numeric scalar settings are not used in the inventory. Preserve
            # integer keys, but do not depend on floating-point interpretation.
            if re.fullmatch(r"[+-]?\d{1,15}", raw):
                return int(raw)
            return ("number", raw)
        raise CharacterDataError("Nichtliteraler oder nicht unterstützter Lua-Wert.")

    def table(self, depth, path):
        if depth > MAX_DEPTH:
            raise CharacterDataError("Lua-Tabelle ist zu tief verschachtelt.")
        opener = self.expect("{")
        result = {}
        fields = []
        next_index = 1
        while not self.is_value("}"):
            token = self.peek()
            if token is None:
                raise CharacterDataError("Nicht abgeschlossene Lua-Tabelle.")
            start = token.start
            if self.is_value("["):
                self.pop()
                key = self.value(depth + 1)
                self.expect("]")
                self.expect("=")
                if type(key) not in (str, int):
                    raise CharacterDataError("Nicht unterstützter Lua-Tabellenschlüssel.")
            elif (token.kind == "ident" and self.i + 1 < len(self.tokens) and
                  self.tokens[self.i + 1].value == "="):
                key = self.pop().value
                self.expect("=")
            else:
                key = next_index
                next_index += 1
            if key in result:
                raise CharacterDataError("Mehrdeutiger doppelter Lua-Tabellenschlüssel.")
            value_token = self.peek()
            if value_token is None:
                raise CharacterDataError("Unvollständiger Lua-Wert.")
            result[key] = self.value(depth + 1, None if path is None else path + (key,))
            value_end = self.tokens[self.i - 1].end
            end = value_end
            if self.is_value(",") or self.is_value(";"):
                end = self.pop().end
            elif not self.is_value("}"):
                raise CharacterDataError("Fehlendes Lua-Tabellen-Trennzeichen.")
            if self.capture_spans and path is not None:
                fields.append(FieldSpan(key, start, value_token.start, value_end, end))
        closer = self.expect("}")
        if self.capture_spans and path is not None:
            self.tables[path] = TableSpan(opener.end, closer.start, tuple(fields))
        return result


def parse_personal_texts(source: str, addon: str) -> PersonalInventory:
    """Extract stored personal pools; do not infer effective runtime text."""
    if addon not in ADDONS:
        raise CharacterDataError("Unbekanntes RP-AddOn.")
    if len(source.encode("utf-8")) > MAX_BYTES:
        raise CharacterDataError("SavedVariables-Datei ist zu groß.")
    db = _LiteralParser(source.removeprefix("\ufeff")).parse(addon + "_CharacterDB")
    pools = []
    warnings = []

    def array(table, locale, key, context):
        if not isinstance(table, dict):
            warnings.append(f"{locale}/{key}/{context}: kein Textpool.")
            return
        unsupported_keys = [
            k for k in table
            if type(k) is not int and not (context == "direkt" and k in ("ziel", "gruppe"))
        ]
        if unsupported_keys:
            warnings.append(f"{locale}/{key}/{context}: nicht unterstützte Textpool-Schlüssel ausgeblendet.")
        items = {k: v for k, v in table.items() if type(k) is int}
        if not items:
            return
        if any(k < 1 for k in items) or sorted(items) != list(range(1, len(items) + 1)):
            warnings.append(f"{locale}/{key}/{context}: nicht fortlaufende Array-Indizes.")
            return
        entries = tuple(v for _, v in sorted(items.items()) if isinstance(v, str))
        if len(entries) != len(items):
            warnings.append(f"{locale}/{key}/{context}: nichtliterale Texteinträge ausgeblendet.")
        if entries:
            pools.append(PersonalPool(locale, key, context, entries))

    def collection(table, locale):
        if not isinstance(table, dict):
            warnings.append(f"{locale}: keine persönliche Texttabelle.")
            return
        for key, pool in table.items():
            if not isinstance(key, str) or not _KEY.fullmatch(key) or not isinstance(pool, dict):
                warnings.append(f"{locale}: ungültiger persönlicher Schlüssel/Pool.")
                continue
            array(pool, locale, key, "direkt")
            for context in ("ziel", "gruppe"):
                if context in pool:
                    array(pool[context], locale, key, context)

    if "personalTexts" in db:
        collection(db["personalTexts"], LEGACY)
    if "personalTextsByLocale" in db:
        localized = db["personalTextsByLocale"]
        if isinstance(localized, dict):
            for locale in LOCALES:
                if locale in localized:
                    collection(localized[locale], locale)
            if any(k not in LOCALES for k in localized):
                warnings.append("Nicht unterstützte Sprachschlüssel ausgeblendet.")
        else:
            warnings.append("personalTextsByLocale ist keine Tabelle.")
    return PersonalInventory(tuple(sorted(pools, key=lambda p: (p.locale, p.key, p.context))),
                             tuple(warnings), True)


def personal_file(character: Character, addon: str) -> Path:
    """Return only the selected character's existing, local SavedVariables path."""
    if addon not in ADDONS:
        raise CharacterDataError("Unbekanntes RP-AddOn.")
    for name in (character.account, character.realm, character.name):
        if (not name or Path(name).name != name or name in (".", "..") or
                "\\" in name or "/" in name or name.casefold() == "savedvariables"):
            raise CharacterDataError("Ungültiger Charakterordner.")
    folder = character.saved_variables
    if not _safe_path(folder, directory=True):
        raise CharacterDataError("Charakterspeicher nicht als lokaler Ordner lesbar.")
    return folder / (addon + ".lua")


def read_personal_bytes(character: Character, addon: str) -> bytes | None:
    path = personal_file(character, addon)
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    if not _safe_path(path, directory=False):
        raise CharacterDataError("SavedVariables-Datei ist nicht als lokale Datei lesbar.")
    with path.open("rb") as file:
        raw = file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise CharacterDataError("SavedVariables-Datei ist zu groß.")
    return raw


def decode_saved_variables(raw: bytes) -> str:
    if len(raw) > MAX_BYTES:
        raise CharacterDataError("SavedVariables-Datei ist zu groß.")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise CharacterDataError("SavedVariables-Datei ist kein UTF-8.") from exc


def inventory_from_bytes(raw: bytes | None, addon: str) -> PersonalInventory:
    if addon not in ADDONS:
        raise CharacterDataError("Unbekanntes RP-AddOn.")
    if raw is None:
        return PersonalInventory((), (), False)
    return parse_personal_texts(decode_saved_variables(raw), addon)


def read_personal_texts(character: Character, addon: str) -> PersonalInventory:
    """Read only one known character's explicitly supported AddOn file."""
    return inventory_from_bytes(read_personal_bytes(character, addon), addon)
