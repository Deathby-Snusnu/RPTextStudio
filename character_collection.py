"""Bounded, review-first jobs for a single character/AddOn collection.

A job is local until the user consents to its exact requests. Each request is
independently validated; no retry or SavedVariables write occurs here.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
import json
from pathlib import Path
from typing import Callable

from character_generation import (
    Catalog, GenerationError, MAX_POOLS, MAX_VARIANTS, Request, Target,
    build_request, discover_catalog, generate, validate_result,
)
from character_profiles import CharacterProfile
from character_revision import (
    RevisionRequest, RevisedLine, build_revision_request, compose_approved,
    revise, _normalized, _check_line,
)
from character_translation import (TranslationRequest, build_translation_request,
                                   translation_choices, validate_translation)
from character_text_edit import MAX_LINES, validate_entries
from character_text_transfer import Bundle, MAX_POOLS as MAX_TRANSFER_POOLS, _parse_db, _strict_pools, prepare_import
from character_texts import ADDONS, LOCALES, Character, CharacterDataError, PersonalPool, read_personal_bytes

MODES = {
    "missing": "Nur fehlende Pools erzeugen",
    "append": "Neue Varianten ergänzen",
    "replace": "Ausgewählte Pools durch neue Texte ersetzen",
    "revise": "Vorhandene Zeilen überarbeiten",
    "translate": "Fehlende Übersetzungen erstellen",
}
MAX_REQUESTS = 24
MAX_DRAFT_LINES = 512
Identity = tuple[str, str, str]


@dataclass(frozen=True)
class Collection:
    character: Character
    addon: str
    snapshot: bytes | None
    pools: tuple[PersonalPool, ...]


@dataclass(frozen=True)
class Job:
    collection: Collection
    mode: str
    requests: tuple[Request | RevisionRequest, ...]
    conflicts: frozenset[Identity] = frozenset()
    review_only: bool = False

    @property
    def line_count(self):
        return sum(len(r.rows) if isinstance(r, RevisionRequest)
                   else len(r.targets) * r.variants for r in self.requests)


@dataclass(frozen=True)
class Draft:
    identity: Identity
    index: int
    original: str | None
    text: str


@dataclass(frozen=True)
class JobResult:
    completed: int
    total: int
    drafts: tuple[Draft, ...]
    status: str
    error: str = ""


def identity(pool):
    return pool.locale, pool.key, pool.context


def read_collection(character: Character, addon: str, snapshot: bytes | None) -> Collection:
    if addon not in ADDONS:
        raise GenerationError("Unbekanntes AddOn.")
    if read_personal_bytes(character, addon) != snapshot:
        raise GenerationError("Datei wurde seit dem Einlesen geändert. Bitte neu einlesen.")
    if snapshot is None:
        return Collection(character, addon, None, ())
    _, _, db = _parse_db(snapshot, addon)
    pools = _strict_pools(db, addon)
    # A bulk transaction requires a complete, restorable localized branch.
    # No silent omission of malformed pools, no legacy data touched.
    for pool in pools:
        try:
            validate_entries(addon, pool.context, pool.entries, key=pool.key)
        except CharacterDataError as exc:
            raise GenerationError(f"{pool.locale}/{pool.key}/{pool.context}: {exc}") from None
    return Collection(character, addon, snapshot, pools)


def assert_current(collection):
    if read_personal_bytes(collection.character, collection.addon) != collection.snapshot:
        raise GenerationError("SavedVariables wurden inzwischen geändert. Bitte neu einlesen.")


def reload_collection(collection: Collection) -> Collection:
    """Read and validate the same character/AddOn, with the ordinary path/snapshot guards."""
    snapshot = read_personal_bytes(collection.character, collection.addon)
    return read_collection(collection.character, collection.addon, snapshot)


def reconcile_job(job: Job) -> Job:
    """Rebase the review snapshot, never the requests or generated row identities.

    Compare complete localized pools, including translation source pools. A
    previously detected conflict remains blocked across further reloads. Only
    explicit review of append/replace can clear one; revision/translation
    originals and missing-only semantics must never be silently changed.
    """
    fresh = reload_collection(job.collection)
    before = {identity(p): p for p in job.collection.pools}
    after = {identity(p): p for p in fresh.pools}
    conflicts = set(job.conflicts)
    for request in job.requests:
        if isinstance(request, RevisionRequest):
            coord = (request.locale, request.key, request.context)
            dependencies = (coord,)
            if isinstance(request, TranslationRequest):
                dependencies += ((request.source_locale, request.key, request.context),)
            if any(before.get(dep) != after.get(dep) for dep in dependencies):
                conflicts.add(coord)
        else:
            for target in request.targets:
                coord = target.identity
                if before.get(coord) != after.get(coord):
                    conflicts.add(coord)
    return replace(job, collection=fresh, conflicts=frozenset(conflicts), review_only=True)


def acknowledge_generation_conflict(job: Job, coord: Identity, *, confirmed=False) -> Job:
    """Allow a new explicit review of append/replace against the latest pool.

    No draft approval, package write or generation request occurs here.
    Caller must display the current state and obtain a new user decision.
    """
    if confirmed is not True or job.mode not in ("append", "replace") or coord not in job.conflicts:
        raise GenerationError("Konflikt kann in diesem Modus nicht freigegeben werden.")
    assert_current(job.collection)
    return replace(job, conflicts=job.conflicts - {coord}, review_only=True)


def discover_collection_catalog(client_root: Path, addon: str) -> Catalog:
    targets, warnings = [], []
    for locale in LOCALES:
        try:
            catalog = discover_catalog(client_root, addon, locale)
            targets.extend(catalog.targets)
            warnings.extend(f"{locale}: {message}" for message in catalog.warnings)
        except (GenerationError, OSError):
            warnings.append(f"{locale}: Keine sicher lesbare lokale Quelle.")
    return Catalog(addon, tuple(targets), tuple(warnings))


def selectable(collection: Collection, catalog: Catalog, mode: str, *, source_locale="deDE"):
    if mode not in MODES or catalog.addon != collection.addon:
        raise GenerationError("Unbekannter Modus oder falsches AddOn.")
    if mode == "revise":
        return collection.pools
    if mode == "translate":
        return translation_choices(collection, catalog, source_locale)
    existing = {identity(p) for p in collection.pools}
    return tuple(t for t in catalog.targets if mode != "missing" or identity(t) not in existing)


def _cost(mode, choices, variants):
    if mode in ("revise", "translate"):
        requests = sum((len(p.entries) + MAX_VARIANTS - 1) // MAX_VARIANTS for p in choices)
        lines = sum(len(p.entries) for p in choices)
    else:
        requests = (len(choices) + MAX_POOLS - 1) // MAX_POOLS
        lines = len(choices) * variants
    return requests, lines


def estimate(mode, choices, variants):
    return _cost(mode, tuple(choices), variants)


def within_limits(mode, choices, variants):
    count, lines = estimate(mode, choices, variants)
    return count <= MAX_REQUESTS and lines <= MAX_DRAFT_LINES


def capacity_warning(collection, mode, choices):
    if collection.snapshot is None or mode == "revise":
        return ""
    existing = {identity(pool) for pool in collection.pools}
    new_count = len({identity(choice) for choice in choices} - existing)
    remaining = MAX_TRANSFER_POOLS - len(existing)
    if new_count > remaining:
        return (f"Für neue Pools sind lokal noch {remaining} Plätze verfügbar. "
                f"Von {new_count} neuen Pools können höchstens {remaining} angewendet werden; "
                "weitere sind nur exportierbar.")
    return ""


def build_job(collection: Collection, catalog: Catalog, mode: str, selected,
              profile: CharacterProfile | None, fields, variants=4, *, goal="voice", note="",
              source_locale="deDE", related=()) -> Job:
    assert_current(collection)
    if type(variants) is not int or not 1 <= variants <= MAX_VARIANTS:
        raise GenerationError("Ungültige Variantenanzahl.")
    choices, fields, related = tuple(selected), tuple(fields), tuple(related)
    offered = selectable(collection, catalog, mode, source_locale=source_locale)
    if not choices or any(choice not in offered for choice in choices):
        raise GenerationError("Mindestens einen angebotenen Textpool auswählen.")
    if len({identity(choice) for choice in choices}) != len(choices):
        raise GenerationError("Doppelte Pool-Auswahl.")
    if not within_limits(mode, choices, variants):
        raise GenerationError(f"Pro Lauf höchstens {MAX_REQUESTS} Anfragen und {MAX_DRAFT_LINES} Vorschläge. "
                              "Bitte kleinere Auswahl treffen.")
    requests = []
    if mode == "revise":
        for pool in choices:
            # read_collection validated pool shapes; assert_current above checks freshness.
            for start in range(0, len(pool.entries), MAX_VARIANTS):
                indices = range(start, min(start + MAX_VARIANTS, len(pool.entries)))
                try:
                    requests.append(build_revision_request(collection.addon, pool, indices, profile, fields,
                                                           goal=goal, note=note, related=related,
                                                           subject_name=collection.character.name))
                except GenerationError as exc:
                    raise GenerationError(f"{pool.locale}/{pool.key}/{pool.context}: {exc}") from None
    elif mode == "translate":
        for choice in choices:
            for start in range(0, len(choice.entries), MAX_VARIANTS):
                indices = range(start, min(start + MAX_VARIANTS, len(choice.entries)))
                try:
                    requests.append(build_translation_request(collection.addon, choice, indices, profile, fields,
                                                              related=related, subject_name=collection.character.name))
                except GenerationError as exc:
                    raise GenerationError(f"{choice.source.locale} → {choice.locale}/{choice.key}/{choice.context}: {exc}") from None
    else:
        if profile is None:
            raise GenerationError("Für neue Texte zuerst ein Charakterprofil speichern.")
        existing = {identity(p): p for p in collection.pools}
        if mode == "append":
            for target in choices:
                prior = existing.get(identity(target))
                if prior and len(prior.entries) + variants > MAX_LINES:
                    raise GenerationError(f"{target.key}: maximal {MAX_LINES} Texte pro Pool. "
                                          "Varianten reduzieren oder Auswahl ändern.")
        for start in range(0, len(choices), MAX_POOLS):
            requests.append(build_request(catalog, choices[start:start + MAX_POOLS],
                                          profile, fields, variants, related=related))
    return Job(collection, mode, tuple(requests))


def run_job(job: Job, provider, *, cancelled: Callable[[], bool] = lambda: False,
            on_step: Callable[[int, tuple[Draft, ...]], None] = lambda *_: None) -> JobResult:
    """Sequential explicit requests. Stop on first failure or cancellation.

    Previously validated drafts remain available for independent review.
    No queued request is sent after the cancellation flag is observed.
    """
    drafts = []
    completed = 0
    total = len(job.requests)
    if job.review_only:
        return JobResult(0, total, (), "error", "Neu eingelesener Stand gilt nur für die Vorschlagsprüfung. "
                         "Offene Anfragen separat neu vorbereiten und ausdrücklich freigeben.")
    for request in job.requests:
        if cancelled():
            return JobResult(completed, total, tuple(drafts), "cancelled")
        try:
            assert_current(job.collection)
            if cancelled():
                return JobResult(completed, total, tuple(drafts), "cancelled")
            if isinstance(request, RevisionRequest):
                lines = (validate_translation(request, provider(request))
                         if isinstance(request, TranslationRequest) else revise(request, provider))
                step = tuple(Draft((request.locale, request.key, request.context), line.index,
                                   line.original, line.text) for line in lines)
            else:
                pools = generate(request, provider)
                step = tuple(Draft(identity(pool), i, None, line)
                             for pool in pools for i, line in enumerate(pool.entries))
        except (ValueError, OSError) as exc:
            if cancelled():
                return JobResult(completed, total, tuple(drafts), "cancelled")
            # Only known, local validation/provider errors are displayable.
            # Unknown exceptions are sanitized so credentials never appear.
            return JobResult(completed, total, tuple(drafts), "error",
                             str(exc) if isinstance(exc, GenerationError) else
                             "Anfrage oder Dateiprüfung fehlgeschlagen.")
        except Exception:
            return JobResult(completed, total, tuple(drafts), "error", "KI-Anfrage fehlgeschlagen.")
        if cancelled():
            return JobResult(completed, total, tuple(drafts), "cancelled")
        drafts.extend(step)
        completed += 1
        on_step(completed, step)
    return JobResult(completed, total, tuple(drafts), "completed")


def _generation_targets(job):
    return {t.identity: (t, r.variants) for r in job.requests if isinstance(r, Request)
            for t in r.targets}


def _revision_rows(job):
    return {(r.locale, r.key, r.context, row.index): row.original
            for r in job.requests if isinstance(r, RevisionRequest) for row in r.rows}


def complete_translation_pools(job, drafts):
    """A destination is eligible only when every planned source index exists."""
    if job.mode != "translate":
        return set()
    expected = defaultdict(set)
    for r in job.requests:
        if isinstance(r, TranslationRequest):
            expected[(r.locale, r.key, r.context)].update(row.index for row in r.rows)
    actual = defaultdict(set)
    for draft in drafts:
        actual[draft.identity].add(draft.index)
    return {coord for coord, indices in expected.items() if indices == actual[coord]}


def compose_bundle(job: Job, approved) -> Bundle:
    """Validate edited, expressly approved lines and construct final pools.

    Append and revision retain unselected originals; replace is intentional
    whole-pool replacement. No empty pools are produced or implicitly deleted.
    """
    approved = tuple(approved)
    if not approved:
        raise GenerationError("Mindestens einen Vorschlag ausdrücklich freigeben.")
    existing = {identity(pool): pool for pool in job.collection.pools}
    allowed = _generation_targets(job)
    originals = _revision_rows(job)
    grouped = defaultdict(list)
    seen = set()
    for draft in approved:
        if type(draft) is not Draft or type(draft.index) is not int or type(draft.identity) is not tuple:
            raise GenerationError("Ungültiger Vorschlag.")
        if draft.identity in job.conflicts:
            raise GenerationError("Konfliktpool darf ohne erneute Prüfung nicht übernommen werden.")
        coord = (*draft.identity, draft.index)
        if coord in seen:
            raise GenerationError("Doppelte Freigabe.")
        seen.add(coord)
        if job.mode in ("revise", "translate"):
            if coord not in originals or draft.original != originals[coord]:
                raise GenerationError("Vorschlag gehört nicht zum gewählten Original.")
        else:
            if (draft.identity not in allowed or draft.original is not None
                    or not 0 <= draft.index < allowed[draft.identity][1]):
                raise GenerationError("Vorschlag gehört nicht zum Generierungsplan.")
            target, _ = allowed[draft.identity]
            single = Request(job.collection.addon, (target,), 1, "")
            value = {"pools": [{"locale": target.locale, "key": target.key,
                                "context": target.context, "entries": [draft.text]}]}
            try:
                validate_result(single, json.dumps(value, ensure_ascii=False))
            except GenerationError as exc:
                raise GenerationError(f"{' · '.join(draft.identity)} · {draft.index + 1}: "
                                      + str(exc).removeprefix("Zeile 1: ")) from None
        grouped[draft.identity].append(draft)
    if job.mode == "translate" and set(grouped) != complete_translation_pools(job, approved):
        raise GenerationError("Übersetzungen nur poolweise vollständig freigeben (alle Originalzeilen).")
    pools = []
    for coord, rows in sorted(grouped.items()):
        prior = existing.get(coord)
        ordered = sorted(rows, key=lambda row: row.index)
        if job.mode == "revise":
            if prior is None:
                raise GenerationError("Originalpool fehlt.")
            try:
                entries = compose_approved(job.collection.addon, prior, tuple(
                    RevisedLine(d.index, d.original, d.text) for d in ordered))
            except GenerationError as exc:
                raise GenerationError(f"{' · '.join(coord)}: {exc}") from None
        elif job.mode == "translate":
            if prior is not None:
                raise GenerationError("Vorhandener Zielpool darf nicht überschrieben werden.")
            source = PersonalPool(*coord, tuple(d.original for d in ordered))
            for i, d in enumerate(ordered):
                _check_line(job.collection.addon, source, i, d.text)
            entries = tuple(d.text for d in ordered)
            if len({_normalized(line) for line in entries}) != len(entries):
                raise GenerationError(f"{coord[1]}: doppelte Übersetzungsvarianten.")
        else:
            new = tuple(d.text for d in ordered)
            existing_norm = {_normalized(line) for line in prior.entries} if prior and job.mode == "append" else set()
            norms = tuple(_normalized(line) for line in new)
            if len(set(norms)) != len(norms) or set(norms) & existing_norm:
                raise GenerationError(f"{coord[1]}: doppelte Varianten in der Freigabe.")
            if job.mode == "missing" and prior is not None:
                raise GenerationError("Vorhandener Pool im Modus „nur fehlende“.")
            entries = (*prior.entries, *new) if prior and job.mode == "append" else new
        validate_entries(job.collection.addon, coord[2], entries, key=coord[1])
        pools.append(PersonalPool(*coord, tuple(entries)))
    return Bundle(job.collection.addon, tuple(pools))


def prepare_collection_import(job: Job, approved):
    assert_current(job.collection)
    bundle = compose_bundle(job, approved)
    mode = "missing" if job.mode in ("missing", "translate") else "replace"
    return prepare_import(job.collection.character, job.collection.addon,
                          job.collection.snapshot, bundle, mode=mode)


def bundle_bytes(bundle: Bundle) -> bytes:
    return (json.dumps({"schema": 1, "addon": bundle.addon, "pools": [
        {"locale": p.locale, "key": p.key, "context": p.context, "entries": list(p.entries)}
        for p in bundle.pools]}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
