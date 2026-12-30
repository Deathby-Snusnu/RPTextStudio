"""Conservative, explicit single-pool updates for character SavedVariables."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from difflib import unified_diff
from pathlib import Path
import csv
import os
import re
import shutil
import subprocess
import tempfile

from character_texts import (
    ADDONS, LOCALES, MAX_BYTES, Character, CharacterDataError,
    _LiteralParser, _safe_path, decode_saved_variables, personal_file,
    read_personal_bytes,
)
from character_pool_kinds import needs_target_free
from lua_text import encode_string
from subprocess_windows import hidden_subprocess_kwargs

CONTEXTS = ("direkt", "ziel", "gruppe")
KEY_PATTERN = re.compile(r"[A-Z][A-Z0-9_]{0,63}\Z")
# Union of the reserved class commands; deliberately conservative.
RESERVED = frozenset({
    "HELP", "STATUS", "LIST", "DEBUG", "CHANCE", "COOLDOWN", "RACIAL",
    "LANGUAGE", "LANG", "CHANNEL", "MUSIC", "AMBIENT", "QUIETLOGIN",
    "ON", "OFF", "RESET", "VERSION", "TEST", "PREVIEW", "SPELLPROBE",
})
MAX_LINES = 100


def _preview_diff(original, updated, addon):
    def lines(raw):
        result = re.split(r"\r\n|\r|\n", decode_saved_variables(raw))
        if result[-1] == "":
            result.pop()
        return result

    name = addon + ".lua"
    diff = unified_diff(lines(original), lines(updated),
                        fromfile=name + " (vorher)", tofile=name + " (nachher)", lineterm="")
    visible_controls = {
        code: f"\\u{code:04x}"
        for code in (0x061C, 0x200E, 0x200F, *range(0x2028, 0x202F), *range(0x2066, 0x206A))
    }
    return "\n".join(line.translate(visible_controls) for line in diff)


@dataclass(frozen=True)
class EditPlan:
    character: Character
    addon: str
    locale: str
    key: str
    context: str
    original: bytes
    updated: bytes
    before: tuple[str, ...]
    after: tuple[str, ...]

    @property
    def changed(self) -> bool:
        return self.original != self.updated

    @property
    def placeholder_changed(self) -> bool:
        def tokens(lines):
            return Counter(token for line in lines for token in re.findall(r"%[sp%]", line))
        return tokens(self.before) != tokens(self.after)

    def diff(self) -> str:
        # Keep the preview plain text, including original line endings in the
        # actual bytes (the visual diff itself uses conventional newlines).
        return _preview_diff(self.original, self.updated, self.addon)


def validate_key(key: str) -> None:
    if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key) or key in RESERVED:
        raise CharacterDataError("Ungültiger oder reservierter RP-Schlüssel (A–Z, 0–9, _).")


def validate_entries(addon: str, context: str, entries: tuple[str, ...], *, key: str | None = None) -> None:
    """Safe common subset of the current runtime's localized text contract."""
    if len(entries) > MAX_LINES:
        raise CharacterDataError(f"Maximal {MAX_LINES} Texte pro Pool.")
    for i, line in enumerate(entries, 1):
        def fail(reason):
            raise CharacterDataError(f"Zeile {i}: {reason}")
        if (not isinstance(line, str) or not line.strip() or
                any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in line) or "|" in line):
            fail("Leere Texte, Steuerzeichen und WoW-Formatcodes sind nicht erlaubt.")
        first, last = line.startswith("*"), line.endswith("*")
        if first != last:
            fail("Emote-Markierung muss mit zwei Sternchen begrenzt sein.")
        if first and addon == "RPChatMod":
            fail("RPChatMod unterstützt hier nur gesprochene Texte.")
        payload = (line[1:-1] if first else line).strip()
        if not payload or payload.startswith("/"):
            fail("RP-Text statt Slash-Befehl eingeben.")
        if "%" in re.sub(r"%[%sp]", "", line):
            fail("Nur %s (Ziel), %p (Begleiter) und %% (Prozent) sind erlaubt.")
        tokens = re.findall(r"%[%sp]", line)
        if "%p" in tokens and addon != "HexerRP":
            fail("%p ist in dieser Ausbaustufe nur für HexerRP bestätigt.")
        if "%s" in tokens and key is not None and needs_target_free(addon, key):
            fail("Dieser Ambient-/MusicRP-Pool benötigt Texte ohne Zielplatzhalter %s.")
        if "%s" in tokens and context == "gruppe":
            fail("Gruppentexte müssen ohne Zielnamen funktionieren.")
        try:
            if len(line.encode("utf-8")) > 255:
                fail("Vor Platzhalterersetzung sind maximal 255 UTF-8-Bytes erlaubt.")
        except UnicodeError:
            fail("Text ist kein gültiges UTF-8.")


