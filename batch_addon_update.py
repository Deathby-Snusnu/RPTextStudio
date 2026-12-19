"""Conservative, jointly reviewed updates of existing catalog addons.

No protected file (including a locally changed/unverified TOC) is replaced by
this workflow. Use the individual review to resolve those conflicts.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile

from addon_manager import InstallError, known_addons, rollback, _files
from github_staging import stage, StagedAddon
from github_updates import compare_versions, parse_toc
from safe_github_install import SafePlan, preview_safe_install, install_safe, _baseline
from wow_client_profiles import ClientProfile


@dataclass(frozen=True)
class UpdateEntry:
    package: StagedAddon
    plan: SafePlan
    installed_version: str
    reason: str = ""

    @property
    def ready(self) -> bool:
        return not self.reason


@dataclass(frozen=True)
class UpdateBatch:
    target: Path
    profile: ClientProfile
    channel: str
    scratch: Path
    entries: tuple[UpdateEntry, ...]

    @property
    def ready(self) -> tuple[UpdateEntry, ...]:
        return tuple(entry for entry in self.entries if entry.ready)


def _entry(package: StagedAddon, target: Path, profile: ClientProfile) -> UpdateEntry:
    plan = preview_safe_install(package.name, package.directory, target, profile,
                                upstream_hashes=package.file_hashes)
    if plan.source_hashes != tuple(sorted(package.file_hashes)):
        raise InstallError(f"{package.name}: Paketdateien stimmen nicht mit dem Download überein.")
    # This operation is never allowed to turn into a first install.
    folder = target / package.name
    old = _files(folder, runtime=False)
    toc = package.name + ".toc"
    actual = next((rel for rel in old if rel.casefold() == toc.casefold()), None)
    if actual is None:
        raise InstallError(f"{package.name}: installierte TOC fehlt.")
    content = old[actual].read_bytes()
    digest = sha256(content).hexdigest()
    if dict(plan.target_hashes).get(actual) != digest:
        raise InstallError(f"{package.name}: lokale TOC wurde während der Prüfung geändert.")
    version, _ = parse_toc(content.decode("utf-8-sig"))
    cmp = compare_versions(version or "", package.version)
    if cmp is None:
        reason = "Versionsnummer nicht vergleichbar – einzeln prüfen"
    elif cmp > 0:
        reason = "Lokal neuer – kein automatisches Downgrade"
    elif plan.protected:
        reason = f"{len(plan.protected)} geschützte Dateien – einzeln prüfen"
    elif not (plan.new_files or plan.original_overwrites or plan.toc_changed):
        reason = "Keine Änderungen erforderlich"
    # install_safe writes the upstream TOC even when its normalized text
    # is unchanged. Protect local byte-level changes (BOM/line endings) too.
    elif _baseline(old, package.name).get(toc.casefold()) != digest:
        reason = "Lokale TOC geändert oder nicht verifiziert – einzeln prüfen"
    else:
        reason = ""
    return UpdateEntry(package, plan, version or "—", reason)


def prepare_updates(target: Path, profile: ClientProfile, channel: str,
                    names: tuple[str, ...], progress=lambda message: None) -> UpdateBatch:
    """Download all selected existing addons and produce a read-only review."""
    target = Path(target).absolute()
    if (not names or len(set(names)) != len(names)
            or any(name not in known_addons() for name in names)):
        raise InstallError("Bitte bekannte, installierte AddOns eindeutig auswählen.")
    scratch = Path(tempfile.mkdtemp(prefix="rptextstudio-batch-update-"))
    try:
        entries = []
        for i, name in enumerate(names, 1):
            progress(f"Prüfe {i}/{len(names)}: {name}")
            package = stage(name, channel, scratch / name)
            entries.append(_entry(package, target, profile))
        return UpdateBatch(target, profile, channel, scratch, tuple(entries))
    except Exception:
        shutil.rmtree(scratch, ignore_errors=True)
        raise


def install_updates(batch: UpdateBatch, progress=lambda message: None) -> tuple[Path, ...]:
    """Apply ready plans only after revalidating all of them.

    Earlier completed updates are rolled back best-effort if a later one
    fails. The existing rollback also retains the replaced copy separately.
    """
    ready = batch.ready
    if not ready:
        raise InstallError("Keine konfliktfreien Änderungen freigegeben.")
    for entry in ready:
        progress(f"Prüfe Vorschau erneut: {entry.package.name}")
        if _entry(entry.package, batch.target, batch.profile) != entry:
            raise InstallError(f"{entry.package.name}: Vorschau veraltet. Bitte neu prüfen.")
    backups = []
    try:
        for i, entry in enumerate(ready, 1):
            progress(f"Aktualisiere {i}/{len(ready)}: {entry.package.name}")
            backups.append(install_safe(entry.plan, batch.profile))
        return tuple(backups)
    except Exception as cause:
        failures = []
        for backup in reversed(backups):
            progress(f"Stelle Sicherung wieder her: {backup.name}")
            try:
                rollback(batch.target, backup)
            except Exception as exc:
                failures.append(f"{backup}: {exc}")
        if failures:
            raise InstallError("Update fehlgeschlagen; Wiederherstellung unvollständig. "
                               "Sicherungen nicht löschen. " + "; ".join(failures)
                               + "\nUrsache: " + str(cause)) from cause
        raise InstallError("Update fehlgeschlagen; zuvor abgeschlossene Updates "
                           "wurden zurückgenommen. Ursache: " + str(cause)) from cause


def discard_updates(batch: UpdateBatch) -> None:
    shutil.rmtree(batch.scratch, ignore_errors=True)
