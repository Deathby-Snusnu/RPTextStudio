"""Read-only local status and opt-in metadata probes.

Reports are assembled exclusively from fixed labels, catalog IDs and strictly
validated numeric versions. No raw exception, path, process name, profile,
model identifier, server response, or credential is included in a report.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import urllib.request

from addon_manager import known_addons
from ai_credentials import credentials
from ai_provider_settings import read_preferences, test_openai_access
from app_build_info import APP_VERSION, build_identity
from app_updates import check_for_update, ReleaseCheck
from character_generation import unique_pairs
from character_generation_openai import _fetch_with_deadline, MAX_RESPONSE_BYTES
from character_text_edit import assert_wow_closed, WowRunningError
from wow_detection import CLIENT_DIRS, discover_wow_installations, inspect_client, WoWInstallation
from wow_installations import load_paths
from wow_client_profiles import get_profile
from user_addon_manager import inspect_installed, check_installed


NOT_CHECKED = "Nicht geprüft"
FAILED = "Nicht prüfbar"
_CLIENT_TYPES = frozenset(CLIENT_DIRS.values()) | {"custom"}
_VERSION = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,9}){0,4}")
_INTERFACE = re.compile(r"[1-9][0-9]{3,6}(?:, ?[1-9][0-9]{3,6}){0,5}")


def _numeric(value, pattern=_VERSION):
    return value if isinstance(value, str) and pattern.fullmatch(value) else "unbekannt"


def process_status():
    try:
        assert_wow_closed()
    except WowRunningError:
        return "Möglicher WoW-Client läuft"
    except Exception:
        return FAILED
    return "Kein WoW-Client erkannt"


@dataclass(frozen=True)
class LocalStatus:
    # Only report-safe data. The selection/path lives separately in LocalScan.
    client: str
    confidence: str
    interface: str
    process: str
    provider: str
    model: str
    key: str
    addons: tuple[tuple[str, str, str, str, str], ...]
    addons_state: str


@dataclass(frozen=True)
class LocalScan:
    installations: tuple[WoWInstallation, ...]
    selected: WoWInstallation | None
    status: LocalStatus
    selection_missing: bool = False


def _ai_local():
    try:
        p = read_preferences()
        if p.provider == "ollama":
            return "Ollama", "Konfiguriert" if p.ollama_model else "Fehlt", "Nicht erforderlich"
        if p.provider == "openai":
            try:
                state = credentials().state()
                key = "Verfügbar" if state.key else FAILED if state.error else "Fehlt"
            except Exception:
                key = FAILED
            return "OpenAI", "Konfiguriert" if p.openai_model else "Fehlt", key
    except Exception:
        pass
    return FAILED, FAILED, FAILED


def _integrity(value):
    if value == "Gespeicherte Originaldateien stimmen überein (kein Online-Abgleich).":
        return "Lokale Referenz stimmt überein"
    if isinstance(value, str) and value.startswith(("Reparatur nötig:", "Dateien lokal geändert oder fehlen:", "TOC fehlt.")):
        return "Abweichung / Reparatur prüfen"
    return "Nicht verifiziert"


def _local_status(selected):
    client = confidence = interface = "Nicht ausgewählt"
    addons = ()
    addons_state = "Keine Installation ausgewählt"
    if selected:
        client = selected.client_type if selected.client_type in _CLIENT_TYPES else "custom"
        confidence = selected.confidence if selected.confidence in {"hoch", "mittel", "niedrig"} else "unbekannt"
        try:
            profile = get_profile(selected.client_root)
            interface = _numeric(profile.interface, _INTERFACE) if profile else "Nicht hinterlegt"
        except Exception:
            interface = FAILED
        try:
            if not selected.addons_path.is_dir():
                addons_state = "AddOns-Verzeichnis fehlt"
            else:
                allowed = frozenset(known_addons())
                addons = tuple(
                    (r.name, r.state if r.state in {"Installiert", "Version fehlt", "Nicht installiert"} else "Nicht lesbar",
                     _numeric(r.version), _numeric(r.interface, _INTERFACE), _integrity(r.integrity))
                    for r in inspect_installed(selected.addons_path) if r.name in allowed
                )
                addons_state = "Lokale Katalog-AddOns geprüft"
        except Exception:
            addons_state = FAILED
    return LocalStatus(client, confidence, interface, process_status(),
                       *_ai_local(), addons, addons_state)


def scan_local(root=None, manual=None):
    """Discover saved/standard hints only; a manual selection is never persisted."""
    installations = tuple(discover_wow_installations(
        load_paths(), custom_paths=tuple(p for p in (root, manual) if p is not None)))
    wanted = manual if manual is not None else root
    selected = None
    if wanted is not None:
        # Discovery also accepts parent and AddOns directories as hints.
        exact = inspect_client(Path(wanted), "diagnostics")
        if exact:
            selected = next((i for i in installations if i.client_root == exact.client_root), None)
        if selected is None and manual is not None:
            base = Path(manual).absolute()
            choices = [i for i in installations if base in i.client_root.parents]
            if len(choices) == 1:
                selected = choices[0]
    elif installations:
        selected = installations[0]
    return LocalScan(installations, selected, _local_status(selected),
                     wanted is not None and selected is None)


def app_release_status(result: ReleaseCheck | None):
    if result is None:
        return NOT_CHECKED
    try:
        latest = _numeric(result.latest_version)
        installed = _numeric(result.installed_version)
        if "unbekannt" in (latest, installed):
            return FAILED
        return ("Update verfügbar" if result.newer else "Kein neueres Release") + f" (Release {latest})"
    except Exception:
        return FAILED


def probe_app():
    try:
        return app_release_status(check_for_update())
    except Exception:
        return FAILED


def probe_addon(root, name):
    """Check one catalog addon only; no downloads or installation."""
    if name not in known_addons():
        return FAILED
    try:
        selected = inspect_client(Path(root), "diagnostics")
        if selected is None:
            return FAILED
        (r,) = check_installed(selected.addons_path, (name,), "stable")
        status = r.status if r.status in {
            "Update verfügbar", "Versionsgleich", "Lokal neuer", "Nicht installiert",
            "Unvergleichbar", "Nicht zugeordnet", "Kein Release / nicht verfügbar",
        } else FAILED
        return f"{status} (Release {_numeric(r.available)})"
    except Exception:
        return FAILED


def _ollama_installed(model, port):
    # Existing bounded multiprocessing transport: no proxy, redirects, or
    # non-loopback hosts. GET /api/tags never sends a prompt or model name.
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/tags", method="GET")
    raw = _fetch_with_deadline(req, 10, local=True)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError()
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise ValueError()
    names = set()
    for row in data["models"]:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            raise ValueError()
        names.add(row["name"])
    return model in names or (":" not in model.rsplit("/", 1)[-1] and model + ":latest" in names)


def probe_model(expected_provider):
    """Explicit metadata-only probe, never generation and never retry."""
    try:
        p = read_preferences()
        if (p.provider, expected_provider) == ("openai", "OpenAI"):
            key = credentials().state().key
            if not key:
                return "API-Key fehlt"
            test_openai_access(key, p.openai_model)
            return "Modell-Metadaten zugänglich (keine Generierung getestet)"
        if (p.provider, expected_provider) == ("ollama", "Ollama"):
            return ("Modell lokal gelistet (keine Generierung getestet)"
                    if _ollama_installed(p.ollama_model, p.ollama_port)
                    else "Modell nicht in lokaler Liste gefunden")
        return "Anbieter geändert oder nicht verfügbar – lokal aktualisieren"
    except Exception:
        return FAILED + " – KI-Einstellungen / Dienst prüfen"


def report_text(scan, app=NOT_CHECKED, addon_checks=None, ai=NOT_CHECKED):
    """Format the safe snapshot and explicitly obtained probe outcomes."""
    head = [
        f"RPTextStudio {APP_VERSION} · {build_identity()}",
        "Bereinigte Diagnose (Momentaufnahme; keine Schreibfreigabe)",
        f"App-Update: {app}",
    ]
    if scan is None:
        return "\n".join(head + ["Lokale Prüfung: Noch nicht verfügbar"])
    s = scan.status
    head += [
        "", "WoW", f"Erkannte Installationen: {len(scan.installations)}",
        f"Client-Typ: {s.client}", f"Erkennungssicherheit: {s.confidence}",
        f"Gespeicherte Interface-Vorgabe: {s.interface}",
        f"Prozessstatus: {s.process}", "", "KI",
        f"Anbieter: {s.provider}", f"Modell: {s.model} (Kennung ausgelassen)",
        f"API-Key: {s.key}", f"Metadatenprüfung: {ai}",
        "", "AddOns", s.addons_state,
    ]
    checks = addon_checks or {}
    for name, state, version, interface, integrity in s.addons:
        head.append(f"{name}: {state} | Version {version} | Interface {interface} | {integrity}")
        if name in checks:
            head.append(f"  GitHub (stabil): {checks[name]}")
    return "\n".join(head)