def suggest_keys(character: Character, addon: str, existing) -> tuple[str, ...]:
    """Personal keys plus verified literal spell registry (suggestions, not live proof)."""
    values = set(existing)
    path = character.client_root / "Interface" / "AddOns" / "RPChatMod" / "core" / "SpellRegistry.lua"
    if _safe_path(path, directory=False):
        try:
            from spell_registry_import import parse_registry
            with path.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            if len(raw) <= MAX_BYTES:
                for family in parse_registry(raw.decode("utf-8-sig")):
                    if family.addon == addon or (addon == "RPChatMod" and family.addon is None):
                        values.add(family.key)
        except (OSError, ValueError, UnicodeError):
            # The editor remains usable with valid existing and manually typed keys.
            pass
    return tuple(sorted(k for k in values if isinstance(k, str) and KEY_PATTERN.fullmatch(k)
                        and k not in RESERVED))


def _array_entries(table, *, allow_contexts=False):
    if not isinstance(table, dict):
        raise CharacterDataError("Vorhandener Pool ist keine literale Tabelle.")
    numeric = {}
    for key, value in table.items():
        if type(key) is int:
            numeric[key] = value
        elif not (allow_contexts and key in ("ziel", "gruppe")):
            raise CharacterDataError("Unbekannte Felder im betroffenen Pool. Bearbeitung gesperrt.")
    if sorted(numeric) != list(range(1, len(numeric) + 1)) or any(
        not isinstance(v, str) for v in numeric.values()
    ):
        raise CharacterDataError("Nicht eindeutige oder nichtliterale Texte im betroffenen Pool.")
    return tuple(numeric[k] for k in range(1, len(numeric) + 1))


def _field(table, key):
    return next(f for f in table.fields if f.key == key)


def _literal(value):
    """Render only validated, newly created fields (never reserialize existing DB)."""
    if isinstance(value, str):
        return encode_string(value)
    return "{ " + "".join(_field_literal(k, v) for k, v in value.items()) + "}"


def _field_literal(key, value):
    k = str(key) if type(key) is int else encode_string(key)
    return f"[{k}] = {_literal(value)}, "


def _insert(table, fields):
    # A trailing comma is required before any existing field and also legal
    # when the existing table has no fields.
    return (table.opener_end, table.opener_end,
            " " + "".join(_field_literal(k, v) for k, v in fields.items()))


def _remove(field):
    return field.start, field.end, ""


def _patch_source(source, patches):
    parts = []
    cursor = 0
    for start, end, value in sorted(patches, key=lambda p: (p[0], p[1])):
        parts.extend((source[cursor:start], value))
        cursor = end
    parts.append(source[cursor:])
    return "".join(parts)


