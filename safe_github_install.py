"""Atomic GitHub updates with explicit review and a local original-file baseline."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import json
import ntpath
import posixpath
import re
from datetime import datetime, timezone
import os
import shutil
import tempfile
import uuid
import xml.etree.ElementTree as ET

from addon_manager import known_addons, _files, _hash, _linked, InstallError
from wow_detection import inspect_client
from wow_client_profiles import preview_toc, ClientProfile

@dataclass(frozen=True)
class SafePlan:
    """Capture a preview, file hashes, and individually approved replacements."""

    name: str
    target: Path
    source: Path
    interface: str
    new_files: tuple[str, ...]
    protected: tuple[str, ...]
    toc_changed: bool
    source_hashes: tuple[tuple[str, str], ...]
    target_hashes: tuple[tuple[str, str], ...]
    upstream_hashes: tuple[tuple[str, str], ...]
    # Explicit, individually reviewed exceptions to the default file protection.
    approved_overwrites: tuple[str, ...] = ()
    # Changed upstream runtime files kept locally: an update may be incomplete.
    pending_runtime_updates: tuple[str, ...] = ()
    original_overwrites: tuple[str, ...] = ()

def _validate(name: str, staged: Path, target: Path, profile: ClientProfile):
    if name not in known_addons():
        raise InstallError("Unbekanntes RP-AddOn.")
    if target.name.casefold() != "addons" or target.parent.name.casefold() != "interface":
        raise InstallError("Ziel muss Interface/AddOns sein.")
    installation = inspect_client(target.parent.parent)
    if installation is None or not installation.verified or installation.client_root.resolve() != profile.client_root.resolve():
        raise InstallError("Ausgewählte WoW-Installation nicht bestätigt.")
    if any(_linked(p) for p in (target, *target.parents, staged, *staged.parents)):
        raise InstallError("Verknüpfte Verzeichnisse sind nicht zulässig.")
    if not staged.is_dir() or staged.resolve() == target.resolve() or target.resolve() in staged.resolve().parents:
        raise InstallError("Unsicherer Staging-Ordner.")
    if (target / name).exists() and not (target / name).is_dir():
        raise InstallError("Ziel ist kein AddOn-Verzeichnis.")

def _casefold_index(files: dict[str, Path]) -> dict[str, str]:
    result = {}
    for rel in files:
        key = rel.casefold()
        if key in result:
            raise InstallError("Mehrere Dateien unterscheiden sich nur durch Groß-/Kleinschreibung.")
        result[key] = rel
    return result


BASELINE = ".rptextstudio-baseline.json"
_HASH = re.compile(r"^[0-9a-f]{64}$")


def _baseline(files: dict[str, Path], name: str) -> dict[str, str]:
    """Only recorded, previously verified upstream bytes qualify as originals."""
    path = next((p for rel, p in files.items() if rel.casefold() == BASELINE.casefold()), None)
    try:
        if path is None or path.stat().st_size > 2 * 1024 * 1024:
            return {}
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("schema") != 1 or record.get("addon") != name:
            return {}
        hashes = record.get("files")
        if not isinstance(hashes, dict):
            return {}
        if any(not isinstance(k, str) or not isinstance(v, str) or not _HASH.fullmatch(v)
               for k, v in hashes.items()):
            return {}
        if len({k.casefold() for k in hashes}) != len(hashes):
            return {}
        return {k.casefold(): v for k, v in hashes.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _toc_refs(text: str) -> set[str]:
    return {line.strip().replace("\\", "/").casefold()
            for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")}


class _NoXMLDoctype(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("DOCTYPE ist nicht zulässig.")


def _validate_xml_refs(refs: set[str], files: dict[str, Path], index: dict[str, str]) -> None:
    pending = [rel for rel in refs if rel.endswith(".xml")]
    visited = set()
    while pending:
        rel = pending.pop()
        if rel in visited:
            continue
        visited.add(rel)
        try:
            parser = ET.XMLParser(target=_NoXMLDoctype())
            root = ET.fromstring(files[index[rel]].read_bytes(), parser=parser)
        except (ET.ParseError, OSError, ValueError) as exc:
            raise InstallError(f"XML-Paketdatei nicht lesbar: {rel}") from exc
        for element in root.iter():
            tag = element.tag.rsplit("}", 1)[-1]
            if tag not in ("Script", "Include"):
                continue
            ref = element.get("file")
            if ref is None and tag == "Script":
                continue
            if not ref or ntpath.isabs(ref) or ntpath.splitdrive(ref)[0]:
                raise InstallError(f"Ungültiger XML-Dateiverweis in {rel}.")
            dependency = posixpath.normpath(posixpath.join(posixpath.dirname(rel), ref.replace("\\", "/"))).casefold()
            if dependency == ".." or dependency.startswith("../") or dependency not in index:
                raise InstallError("XML verweist auf fehlende Paketdateien: " + dependency)
            if tag == "Include":
                pending.append(dependency)


def inspect_integrity(folder: Path, name: str) -> str:
    """Read-only diagnostic; a mismatch is not proof of stale rather than edited code."""
    try:
        files = _files(folder, runtime=False)
        index = _casefold_index(files)
        toc_rel = index.get((name + ".toc").casefold())
        if toc_rel is None:
            return "TOC fehlt."
        refs = _toc_refs(files[toc_rel].read_text(encoding="utf-8-sig"))
        missing = sorted(refs - index.keys())
        if missing:
            return "Reparatur nötig: fehlende TOC-Dateien: " + ", ".join(missing)
        baseline = _baseline(files, name)
        if not baseline:
            return "Dateistand nicht verifiziert (keine Referenz); Update/Reparatur prüfen."
        if not (refs | {toc_rel.casefold()}).issubset(baseline):
            return "Dateistand nicht vollständig verifiziert; Update/Reparatur prüfen."
        differences = [rel for rel, digest in baseline.items()
                       if rel not in index or _hash(files[index[rel]]) != digest]
        if differences:
            return "Dateien lokal geändert oder fehlen: " + ", ".join(sorted(differences))
        return "Gespeicherte Originaldateien stimmen überein (kein Online-Abgleich)."
    except (OSError, UnicodeError, InstallError, ValueError):
        return "Dateiintegrität nicht prüfbar."


def preview_safe_install(name: str, staged: Path, target: Path, profile: ClientProfile,
                         *, approved_overwrites: tuple[str, ...] = (),
                         upstream_hashes: tuple[tuple[str, str], ...] = ()) -> SafePlan:
    """Build a reviewable installation plan without modifying the target.

    ``target`` must be a verified client's Interface/AddOns directory and
    ``staged`` must contain the same-named TOC outside that directory.
    Existing differing non-TOC files require either a matching original-file
    reference or explicit approval in ``approved_overwrites``. The plan records source and target hashes;
    invalid selections and unsafe paths raise InstallError.
    """
    staged, target = Path(staged).absolute(), Path(target).absolute()
    _validate(name, staged, target, profile)
    src = _files(staged, runtime=True)
    dest = target / name
    old = _files(dest, runtime=False) if dest.exists() else {}
    toc = name + ".toc"
    if toc not in src:
        raise InstallError("Gleichnamige TOC fehlt im Staging.")
    src_names = _casefold_index(src)
    old_names = _casefold_index(old)
    upstream_file_hashes = {}
    for item in upstream_hashes:
        if not isinstance(item, tuple) or len(item) != 2:
            raise InstallError("Ungültige Staging-Metadaten.")
        rel, digest = item
        if not isinstance(rel, str) or not isinstance(digest, str):
            raise InstallError("Ungültige Staging-Metadaten.")
        key = rel.casefold()
        if not _HASH.fullmatch(digest) or key in upstream_file_hashes:
            raise InstallError("Ungültige Staging-Metadaten.")
        upstream_file_hashes[key] = digest
    old_toc = old_names.get(toc.casefold())
    upstream_toc = src[toc].read_text(encoding="utf-8-sig")
    preview_toc(upstream_toc, profile.interface, compatible=True)
    if old_toc is not None:
        # Validate that the existing TOC is parseable before preparing any changes.
        preview_toc(old[old_toc].read_text(encoding="utf-8-sig"), profile.interface, compatible=True)
    new = tuple(sorted(k for k in src if k.casefold() not in old_names))
    differences = tuple(sorted(
        k for k in src
        if k.casefold() in old_names
        and not k.casefold().endswith(".toc")
        and _hash(src[k]) != _hash(old[old_names[k.casefold()]])
    ))
    # Baseline stores only previously verified upstream bytes, never a guess
    # derived from TOC versions or from the current local content alone.
    baseline = _baseline(old, name)
    original = tuple(rel for rel in differences
                     if (baseline.get(rel.casefold()) == _hash(old[old_names[rel.casefold()]])
                         and upstream_file_hashes.get(rel.casefold()) == _hash(src[rel])))
    protected = tuple(rel for rel in differences if rel not in original)
    # A file may only be replaced if it was actually reported as protected
    # in THIS snapshot. TOC and new/unchanged files are never user-selectable.
    selected = tuple(sorted(set(approved_overwrites)))
    if len(selected) != len(approved_overwrites) or any(rel not in protected for rel in selected):
        raise InstallError("Ungültige Auswahl geschützter Dateien.")
    current_toc = old[old_toc].read_text(encoding="utf-8-sig") if old_toc is not None else upstream_toc
    # A changed upstream TOC (version, file list, metadata) must itself count
    # as an update. Keeping the old TOC would leave new Lua files unloaded.
    adapted = preview_toc(upstream_toc, profile.interface, compatible=True)
    # Warn about upstream Lua/XML dependencies left at their local revisions.
    # A new TOC alone does not make a mixed-version installation complete.
    toc_refs = _toc_refs(upstream_toc)
    missing = toc_refs - src_names.keys()
    if missing:
        raise InstallError("TOC verweist auf fehlende Paketdateien: " + ", ".join(sorted(missing)))
    _validate_xml_refs(toc_refs, src, src_names)
    # XML can include other runtime files. Conservatively review all staged
    # runtime differences for XML-driven addons, not just direct TOC entries.
    if any(rel.endswith(".xml") for rel in toc_refs):
        toc_refs.update(rel.casefold() for rel in src)
    pending = tuple(sorted(
        rel for rel in protected
        if rel not in selected and rel.casefold() in toc_refs
    ))
    return SafePlan(name, target, staged, profile.interface, new, protected,
                    adapted != current_toc,
                    tuple(sorted((k, _hash(v)) for k, v in src.items())),
                    tuple(sorted((k, _hash(v)) for k, v in old.items())),
                    tuple(sorted(upstream_hashes)), selected, pending, original)

def install_safe(plan: SafePlan, profile: ClientProfile) -> Path:
    """Apply an unchanged reviewed plan and return its backup directory.

    An existing addon folder is backed up before replacement. The source,
    target and profile are rechecked against the plan; changed inputs and plans
    with no applicable changes raise InstallError.
    """
    if preview_safe_install(plan.name, plan.source, plan.target, profile,
                            approved_overwrites=plan.approved_overwrites,
                            upstream_hashes=plan.upstream_hashes) != plan:
        raise InstallError("Dateien oder Installationsprofil wurden seit der Vorschau geändert.")
    if plan.pending_runtime_updates:
        raise InstallError("Update abgebrochen: erforderliche Dateien nicht freigegeben: "
                           + ", ".join(plan.pending_runtime_updates))
    if not plan.new_files and not plan.toc_changed and not plan.approved_overwrites and not plan.original_overwrites:
        raise InstallError("Keine sicheren Änderungen vorhanden.")
    target = plan.target
    dest = target / plan.name
    backups = target / ".addon-backups"
    if _linked(backups):
        raise InstallError("Unsicheres Backup-Verzeichnis.")
    token = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:10]
    backup = backups / token
    target.mkdir(parents=True, exist_ok=True)
    # Prepare beside target. Existing files are all preserved, including unknown formats.
    target.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".rpstudio-safe-", dir=target))
    ready = work / plan.name
    moved = False
    deployed = False
    manifest = {
        "timestamp": token, "names": [plan.name],
        "previously_installed": [plan.name] if dest.exists() else [],
        "status": "installing",
        "pending_runtime_updates": list(plan.pending_runtime_updates),
        "runtime_update_complete": not plan.pending_runtime_updates,
        "original_overwrites": list(plan.original_overwrites),
    }

    def write_manifest() -> None:
        temporary_manifest = backup / ".manifest.json.tmp"
        temporary_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        temporary_manifest.replace(backup / "manifest.json")

    try:
        if dest.exists():
            shutil.copytree(dest, ready, symlinks=False)
        else:
            ready.mkdir()
        incoming = _files(plan.source, runtime=True)
        for rel in plan.new_files:
            output = ready / rel
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(incoming[rel], output)
            if _hash(output) != dict(plan.source_hashes)[rel]:
                raise InstallError("Kopierprüfung fehlgeschlagen: " + rel)
        # The existing filename's spelling is preserved for case-insensitive
        # Windows volumes. Every explicit replacement is verified byte-for-byte.
        ready_names = _casefold_index(_files(ready, runtime=False))
        for rel in (*plan.original_overwrites, *plan.approved_overwrites):
            old_rel = ready_names.get(rel.casefold())
            if old_rel is None:
                raise InstallError("Freigegebene Datei fehlt bei der Vorbereitung: " + rel)
            output = ready / old_rel
            shutil.copy2(incoming[rel], output)
            if _hash(output) != dict(plan.source_hashes)[rel]:
                raise InstallError("Kopierprüfung fehlgeschlagen: " + rel)
        toc_rel = next(
            (rel for rel, _ in plan.target_hashes if rel.casefold() == (plan.name + ".toc").casefold()),
            plan.name + ".toc",
        )
        toc = ready / toc_rel
        # Write the complete reviewed upstream TOC, including new file entries
        # and the current version. Preserve its BOM/newlines, and adapt only
        # the Interface value to the selected WoW client.
        upstream_bytes = incoming[plan.name + ".toc"].read_bytes()
        upstream_toc = upstream_bytes.decode("utf-8-sig")
        changed = preview_toc(upstream_toc, plan.interface, compatible=True)
        toc.write_bytes((b"\xef\xbb\xbf" if upstream_bytes.startswith(b"\xef\xbb\xbf") else b"")
                        + changed.encode("utf-8"))
        # Rebuild the baseline inside the prepared directory so rollback restores
        # the previous reference alongside the previous addon. Never certify
        # preserved divergent files as originals.
        ready_index = _casefold_index(_files(ready, runtime=False))
        verified = {}
        upstream = {rel.casefold(): digest for rel, digest in plan.upstream_hashes}
        for rel, digest in plan.source_hashes:
            actual = ready_index.get(rel.casefold())
            if actual is None:
                raise InstallError("Paketdatei fehlt nach Vorbereitung: " + rel)
            actual_hash = _hash(ready / actual)
            upstream_hash = upstream.get(rel.casefold())
            if (upstream_hash is not None and upstream_hash == digest
                    and (rel.casefold() == (plan.name + ".toc").casefold()
                         or actual_hash == upstream_hash)):
                verified[rel] = actual_hash
        baseline_path = ready / BASELINE
        if BASELINE.casefold() in ready_index:
            baseline_path = ready / ready_index[BASELINE.casefold()]
        baseline_path.write_text(json.dumps({"schema": 1, "addon": plan.name,
                                            "files": verified}, indent=2), encoding="utf-8")
        if preview_safe_install(plan.name, plan.source, target, profile,
                                approved_overwrites=plan.approved_overwrites,
                                upstream_hashes=plan.upstream_hashes) != plan:
            raise InstallError("Dateien während der Vorbereitung geändert.")
        backup.mkdir(parents=True, exist_ok=False)
        write_manifest()
        if dest.exists():
            dest.rename(backup / plan.name)
            moved = True
        ready.rename(dest)
        deployed = True
        manifest["status"] = "complete"
        write_manifest()
        return backup
    except Exception:
        if deployed and dest.exists():
            shutil.rmtree(dest)
        if moved and (backup / plan.name).exists():
            (backup / plan.name).rename(dest)
        shutil.rmtree(backup, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
