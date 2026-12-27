"""Read-only app release checks. No executable download or launch capability."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re
import sys
from typing import Callable

from app_build_info import APP_VERSION
from github_request_manager import RequestGuardError, get_json

RELEASES_URL = "https://github.com/Deathby-Snusnu/RPTextStudio/releases"
LATEST_RELEASE_PATH = "/repos/Deathby-Snusnu/RPTextStudio/releases/latest"
_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})")
MAX_NOTES = 32_000
MANIFEST_NAME = "update-manifest.json"
SIGNATURE_NAME = "update-manifest.sig"
MAX_MANIFEST = 16 * 1024
SIGNATURE_SIZE = 64
MAX_INSTALLER = 512 * 1024 * 1024


class UpdateCheckError(RuntimeError):
    """User-facing, sanitized error. Never includes raw server data."""


def version_tuple(version: str) -> tuple[int, int, int]:
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise UpdateCheckError("Ungültige Versionskennung (erwartet: X.Y.Z).")
    major, minor, patch = (int(part) for part in version.split("."))
    return major, minor, patch


def startup_check_supported() -> bool:
    """Do not introduce network requests when working from source."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


@dataclass(frozen=True)
class ReleaseCheck:
    installed_version: str
    latest_version: str
    notes: str
    installer_size: int | None
    signed_assets_present: bool = False  # presence only, never a trust decision

    @property
    def newer(self) -> bool:
        return version_tuple(self.latest_version) > version_tuple(self.installed_version)

    @property
    def release_url(self) -> str:
        # Construct the URL from a strictly validated tag, not response-supplied links.
        version_tuple(self.latest_version)
        return f"{RELEASES_URL}/tag/v{self.latest_version}"


def _asset_size(data: dict, version: str, name: str, maximum: int, *, exact: int | None = None) -> int | None:
    assets = data.get("assets")
    if not isinstance(assets, list):
        return None
    matches = [asset for asset in assets if isinstance(asset, dict) and asset.get("name") == name]
    if len(matches) != 1:
        return None
    asset = matches[0]
    size = asset.get("size")
    expected = f"{RELEASES_URL}/download/v{version}/{name}"
    if (asset.get("state") != "uploaded" or asset.get("browser_download_url") != expected
            or type(size) is not int or not 0 < size <= maximum
            or (exact is not None and size != exact)):
        return None
    return size


def _installer_size(data: dict, version: str) -> int | None:
    return _asset_size(data, version, f"RPTextStudio-Setup-{version}.exe", MAX_INSTALLER)


def _signed_assets_present(data: dict, version: str) -> bool:
    return (_asset_size(data, version, MANIFEST_NAME, MAX_MANIFEST) is not None
            and _asset_size(data, version, SIGNATURE_NAME, SIGNATURE_SIZE,
                            exact=SIGNATURE_SIZE) is not None)


def _check_error(exc: RequestGuardError) -> UpdateCheckError:
    message = str(exc)
    if "Limit" in message:
        return UpdateCheckError("GitHub-API-Limit erreicht. Bitte später erneut prüfen.")
    if "nicht öffentlich verfügbar" in message:
        return UpdateCheckError("Kein öffentlich verfügbarer stabiler Release gefunden.")
    if "verweigert" in message:
        return UpdateCheckError("GitHub-Zugriff verweigert. Bitte später erneut prüfen.")
    return UpdateCheckError("GitHub konnte nicht abgefragt werden. Verbindung prüfen und erneut versuchen.")


def check_for_update(installed_version: str = APP_VERSION,
                     *, fetch: Callable | None = None) -> ReleaseCheck:
    """Check only the official latest stable release using the shared API guard.

    A failed or invalid response is never treated as 'up to date'. Release assets
    are informational only; this deliberately does not establish installer trust.
    """
    version_tuple(installed_version)
    try:
        data = (fetch or get_json)(LATEST_RELEASE_PATH)
    except RequestGuardError as exc:
        raise _check_error(exc) from None
    if not isinstance(data, dict):
        raise UpdateCheckError("Ungültige GitHub-Release-Antwort.")
    if data.get("draft") is not False or data.get("prerelease") is not False:
        raise UpdateCheckError("Kein veröffentlichter stabiler Release gefunden.")
    published = data.get("published_at")
    try:
        if not isinstance(published, str) or not published:
            raise ValueError
        if datetime.fromisoformat(published.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError
    except ValueError:
        raise UpdateCheckError("Veröffentlichungsstatus des Releases nicht verifizierbar.") from None
    tag = data.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise UpdateCheckError("Der Release hat keine gültige Versionskennung.")
    version = tag[1:]
    version_tuple(version)
    notes = data.get("body")
    notes = notes.strip() if isinstance(notes, str) else ""
    if len(notes) > MAX_NOTES:
        notes = notes[:MAX_NOTES] + "\n\n[gekürzt – vollständige Hinweise im Browser]"
    size = _installer_size(data, version)
    return ReleaseCheck(installed_version, version, notes, size,
                        size is not None and _signed_assets_present(data, version))
