"""Verify an independently signed installer manifest; never execute files."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
import re
from pathlib import Path
import stat

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app_updates import UpdateCheckError, version_tuple
from trusted_update_keys import TRUSTED_PUBLIC_KEYS_HEX

REPOSITORY = "Deathby-Snusnu/RPTextStudio"
MANIFEST_NAME = "update-manifest.json"
SIGNATURE_NAME = "update-manifest.sig"
MAX_MANIFEST = 16 * 1024
SIGNATURE_SIZE = 64
MAX_INSTALLER = 512 * 1024 * 1024
HEX_64 = re.compile(r"[0-9a-f]{64}")
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")


class UpdateTrustError(RuntimeError):
    """Sanitized failure; a failed check never permits an update."""


class UpdateCancelled(UpdateTrustError):
    pass


def _version(version: str) -> tuple[int, int, int]:
    try:
        return version_tuple(version)
    except UpdateCheckError:
        raise UpdateTrustError("Ungültige Update-Versionskennung.") from None


def installer_name(version: str) -> str:
    _version(version)
    return f"RPTextStudio-Setup-{version}.exe"


def _keys(keys_hex: tuple[str, ...] | None = None) -> tuple[Ed25519PublicKey, ...]:
    values = TRUSTED_PUBLIC_KEYS_HEX if keys_hex is None else keys_hex
    if not values:
        raise UpdateTrustError("Kein vertrauenswürdiger Update-Prüfschlüssel eingerichtet.")
    if (not isinstance(values, tuple) or len(values) > 8
            or any(not isinstance(key, str) or not HEX_64.fullmatch(key) for key in values)
            or len(set(values)) != len(values)):
        raise UpdateTrustError("Konfiguration der Update-Prüfschlüssel ungültig.")
    return tuple(Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)) for key in values)


def trust_configured() -> bool:
    try:
        _keys()
        return True
    except UpdateTrustError:
        return False


@dataclass(frozen=True)
class InstallerManifest:
    version: str
    commit: str
    size: int
    sha256: str

    @property
    def name(self) -> str:
        return installer_name(self.version)


def manifest_bytes(manifest: InstallerManifest) -> bytes:
    """One deterministic wire format, shared by signer and verifier."""
    _version(manifest.version)
    if (not isinstance(manifest.commit, str) or not COMMIT_SHA.fullmatch(manifest.commit)
            or type(manifest.size) is not int or not 0 < manifest.size <= MAX_INSTALLER
            or not isinstance(manifest.sha256, str) or not HEX_64.fullmatch(manifest.sha256)):
        raise UpdateTrustError("Ungültige signierte Installer-Metadaten.")
    data = {"schema": 1, "repository": REPOSITORY, "version": manifest.version,
            "commit": manifest.commit, "installer": {"name": manifest.name,
                "size": manifest.size, "sha256": manifest.sha256}}
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def verify_manifest(raw: bytes, signature: bytes, *, expected_version: str,
                    expected_commit: str, installed_version: str,
                    keys_hex: tuple[str, ...] | None = None) -> InstallerManifest:
    """Require a valid signature from an embedded key before parsing the manifest."""
    if _version(expected_version) <= _version(installed_version):
        raise UpdateTrustError("Eine Neuinstallation derselben Version oder ein Downgrade ist nicht zulässig.")
    if not isinstance(expected_commit, str) or not COMMIT_SHA.fullmatch(expected_commit):
        raise UpdateTrustError("Release-Commit nicht eindeutig.")
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_MANIFEST:
        raise UpdateTrustError("Update-Manifest fehlt oder ist zu groß.")
    if not isinstance(signature, bytes) or len(signature) != SIGNATURE_SIZE:
        raise UpdateTrustError("Update-Signatur fehlt oder ist ungültig.")
    for key in _keys(keys_hex):
        try:
            key.verify(signature, raw)
            break
        except InvalidSignature:
            continue
    else:
        raise UpdateTrustError("Update-Signatur konnte nicht mit einem vertrauenswürdigen Schlüssel geprüft werden.")
    try:
        data = json.loads(raw.decode("ascii"), object_pairs_hook=_unique_pairs)
        if (not isinstance(data, dict)
                or set(data) != {"schema", "repository", "version", "commit", "installer"}
                or type(data["schema"]) is not int or data["schema"] != 1
                or data["repository"] != REPOSITORY
                or data["version"] != expected_version or data["commit"] != expected_commit):
            raise ValueError
        installer = data["installer"]
        if not isinstance(installer, dict) or set(installer) != {"name", "size", "sha256"}:
            raise ValueError
        result = InstallerManifest(data["version"], data["commit"], installer["size"], installer["sha256"])
        if installer["name"] != result.name or raw != manifest_bytes(result):
            raise ValueError
        return result
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError, UpdateTrustError):
        raise UpdateTrustError("Signiertes Manifest passt nicht exakt zu Repository, Version, Commit und Dateiformat.") from None


def _ordinary(stat_info, *, directory: bool = False) -> bool:
    """Reject symlinks, Windows reparse points and hard-linked files."""
    reparse = getattr(stat_info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    if directory:
        return stat.S_ISDIR(stat_info.st_mode) and not reparse
    return stat.S_ISREG(stat_info.st_mode) and not reparse and stat_info.st_nlink == 1


def check_directory(path: Path) -> None:
    try:
        if not _ordinary(path.lstat(), directory=True):
            raise UpdateTrustError("Update-Verzeichnis ist kein gewöhnliches lokales Verzeichnis.")
    except OSError:
        raise UpdateTrustError("Update-Verzeichnis nicht lesbar.") from None


def read_regular(path: Path, maximum: int, *, exact: int | None = None) -> bytes:
    try:
        before = path.lstat()
        if not _ordinary(before) or not 0 < before.st_size <= maximum or (exact is not None and before.st_size != exact):
            raise UpdateTrustError("Update-Datei fehlt, ist verlinkt oder hat eine ungültige Größe.")
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            if (not _ordinary(opened) or not os.path.samestat(before, opened)
                    or opened.st_size != before.st_size):
                raise UpdateTrustError("Update-Datei wurde ausgetauscht.")
            data = stream.read(maximum + 1)
            after = os.fstat(stream.fileno())
        final = path.lstat()
        if (len(data) != before.st_size or not _ordinary(final) or not os.path.samestat(before, final)
                or after.st_mtime_ns != before.st_mtime_ns or final.st_mtime_ns != before.st_mtime_ns
                or final.st_size != before.st_size):
            raise UpdateTrustError("Update-Datei wurde verändert oder unvollständig gelesen.")
        return data
    except OSError:
        raise UpdateTrustError("Update-Datei nicht lesbar.") from None


def installer_digest(path: Path, *, expected_size: int | None = None) -> tuple[int, str]:
    """Bounded SHA-256, with file identity/size and basic executable header checks."""
    try:
        before = path.lstat()
        if (not _ordinary(before) or not 2 <= before.st_size <= MAX_INSTALLER
                or (expected_size is not None and before.st_size != expected_size)):
            raise UpdateTrustError("Installer fehlt, ist verlinkt oder hat eine falsche Größe.")
        digest = hashlib.sha256()
        total = 0
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            if (not _ordinary(opened) or not os.path.samestat(before, opened)
                    or opened.st_size != before.st_size):
                raise UpdateTrustError("Installer wurde ausgetauscht.")
            if stream.read(2) != b"MZ":
                raise UpdateTrustError("Installer ist keine erwartete Windows-EXE.")
            stream.seek(0)
            while chunk := stream.read(1024 * 1024):
                total += len(chunk)
                if total > before.st_size:
                    raise UpdateTrustError("Installergröße hat sich geändert.")
                digest.update(chunk)
            after = os.fstat(stream.fileno())
        final = path.lstat()
        if (total != before.st_size or not _ordinary(final) or not os.path.samestat(before, final)
                or after.st_mtime_ns != before.st_mtime_ns or final.st_mtime_ns != before.st_mtime_ns
                or final.st_size != total):
            raise UpdateTrustError("Installer wurde während der Prüfung verändert.")
        return total, digest.hexdigest()
    except OSError:
        raise UpdateTrustError("Installer konnte nicht gelesen werden.") from None


def verify_installer(path: Path, manifest: InstallerManifest) -> None:
    if path.name != manifest.name:
        raise UpdateTrustError("Installer-Dateiname stimmt nicht mit dem Manifest überein.")
    _, digest = installer_digest(path, expected_size=manifest.size)
    if digest != manifest.sha256:
        raise UpdateTrustError("SHA-256 des Installers stimmt nicht mit dem signierten Manifest überein.")
