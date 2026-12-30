"""Reviewed per-character personal text priority, independent of text pools."""
from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
from pathlib import Path
import math
import re

from character_texts import (
    ADDONS, MAX_BYTES, Character, CharacterDataError, _LiteralParser,
    _safe_path, decode_saved_variables, read_personal_bytes,
)
from character_text_edit import _field, _patch_source, _preview_diff, _save_verified_bytes

FIELD = "personalTextChance"
MIN_VERSIONS = {
    "RPChatMod": (0, 7, 9), "JaegerRP": (0, 7, 6), "PaladinRP": (0, 9, 6),
    "DruidenRP": (0, 5, 7), "HexerRP": (0, 7, 6), "MagierRP": (0, 2, 7),
    "KriegerRP": (0, 2, 7), "PriesterRP": (0, 2, 7),
    "SchurkenRP": (0, 2, 6), "SchamanenRP": (0, 2, 6),
}


def minimum_version(addon: str) -> str:
    return ".".join(map(str, MIN_VERSIONS[addon]))


def runtime_supported(client_root: Path, addon: str) -> bool:
    """Conservative local version check; never execute AddOn code."""
    if addon not in MIN_VERSIONS:
        return False
    toc = Path(client_root) / "Interface" / "AddOns" / addon / (addon + ".toc")
    if not _safe_path(toc, directory=False):
        return False
    try:
        with toc.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return False
        versions = re.findall(r"^## Version:[ \t]*(.*?)\r?$",
                              raw.decode("utf-8-sig"), re.MULTILINE)
        if len(versions) != 1:
            return False
        match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", versions[0].strip())
        return match is not None and tuple(map(int, match.groups())) >= MIN_VERSIONS[addon]
    except (OSError, UnicodeError, ValueError):
        return False


@dataclass(frozen=True)
class Priority:
    value: int
    state: str  # valid, default, invalid


def _priority(data) -> Priority:
    if FIELD not in data or data[FIELD] is None:
        return Priority(100, "default")
    value = data[FIELD]
    # The literal parser preserves non-integer numeric spelling as a tuple.
    # Lua accepts integral numeric values including 50.0 and 5e1.
    if isinstance(value, tuple) and len(value) == 2 and value[0] == "number":
        value = float(value[1])
    if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100 and value == int(value):
        return Priority(int(value), "valid")
    return Priority(100, "invalid")


def read_priority(snapshot: bytes, addon: str) -> Priority:
    if addon not in ADDONS:
        raise CharacterDataError("Nicht unterstütztes AddOn.")
    data = _LiteralParser(decode_saved_variables(snapshot)).parse(addon + "_CharacterDB")
    return _priority(data)


@dataclass(frozen=True)
class PriorityPlan:
    character: Character
    addon: str
    original: bytes
    updated: bytes
    before: Priority
    after: int

    @property
    def changed(self):
        return self.original != self.updated

    @property
    def placeholder_changed(self):
        return False

    @property
    def review_description(self):
        suffix = {"valid": "", "default": " (Standard)", "invalid": " (ungültiger Wert)"}[self.before.state]
        return f"Persönliche Textpriorität: {self.before.value}%{suffix} → {self.after}%"

    def diff(self):
        return _preview_diff(self.original, self.updated, self.addon)


def _prepare(character, addon, snapshot, value):
    if addon not in ADDONS or type(value) is not int or not 0 <= value <= 100:
        raise CharacterDataError("Persönliche Textpriorität muss eine ganze Zahl von 0 bis 100 sein.")
    source = decode_saved_variables(snapshot)
    parser = _LiteralParser(source, capture_spans=True)
    data = parser.parse(addon + "_CharacterDB")
    before = _priority(data)
    if before.value == value and before.state != "invalid":
        return PriorityPlan(character, addon, snapshot, snapshot, before, value)
    expected = deepcopy(data)
    expected[FIELD] = value
    table = parser.tables[()]
    if FIELD in data:
        field = _field(table, FIELD)
        patch = (field.value_start, field.value_end, str(value))
    else:
        patch = (table.opener_end, table.opener_end, f' ["{FIELD}"] = {value}, ')
    updated = (b"\xef\xbb\xbf" if snapshot.startswith(b"\xef\xbb\xbf") else b"") + _patch_source(source, [patch]).encode("utf-8")
    checked = _LiteralParser(decode_saved_variables(updated)).parse(addon + "_CharacterDB")
    if checked != expected or type(checked[FIELD]) is not int:
        raise CharacterDataError("Nachprüfung fehlgeschlagen: Änderung betrifft weitere Daten.")
    return PriorityPlan(character, addon, snapshot, updated, before, value)


def prepare_priority(character: Character, addon: str, snapshot: bytes | None, value: int, *, read_snapshot=None):
    if snapshot is None or (read_snapshot or read_personal_bytes)(character, addon) != snapshot:
        raise CharacterDataError("SavedVariables fehlen oder wurden geändert. Bitte neu einlesen.")
    if not runtime_supported(character.client_root, addon):
        raise CharacterDataError("Bitte zuerst ein kompatibles AddOn installieren.")
    return _prepare(character, addon, snapshot, value)


def apply_priority(plan: PriorityPlan, *, confirmed_closed: bool, read_snapshot=None):
    if not confirmed_closed:
        raise CharacterDataError("Bitte bestätigen, dass alle WoW-Clients geschlossen sind.")
    if _prepare(plan.character, plan.addon, plan.original, plan.after) != plan:
        raise CharacterDataError("Änderungsvorschau ist nicht mehr konsistent.")
    if not runtime_supported(plan.character.client_root, plan.addon):
        raise CharacterDataError("Kompatible AddOn-Version nicht mehr nachweisbar.")
    return _save_verified_bytes(plan.character, plan.addon, plan.original, plan.updated,
                                confirmed_closed=confirmed_closed, read_snapshot=read_snapshot)
