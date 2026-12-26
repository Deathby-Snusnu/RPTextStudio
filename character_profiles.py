"""Portable RP lore profiles, independent of all WoW and API data.

The local association is deliberately outside the portable profile. No profile
operation reads or writes SavedVariables or contacts any service.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, fields
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unicodedata

from character_texts import Character, _safe_path
from wow_installations import settings_path

SCHEMA = 1
FORMAT = "rptextstudio-character-profile"
MAX_BYTES = 128 * 1024
# Limits protect the future prompt budget as well as local import handling.
TEXT_LIMITS = {
    "name": 120, "race": 120, "character_class": 120, "gender": 120,
    "specialization": 120, "professions": 300, "lore": 8000,
    "personality": 2000, "relationships": 2000, "companions": 1000,
    "music": 1000, "speech": 2000, "avoid": 2000,
}
MULTILINE = {"lore", "personality", "relationships", "companions", "music", "speech", "avoid"}


class ProfileError(ValueError):
    """Invalid or unsafe profile data, or stale editor snapshot."""


@dataclass(frozen=True)
class CharacterStyle:
    humor: int = 50
    dialect: int = 50
    epic: int = 50
    lore_reference: int = 50
    irony: int = 50
    emote_share: int = 50


@dataclass(frozen=True)
class CharacterProfile:
    name: str
    race: str = ""
    character_class: str = ""
    gender: str = ""
    specialization: str = ""
    professions: str = ""
    lore: str = ""
    personality: str = ""
    relationships: str = ""
    companions: str = ""
    music: str = ""
    speech: str = ""
    avoid: str = ""
    style: CharacterStyle = CharacterStyle()


@dataclass(frozen=True)
class ProfileSnapshot:
    profile: CharacterProfile | None
    raw: bytes | None


def default_profile(character: Character) -> CharacterProfile:
    """Only the in-game character name is inferred. All lore is user supplied."""
    return CharacterProfile(name=character.name)


def profile_directory() -> Path:
    return settings_path().with_name("character_profiles")


def profile_path(character: Character, directory: Path | None = None) -> Path:
    """Bind to the exact local client/account/realm/character, not an AddOn.

    Hash the normalized identity so imported lore cannot influence filenames;
    the exported JSON itself contains no local binding.
    """
    parts = [os.path.normcase(os.path.normpath(str(Path(character.client_root).absolute()))),
             *(os.path.normcase(value) for value in (character.account, character.realm, character.name))]
    identity = json.dumps(parts, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    key = hashlib.sha256(identity).hexdigest()
    base = Path(directory) if directory is not None else profile_directory()
    return base.absolute() / f"{key}.json"


def validate_profile(profile: CharacterProfile) -> None:
    if type(profile) is not CharacterProfile or type(profile.style) is not CharacterStyle:
        raise ProfileError("Ungültiges Charakterprofil.")
    for name, limit in TEXT_LIMITS.items():
        value = getattr(profile, name)
        if not isinstance(value, str) or len(value) > limit:
            raise ProfileError(f"Profilfeld {name}: maximal {limit} Zeichen.")
        if any(unicodedata.category(c) in {"Cc", "Cs"}
               and not (name in MULTILINE and c in "\n\t") for c in value):
            raise ProfileError(f"Profilfeld {name}: unzulässige Steuerzeichen.")
    if not profile.name.strip():
        raise ProfileError("Bitte einen RP-Charakternamen eingeben.")
    for field in fields(CharacterStyle):
        value = getattr(profile.style, field.name)
        if type(value) is not int or not 0 <= value <= 100:
            raise ProfileError(f"Stilwert {field.name}: Ganzzahl zwischen 0 und 100 erwartet.")


def serialize_profile(profile: CharacterProfile) -> bytes:
    validate_profile(profile)
    raw = (json.dumps({"format": FORMAT, "schema": SCHEMA, "profile": asdict(profile)},
                      ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ProfileError("Charakterprofil ist zu groß.")
    return raw


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProfileError("Doppelte JSON-Felder im Charakterprofil.")
        result[key] = value
    return result


def parse_profile(raw: bytes) -> CharacterProfile:
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ProfileError("Charakterprofil ist zu groß oder nicht lesbar.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_pairs)
    except ProfileError:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ProfileError("Ungültige JSON-Profildatei.") from exc
    if (type(data) is not dict or set(data) != {"format", "schema", "profile"}
            or data["format"] != FORMAT or type(data["schema"]) is not int
            or data["schema"] != SCHEMA):
        raise ProfileError("Unbekanntes Profilformat oder nicht unterstützte Version.")
    profile = data["profile"]
    if type(profile) is not dict or set(profile) != set(TEXT_LIMITS) | {"style"}:
        raise ProfileError("Unbekannte oder fehlende Profilfelder.")
    style = profile["style"]
    if type(style) is not dict or set(style) != {f.name for f in fields(CharacterStyle)}:
        raise ProfileError("Unbekannte oder fehlende Stilregler.")
    result = CharacterProfile(**{k: v for k, v in profile.items() if k != "style"},
                              style=CharacterStyle(**style))
    validate_profile(result)
    return result


def _check_directory(path: Path, *, create: bool = False) -> bool:
    """Require a local, non-linked existing ancestor before creating directories."""
    missing = []
    current = path
    while True:
        try:
            current.lstat()
        except FileNotFoundError:
            missing.append(current)
            if current == current.parent:
                raise ProfileError("Profilordner nicht erreichbar.")
            current = current.parent
        else:
            break
    if not _safe_path(current, directory=True):
        raise ProfileError("Profilordner ist kein lokaler, unverlinkter Ordner.")
    if missing and not create:
        return False
    for folder in reversed(missing):
        folder.mkdir(exist_ok=True)
        if not _safe_path(folder, directory=True):
            raise ProfileError("Profilordner ist kein lokaler, unverlinkter Ordner.")
    return True


def _read_optional(path: Path) -> bytes | None:
    if not _check_directory(path.parent):
        return None
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    if not _safe_path(path, directory=False):
        raise ProfileError("Profil ist keine lokale, unverlinkte Datei.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ProfileError("Charakterprofil ist zu groß.")
    return raw


def read_profile_file(path: Path) -> CharacterProfile:
    path = Path(path).absolute()
    if path.suffix.casefold() != ".json":
        raise ProfileError("Bitte eine JSON-Profildatei auswählen.")
    raw = _read_optional(path)
    if raw is None:
        raise ProfileError("Profildatei nicht gefunden.")
    return parse_profile(raw)


def write_profile_file(path: Path, profile: CharacterProfile) -> None:
    """Explicit portable export. Never overwrite another file."""
    path = Path(path).absolute()
    raw = serialize_profile(profile)
    if path.suffix.casefold() != ".json" or not _check_directory(path.parent):
        raise ProfileError("Bitte eine neue lokale JSON-Datei auswählen.")
    # Exclusive creation refuses existing files, including links.
    created = False
    try:
        with path.open("xb") as stream:
            created = True
            stream.write(raw)
            stream.flush()
    except OSError:
        if created:
            path.unlink(missing_ok=True)
        raise


def load_profile(character: Character, directory: Path | None = None) -> ProfileSnapshot:
    raw = _read_optional(profile_path(character, directory))
    return ProfileSnapshot(parse_profile(raw) if raw is not None else None, raw)


def _require_snapshot(path: Path, expected: ProfileSnapshot) -> None:
    if _read_optional(path) != expected.raw:
        raise ProfileError("Profil wurde inzwischen geändert. Bitte Dialog neu öffnen.")


@contextmanager
def _profile_lock(path: Path):
    _check_directory(path.parent, create=True)
    lock = path.with_suffix(".lock")
    try:
        lock.lstat()
    except FileNotFoundError:
        pass
    else:
        if not _safe_path(lock, directory=False):
            raise ProfileError("Profilsperre ist keine lokale, unverlinkte Datei.")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(lock, flags, 0o600)
    with os.fdopen(fd, "r+b") as stream:
        if not _safe_path(lock, directory=False):
            raise ProfileError("Profilsperre ist keine lokale, unverlinkte Datei.")
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def save_profile(character: Character, profile: CharacterProfile, expected: ProfileSnapshot,
                 directory: Path | None = None) -> ProfileSnapshot:
    """Write only the selected app-local profile atomically after a stale check."""
    raw = serialize_profile(profile)
    path = profile_path(character, directory)
    with _profile_lock(path):
        _require_snapshot(path, expected)
        if raw == expected.raw:
            return expected
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", prefix=".profile-", suffix=".tmp",
                                             dir=path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            _require_snapshot(path, expected)
            tmp.replace(path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    return ProfileSnapshot(profile, raw)


def remove_profile(character: Character, expected: ProfileSnapshot,
                   directory: Path | None = None) -> None:
    """Remove only a previously loaded, explicitly selected local profile."""
    path = profile_path(character, directory)
    with _profile_lock(path):
        _require_snapshot(path, expected)
        if expected.raw is not None:
            path.unlink()