def _prepare(character, addon, locale, key, context, snapshot, entries, *, create_only=False):
    """Plan a minimal source patch and compare the entire parsed DB after it."""
    if addon not in ADDONS or locale not in LOCALES or context not in CONTEXTS:
        raise CharacterDataError("Nicht unterstütztes AddOn, Sprache oder Textkontext.")
    validate_key(key)
    validate_entries(addon, context, entries, key=key)
    source = decode_saved_variables(snapshot)
    parser = _LiteralParser(source, capture_spans=True)
    data = parser.parse(addon + "_CharacterDB")
    expected = deepcopy(data)
    desired = dict(enumerate(entries, 1))
    scope = ("personalTextsByLocale", locale, key)
    node = data
    prefix = ()
    # Find the longest existing path. Never replace a scalar or unknown shape.
    for field in scope:
        if field not in node:
            break
        node = node[field]
        if not isinstance(node, dict):
            raise CharacterDataError("Vorhandener persönlicher Datenzweig ist keine Tabelle.")
        prefix += (field,)
    patches = []
    before = ()
    parent = expected
    for field in scope[:-1]:
        parent = parent.setdefault(field, {})
    if prefix != scope:
        if not entries:
            raise CharacterDataError("Kein Textpool zum Löschen vorhanden.")
        new_pool = desired if context == "direkt" else {context: desired}
        parent[key] = new_pool
        subtree = new_pool
        for field in reversed(scope[len(prefix)+1:]):
            subtree = {field: subtree}
        patches.append(_insert(parser.tables[prefix], {scope[len(prefix)]: subtree}))
    else:
        existing = node
        # Validate the complete key's direct array before changing any part.
        direct = _array_entries(existing, allow_contexts=True)
        for sibling in ("ziel", "gruppe"):
            if sibling in existing:
                _array_entries(existing[sibling])
        before = direct if context == "direkt" else _array_entries(existing.get(context, {}))
        if create_only and before:
            raise CharacterDataError("Dieser Textpool existiert bereits. Bitte in der Tabelle bearbeiten.")
        if before == entries:
            return EditPlan(character, addon, locale, key, context, snapshot, snapshot, before, entries)
        target = parent[key]
        table = parser.tables[scope]
        if context == "direkt":
            for k in tuple(target):
                if type(k) is int:
                    del target[k]
            target.update(desired)
            patches.extend(_remove(f) for f in table.fields if type(f.key) is int)
            if desired:
                patches.append(_insert(table, desired))
        elif entries:
            target[context] = desired
            if context in existing:
                field = _field(table, context)
                patches.append((field.value_start, field.value_end, _literal(desired)))
            else:
                patches.append(_insert(table, {context: desired}))
        else:
            del target[context]
            patches.append(_remove(_field(table, context)))
        if not target:
            # Remove the empty key so it does not remain a custom command.
            del parent[key]
            patches = [_remove(_field(parser.tables[scope[:-1]], key))]
    changed = _patch_source(source, patches)
    raw = (b"\xef\xbb\xbf" if snapshot.startswith(b"\xef\xbb\xbf") else b"") + changed.encode("utf-8")
    checked = _LiteralParser(decode_saved_variables(raw)).parse(addon + "_CharacterDB")
    if checked != expected:
        raise CharacterDataError("Nachprüfung fehlgeschlagen: Änderung betrifft weitere Daten.")
    return EditPlan(character, addon, locale, key, context, snapshot, raw, before, entries)


def prepare_edit(character: Character, addon: str, locale: str, key: str,
                 context: str, snapshot: bytes | None, entries, *, create_only=False) -> EditPlan:
    """Read/preview only. The inventory snapshot must still match the disk."""
    if snapshot is None:
        raise CharacterDataError("Keine SavedVariables-Datei. Charakter mit AddOn anmelden und WoW beenden.")
    if read_personal_bytes(character, addon) != snapshot:
        raise CharacterDataError("Datei wurde seit dem Einlesen geändert. Bitte neu einlesen.")
    return _prepare(character, addon, locale, key, context, snapshot, tuple(entries), create_only=create_only)


class WowRunningError(CharacterDataError):
    """The process list was readable and contains a possible WoW client."""


