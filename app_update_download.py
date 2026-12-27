"""Stage a proven newer stable installer, without ever executing it.

Only explicit callers may start a download. The GUI launch integration rechecks the staged signature and installer hash
under Windows sharing locks before running anything.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import re
import http.client
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from app_build_info import APP_VERSION
from app_updates import LATEST_RELEASE_PATH, RELEASES_URL, UpdateCheckError, check_for_update
from github_request_manager import RequestGuardError, get_json
from update_trust import (MANIFEST_NAME, MAX_INSTALLER, MAX_MANIFEST, SIGNATURE_NAME,
                          SIGNATURE_SIZE, InstallerManifest, UpdateCancelled, UpdateTrustError,
                          _keys, check_directory, installer_name, read_regular, verify_installer,
                          verify_manifest)

CDN_HOSTS = frozenset({"release-assets.githubusercontent.com", "objects.githubusercontent.com",
                       "github-releases.githubusercontent.com"})
CHUNK = 256 * 1024
TIMEOUT = 15
TOTAL_TIMEOUT = 300


@dataclass(frozen=True)
class ReleaseAsset:
    name: str
    url: str
    size: int


@dataclass(frozen=True)
class StagedUpdate:
    directory: Path
    version: str
    commit: str

    @property
    def installer(self) -> Path:
        return self.directory / installer_name(self.version)


def _asset_url(version: str, name: str) -> str:
    allowed = {installer_name(version), MANIFEST_NAME, SIGNATURE_NAME}
    if name not in allowed:
        raise UpdateTrustError("Unzulässiger Update-Dateiname.")
    return f"{RELEASES_URL}/download/v{version}/{name}"


def _asset(data: dict, version: str, name: str, maximum: int, *, exact: int | None = None) -> ReleaseAsset:
    assets = data.get("assets")
    if not isinstance(assets, list):
        raise UpdateTrustError("Release-Dateien fehlen.")
    matches = [item for item in assets if isinstance(item, dict) and item.get("name") == name]
    if len(matches) != 1:
        raise UpdateTrustError(f"Erforderliche Release-Datei fehlt oder ist nicht eindeutig: {name}")
    item = matches[0]
    url = _asset_url(version, name)
    size = item.get("size")
    if (item.get("state") != "uploaded" or item.get("browser_download_url") != url
            or type(size) is not int or not 0 < size <= maximum or (exact is not None and size != exact)):
        raise UpdateTrustError("Ungültige Adresse, Größe oder Upload-Status der Release-Datei.")
    return ReleaseAsset(name, url, size)


def _allowed_url(url: str, initial: str) -> bool:
    # First URL is constructed from the official repository and exact version/name.
    # A redirect may only use the normal GitHub asset CDN hosts over HTTPS.
    try:
        split = urlsplit(url)
        if (split.scheme != "https" or split.username is not None or split.password is not None
                or split.port not in (None, 443) or split.fragment):
            return False
        return url == initial or split.hostname in CDN_HOSTS
    except (ValueError, TypeError):
        return False


class _AssetRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, initial: str):
        super().__init__()
        self.initial = initial

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed_url(newurl, self.initial):
            raise UpdateTrustError("Download-Umleitung außerhalb der vorgesehenen GitHub-HTTPS-Adressen.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _cancelled(cancel) -> None:
    if cancel is not None and cancel():
        raise UpdateCancelled("Update-Download abgebrochen.")


def _download(asset: ReleaseAsset, destination: Path, *, cancel=None, progress=None) -> None:
    # No GitHub token, cookies, OpenAI key or other application credentials.
    match = re.fullmatch(re.escape(RELEASES_URL) + r"/download/v([^/]+)/([^/]+)", asset.url)
    if (not match or match[2] != asset.name or asset.url != _asset_url(match[1], asset.name)
            or type(asset.size) is not int or not 0 < asset.size <= MAX_INSTALLER):
        raise UpdateTrustError("Unzulässige Download-Adresse oder -Größe.")
    headers = {"User-Agent": "RPTextStudio-AppUpdate", "Accept-Encoding": "identity"}
    request = urllib.request.Request(asset.url, headers=headers)
    opener = urllib.request.build_opener(_AssetRedirect(asset.url))
    deadline = time.monotonic() + TOTAL_TIMEOUT
    _cancelled(cancel)
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if not _allowed_url(response.geturl(), asset.url) or response.getcode() != 200:
                raise UpdateTrustError("Ungültige Download-Antwort.")
            length = response.headers.get("Content-Length")
            if length is not None and (not length.isdecimal() or len(length) > 12 or int(length) != asset.size):
                raise UpdateTrustError("Download-Größe stimmt nicht mit der Release-Datei überein.")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise UpdateTrustError("Unerwartete Download-Kodierung.")
            total = 0
            with destination.open("xb") as stream:
                while True:
                    _cancelled(cancel)
                    if time.monotonic() > deadline:
                        raise UpdateTrustError("Zeitlimit für Update-Download erreicht.")
                    # Read at most one byte past the declared size to detect oversize.
                    read = getattr(response, "read1", response.read)
                    chunk = read(min(CHUNK, asset.size - total + 1))
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > asset.size:
                        raise UpdateTrustError("Download ist größer als angekündigt.")
                    stream.write(chunk)
                    if progress is not None:
                        progress(asset.name, total, asset.size)
            if total != asset.size:
                raise UpdateTrustError("Update-Download ist unvollständig.")
    except (urllib.error.URLError, OSError, TimeoutError, ValueError, http.client.HTTPException):
        raise UpdateTrustError("Update-Download fehlgeschlagen. Verbindung und freien Speicher prüfen.") from None


def _fresh(path: str):
    return get_json(path, fresh=True, anonymous=True)


def verify_staged(staged: StagedUpdate, *, installed_version=APP_VERSION,
                  keys_hex: tuple[str, ...] | None = None) -> InstallerManifest:
    """Revalidate all three staged files from disk. No launch or trust bypass."""
    check_directory(staged.directory)
    expected = {MANIFEST_NAME, SIGNATURE_NAME, installer_name(staged.version)}
    try:
        if {path.name for path in staged.directory.iterdir()} != expected:
            raise UpdateTrustError("Unerwartete oder fehlende Dateien im Update-Verzeichnis.")
    except OSError:
        raise UpdateTrustError("Update-Verzeichnis nicht lesbar.") from None
    raw = read_regular(staged.directory / MANIFEST_NAME, MAX_MANIFEST)
    signature = read_regular(staged.directory / SIGNATURE_NAME, SIGNATURE_SIZE, exact=SIGNATURE_SIZE)
    manifest = verify_manifest(raw, signature, expected_version=staged.version, expected_commit=staged.commit,
                               installed_version=installed_version, keys_hex=keys_hex)
    verify_installer(staged.installer, manifest)
    return manifest


def stage_update(version: str, *, installed_version=APP_VERSION, keys_hex: tuple[str, ...] | None = None,
                 fetch=None, download=None, cancel=None, progress=None) -> StagedUpdate:
    """Fetch fresh stable-release metadata, then signed manifest, then installer.

    The caller owns/cleans successful staging directories. Failed or cancelled
    downloads are removed. A missing key fails before any network request.
    Injection arguments support isolated tests; production uses embedded keys.
    """
    _keys(keys_hex)
    installer = installer_name(version)
    _cancelled(cancel)
    fetch = fetch or _fresh
    download = download or _download
    try:
        data = fetch(LATEST_RELEASE_PATH)
        release = check_for_update(installed_version, fetch=lambda _: data)
        if not release.newer or release.latest_version != version:
            raise UpdateTrustError("Der veröffentlichte stabile Release hat sich geändert. Bitte erneut prüfen.")
        metadata = _asset(data, version, MANIFEST_NAME, MAX_MANIFEST)
        signature = _asset(data, version, SIGNATURE_NAME, SIGNATURE_SIZE, exact=SIGNATURE_SIZE)
        executable = _asset(data, version, installer, MAX_INSTALLER)
        _cancelled(cancel)
        tag = fetch(f"/repos/Deathby-Snusnu/RPTextStudio/commits/v{version}")
        commit = tag.get("sha") if isinstance(tag, dict) else None
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise UpdateTrustError("Tag-Commit des Releases konnte nicht eindeutig geprüft werden.")
    except (RequestGuardError, UpdateCheckError):
        raise UpdateTrustError("Stabiler GitHub-Release konnte nicht frisch und eindeutig geprüft werden.") from None
    _cancelled(cancel)
    try:
        directory = Path(tempfile.mkdtemp(prefix="RPTextStudio-update-")).resolve()
    except OSError:
        raise UpdateTrustError("Temporäres Update-Verzeichnis konnte nicht erstellt werden.") from None
    staged = StagedUpdate(directory, version, commit)
    try:
        check_directory(directory)
        for asset in (metadata, signature):
            _cancelled(cancel)
            download(asset, directory / asset.name, cancel=cancel, progress=progress)
        # Signature must be valid before downloading any executable bytes.
        raw = read_regular(directory / metadata.name, MAX_MANIFEST, exact=metadata.size)
        sig = read_regular(directory / signature.name, SIGNATURE_SIZE, exact=SIGNATURE_SIZE)
        manifest = verify_manifest(raw, sig, expected_version=version, expected_commit=commit,
                                   installed_version=installed_version, keys_hex=keys_hex)
        if executable.size != manifest.size:
            raise UpdateTrustError("Angekündigte Installergröße stimmt nicht mit dem signierten Manifest überein.")
        _cancelled(cancel)
        download(executable, staged.installer, cancel=cancel, progress=progress)
        _cancelled(cancel)
        verify_staged(staged, installed_version=installed_version, keys_hex=keys_hex)
        _cancelled(cancel)
        return staged
    except BaseException:
        # Only the unique directory created by this call; never an arbitrary destination.
        shutil.rmtree(directory, ignore_errors=True)
        raise