def assert_wow_closed() -> None:
    """Fail closed unless Windows process list was checked and no WoW executable found."""
    if os.name != "nt":
        raise CharacterDataError("Sicheres Speichern wird derzeit nur unter Windows unterstützt.")
    executable = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tasklist.exe"
    try:
        proc = subprocess.run([str(executable), "/FO", "CSV", "/NH"],
                              capture_output=True, timeout=10, check=True,
                              **hidden_subprocess_kwargs())
        # Process image names relevant to WoW are ASCII; Windows codepage
        # details for other program names do not affect those checks.
        lines = proc.stdout.decode("oem", errors="replace").splitlines()
        rows = list(csv.reader((line for line in lines if line.strip()), strict=True))
    except (OSError, subprocess.SubprocessError, csv.Error, LookupError) as exc:
        raise CharacterDataError("WoW-Prozessliste konnte nicht geprüft werden.") from exc
    _check_process_rows(rows)


def _check_process_rows(rows):
    if not rows or any(len(row) < 5 or not row[1].strip().isdigit() for row in rows):
        raise CharacterDataError("WoW-Prozessliste konnte nicht eindeutig geprüft werden.")
    # The WoW Lua language server used by editors is not a game client.
    # Keep the conservative match for all other (including unknown) variants.
    clients = [
        f"{row[0]} (PID {row[1].strip()})"
        for row in rows
        if row[0].casefold() != "wowlua_ls.exe"
        and re.fullmatch(r"wow[^/\\]*\.exe", row[0], re.IGNORECASE)
    ]
    if clients:
        raise WowRunningError(
            "WoW läuft noch. Bitte alle WoW-Clients vollständig beenden.\n"
            "Erkannte Prozesse: " + ", ".join(clients)
        )


@contextmanager
def _edit_lock(path):
    lock = path.with_name("." + path.name + ".rptextstudio.lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise CharacterDataError("Datei wird bereits bearbeitet (oder Sperrdatei nach Abbruch).") from exc
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def _write_temp(path, raw, suffix) -> Path:
    with tempfile.NamedTemporaryFile(prefix=path.name + ".rptextstudio.", suffix=suffix,
                                     dir=path.parent, delete=False) as stream:
        result = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            result.unlink(missing_ok=True)
            raise
    return result


def apply_edit(plan: EditPlan, *, confirmed_closed: bool) -> Path | None:
    """After explicit confirmation: backup, verify current snapshot, atomic replace."""
    if not confirmed_closed:
        raise CharacterDataError("Bitte bestätigen, dass alle WoW-Clients geschlossen sind.")
    if not plan.changed:
        return None
    # Recreate the verified patch instead of trusting arbitrary plan bytes.
    checked = _prepare(plan.character, plan.addon, plan.locale, plan.key, plan.context,
                       plan.original, plan.after)
    if checked != plan:
        raise CharacterDataError("Änderungsvorschau ist nicht mehr konsistent.")
    return _save_verified_bytes(plan.character, plan.addon, plan.original, plan.updated,
                                confirmed_closed=confirmed_closed)


def _save_verified_bytes(character, addon, original, updated, *, confirmed_closed, read_snapshot=None):
    """Common single-file transaction; callers must first verify their patch."""
    if not confirmed_closed:
        raise CharacterDataError("Bitte bestätigen, dass alle WoW-Clients geschlossen sind.")
    if original == updated:
        return None
    read_snapshot = read_snapshot or read_personal_bytes
    path = personal_file(character, addon)
    assert_wow_closed()
    with _edit_lock(path):
        if read_snapshot(character, addon) != original:
            raise CharacterDataError("Datei wurde seit der Vorschau geändert. Bitte neu einlesen.")
        backup = _write_temp(path, original, ".bak")
        output = None
        try:
            output = _write_temp(path, updated, ".tmp")
            shutil.copymode(path, output)
            assert_wow_closed()
            if read_snapshot(character, addon) != original:
                raise CharacterDataError("Datei wurde während des Speicherns geändert. Bitte neu einlesen.")
            os.replace(output, path)
            if read_snapshot(character, addon) != updated:
                raise CharacterDataError("Datei nach dem Austausch erneut verändert. Sicherung prüfen.")
        except (OSError, CharacterDataError) as exc:
            raise CharacterDataError(f"Speichern nicht abgeschlossen: {exc}\nSicherung: {backup}") from exc
        finally:
            if output is not None:
                output.unlink(missing_ok=True)
    return backup
