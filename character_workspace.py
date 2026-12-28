"""Private, bounded, app-local checkpoints of collection reviews (not API payloads).

The stored plan is deliberately incapable of sending requests. Restoration
always reconciles with the live character files before review or export.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

from character_collection import (
    Collection, Draft, Job, MODES, MAX_REQUESTS, MAX_DRAFT_LINES, identity,
    assert_current, reconcile_job,
)
from character_generation import (
    GenerationError, MAX_POOLS, MAX_VARIANTS, Request, Target, _validate_target,
    build_request, unique_pairs, validate_result,
)
from character_profiles import profile_path, _check_directory, _profile_lock
from character_revision import RevisionRequest, RevisionRow, build_revision_request, validate_revision
from character_translation import (TranslationChoice, TranslationRequest, build_translation_request,
                                   compatible, validate_translation)
from character_text_edit import CONTEXTS, MAX_LINES, validate_entries, validate_key
from character_texts import ADDONS, LOCALES, PersonalPool, _safe_path
from wow_installations import settings_path

MAX_WORKSPACE_BYTES = 5 * 1024 * 1024
MAX_EDIT_BYTES = 4096


@dataclass(frozen=True)
class ReviewRow:
    draft: Draft
    edited: str
    approved: bool


@dataclass(frozen=True)
class Workspace:
    job: Job
    original: Collection
    completed: int
    rows: tuple[ReviewRow, ...]


def workspace_path(character, addon, directory=None):
    if addon not in ADDONS:
        raise GenerationError("Unbekanntes AddOn.")
    scope = hashlib.sha256(f"{profile_path(character).stem}:{addon}".encode("ascii")).hexdigest()
    base = Path(directory) if directory is not None else settings_path().with_name("character_workspaces")
    return base.absolute() / f"{scope}.json"


def read_checkpoint(path):
    if not _check_directory(path.parent):
        return None
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not _safe_path(path, directory=False) or info.st_nlink != 1:
        raise GenerationError("KI-Arbeitsstand ist keine lokale, unverlinkte Datei.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_WORKSPACE_BYTES + 1)
    if len(raw) > MAX_WORKSPACE_BYTES:
        raise GenerationError("KI-Arbeitsstand überschreitet das Größenlimit.")
    return raw


def checkpoint_entry(path):
    if not _check_directory(path.parent):
        return None
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns, getattr(info, "st_file_attributes", 0))


def discard_unreadable_checkpoint(path, expected):
    if expected is None:
        raise GenerationError("Arbeitsstand konnte nicht sicher identifiziert werden. Dialog neu öffnen.")
    with _profile_lock(path):
        if checkpoint_entry(path) != expected:
            raise GenerationError("KI-Arbeitsstand wurde inzwischen geändert. Dialog neu öffnen.")
        if not (stat.S_ISREG(expected[2]) or stat.S_ISLNK(expected[2])):
            raise GenerationError("KI-Arbeitsstand ist keine Datei.")
        path.unlink()


def write_checkpoint(path, raw, expected, *, missing_ok=False):
    """Compare-and-swap; another Studio instance must not lose its checkpoint."""
    if raw is not None and (type(raw) is not bytes or len(raw) > MAX_WORKSPACE_BYTES):
        raise GenerationError("KI-Arbeitsstand überschreitet das Größenlimit.")
    with _profile_lock(path):
        current = read_checkpoint(path)
        if missing_ok and raw is None and current is None:
            return
        if current != expected:
            raise GenerationError("KI-Arbeitsstand wurde inzwischen geändert. Dialog neu öffnen.")
        if raw == expected:
            return
        if raw is None:
            path.unlink()
            return
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", prefix=".workspace-", suffix=".tmp",
                                             dir=path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            if read_checkpoint(path) != expected:
                raise GenerationError("KI-Arbeitsstand wurde inzwischen geändert.")
            tmp.replace(path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)


def acquire_run_guard(path):
    """Nonblocking per-workspace OS lease; released on close or process exit.

    A second Studio instance may not start the same outstanding requests.
    The separate persistent lock entry must not be deleted on release.
    Checkpoint CAS still guards updates and deletion.
    """
    _check_directory(path.parent, create=True)
    guard = path.with_suffix(".run")
    try:
        info = guard.lstat()
    except FileNotFoundError:
        pass
    else:
        if not _safe_path(guard, directory=False) or info.st_nlink != 1:
            raise GenerationError("KI-Laufsperre ist keine lokale, unverlinkte Datei.")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(guard, flags, 0o600)
    stream = os.fdopen(fd, "r+b")
    try:
        info = os.fstat(stream.fileno())
        path_info = guard.lstat()
        if (not _safe_path(guard, directory=False) or info.st_nlink != 1
                or path_info.st_nlink != 1
                or (info.st_dev, info.st_ino) != (path_info.st_dev, path_info.st_ino)):
            raise GenerationError("KI-Laufsperre ist keine lokale, unverlinkte Datei.")
        try:
            if os.name == "nt":
                import msvcrt
                stream.seek(0, os.SEEK_END)
                if stream.tell() == 0:
                    stream.write(b"\0")
                    stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise GenerationError("Ein KI-Lauf für diesen Arbeitsstand ist bereits aktiv oder nicht sicher sperrbar.") from None
        return stream
    except BaseException:
        stream.close()
        raise


def _require(condition):
    if not condition:
        raise GenerationError("KI-Arbeitsstand ist ungültig oder nicht kompatibel.")


def _object(value, keys):
    _require(type(value) is dict and set(value) == set(keys.split()))
    return value


def _list(value, maximum):
    _require(type(value) is list and len(value) <= maximum)
    return value


def _coord(value):
    _require(type(value) is list and len(value) == 3 and all(type(v) is str for v in value))
    locale, key, context = value
    _require(locale in LOCALES and context in CONTEXTS)
    validate_key(key)
    return tuple(value)


def _target(addon, value, catalog):
    v = _object(value, "locale key context placeholders")
    coord = _coord([v["locale"], v["key"], v["context"]])
    tokens = _list(v["placeholders"], 3)
    _require(all(type(t) is str for t in tokens))
    target = Target(*coord, tuple(tokens))
    _validate_target(addon, target)
    # Persisted identities are not a replacement for installed source evidence.
    _require(target in catalog.targets)
    return target


def _dependencies(requests):
    coords = set()
    for r in requests:
        if isinstance(r, RevisionRequest):
            coords.add((r.locale, r.key, r.context))
            if isinstance(r, TranslationRequest):
                coords.add((r.source_locale, r.key, r.context))
        else:
            coords.update(t.identity for t in r.targets)
    return coords


def _request_data(request):
    if isinstance(request, RevisionRequest):
        data = {"identity": [request.locale, request.key, request.context],
                "rows": [asdict(r) for r in request.rows]}
        if isinstance(request, TranslationRequest):
            data.update(source_locale=request.source_locale, target=asdict(request.target))
        return data
    return {"targets": [asdict(t) for t in request.targets], "variants": request.variants}


def _parse_requests(addon, mode, values, catalog):
    requests, seen, targets_seen = [], set(), set()
    for value in _list(values, MAX_REQUESTS):
        if mode in ("revise", "translate"):
            v = _object(value, "identity rows source_locale target" if mode == "translate" else "identity rows")
            coord = _coord(v["identity"])
            rows = []
            for item in _list(v["rows"], MAX_VARIANTS):
                item = _object(item, "index original")
                i, original = item["index"], item["original"]
                _require(type(i) is int and 0 <= i < MAX_LINES and (*coord, i) not in seen
                         and type(original) is str)
                validate_entries(addon, coord[2], (original,), key=coord[1])
                seen.add((*coord, i))
                rows.append(RevisionRow(i, original))
            _require(bool(rows) and rows == sorted(rows, key=lambda row: row.index))
            if mode == "translate":
                target = _target(addon, v["target"], catalog)
                source = v["source_locale"]
                _require(type(source) is str and source in LOCALES and source != coord[0]
                         and target.identity == coord)
                request = TranslationRequest(addon, *coord, tuple(rows), "", source, target)
            else:
                request = RevisionRequest(addon, *coord, tuple(rows), "")
        else:
            v = _object(value, "targets variants")
            targets = tuple(_target(addon, item, catalog) for item in _list(v["targets"], MAX_POOLS))
            variants = v["variants"]
            _require(bool(targets) and type(variants) is int and 1 <= variants <= MAX_VARIANTS)
            for target in targets:
                _require(target.identity not in targets_seen)
                targets_seen.add(target.identity)
            request = Request(addon, targets, variants, "")
        requests.append(request)
    _require(bool(requests))
    return tuple(requests)


def _parse_pools(addon, values, deps):
    pools = {}
    for value in _list(values, len(deps)):
        v = _object(value, "locale key context entries")
        coord = _coord([v["locale"], v["key"], v["context"]])
        _require(coord in deps and coord not in pools)
        entries = tuple(_list(v["entries"], MAX_LINES))
        _require(bool(entries) and all(type(line) is str for line in entries))
        validate_entries(addon, coord[2], entries, key=coord[1])
        pools[coord] = PersonalPool(*coord, entries)
    return pools


def _validate_originals(mode, requests, before):
    indices, source_for = {}, {}
    for request in requests:
        if isinstance(request, RevisionRequest):
            coord = (request.locale, request.key, request.context)
            source = coord
            if isinstance(request, TranslationRequest):
                source = (request.source_locale, *coord[1:])
                _require(coord not in before and source in before
                         and compatible(before[source], request.target))
            _require(source in before and source_for.setdefault(coord, source) == source)
            pool = before[source]
            for row in request.rows:
                _require(row.index < len(pool.entries) and row.original == pool.entries[row.index])
                indices.setdefault(coord, set()).add(row.index)
        elif mode == "missing":
            _require(all(t.identity not in before for t in request.targets))
    for coord, rows in indices.items():
        _require(rows == set(range(len(before[source_for[coord]].entries))))


def _validate_drafts(requests, completed, rows):
    """A checkpoint contains complete successful request prefixes only."""
    pos = 0
    for request in requests[:completed]:
        if isinstance(request, RevisionRequest):
            block = rows[pos:pos + len(request.rows)]
            coord = (request.locale, request.key, request.context)
            _require(len(block) == len(request.rows))
            for r, original in zip(block, request.rows):
                _require(r.draft.identity == coord and r.draft.index == original.index
                         and r.draft.original == original.original)
            raw = json.dumps({"locale": coord[0], "key": coord[1], "context": coord[2],
                              "revisions": [{"index": r.draft.index + 1, "text": r.draft.text} for r in block]},
                             ensure_ascii=False)
            (validate_translation if isinstance(request, TranslationRequest) else validate_revision)(request, raw)
            pos += len(block)
        else:
            pools = []
            for target in request.targets:
                block = rows[pos:pos + request.variants]
                _require(len(block) == request.variants)
                for i, r in enumerate(block):
                    _require(r.draft.identity == target.identity and r.draft.index == i and r.draft.original is None)
                pools.append({"locale": target.locale, "key": target.key, "context": target.context,
                              "entries": [r.draft.text for r in block]})
                pos += len(block)
            validate_result(request, json.dumps({"pools": pools}, ensure_ascii=False))
    _require(pos == len(rows))


def pending_requests(job, completed):
    if type(completed) is not int or not 0 <= completed <= len(job.requests):
        raise GenerationError("Ungültiger Fortschritt des KI-Arbeitsstands.")
    return job.requests[completed:]


def prepare_remaining(workspace, catalog, profile, fields=(), *, goal="voice", note="", related=()):
    """Rebuild exactly the uncompleted request suffix, without old prompts.

    The caller must reload the collection, show the new payloads and ask for
    consent before sending. Saved drafts (including edits/approvals) and the
    original full job remain unchanged. Never silently omit a conflicting
    request or widen the plan.
    """
    job = workspace.job
    collection = job.collection
    mode, addon = job.mode, collection.addon
    if (catalog.addon != addon or workspace.original.character != collection.character
            or workspace.original.addon != addon or mode not in MODES
            or not 1 <= len(job.requests) <= MAX_REQUESTS
            or not 0 < job.line_count <= MAX_DRAFT_LINES):
        raise GenerationError("KI-Arbeitsstand gehört nicht zum gewählten Charakter/AddOn oder ist ungültig.")
    pending = pending_requests(job, workspace.completed)
    if not pending:
        raise GenerationError("Alle Anfragen sind bereits erfolgreich abgeschlossen.")
    if not job.review_only:
        raise GenerationError("Vor dem Fortsetzen SavedVariables erneut einlesen.")
    assert_current(collection)
    _validate_drafts(job.requests, workspace.completed, workspace.rows)
    before = {identity(p): p for p in workspace.original.pools}
    current = {identity(p): p for p in collection.pools}
    _validate_originals(mode, job.requests, before)
    fields, related = tuple(fields), tuple(related)
    remaining = []
    for request in pending:
        if isinstance(request, RevisionRequest):
            coord = (request.locale, request.key, request.context)
            destinations = (coord,)
        else:
            destinations = tuple(t.identity for t in request.targets)
        if (job.conflicts.intersection(destinations)
                or any(before.get(dep) != current.get(dep) for dep in _dependencies((request,)))):
            raise GenerationError("Offener Ziel- oder Quellpool wurde geändert. "
                                  "Fortsetzen gesperrt; vorhandene Entwürfe bleiben erhalten.")
        if isinstance(request, TranslationRequest):
            source = current.get((request.source_locale, *coord[1:]))
            if mode != "translate" or source is None or coord in current or request.target not in catalog.targets:
                raise GenerationError("Offene Übersetzung ist nicht mehr sicher planbar.")
            rebuilt = build_translation_request(addon, TranslationChoice(source, request.target),
                                                (row.index for row in request.rows), profile, fields,
                                                related=related, subject_name=collection.character.name)
        elif isinstance(request, RevisionRequest):
            if mode != "revise" or coord not in current:
                raise GenerationError("Offene Überarbeitung ist nicht mehr sicher planbar.")
            rebuilt = build_revision_request(addon, current[coord], (row.index for row in request.rows),
                                             profile, fields, goal=goal, note=note, related=related,
                                             subject_name=collection.character.name)
        else:
            if mode not in ("missing", "append", "replace") or profile is None:
                raise GenerationError("Für offene Generierungsanfragen ist ein Charakterprofil erforderlich.")
            for target in request.targets:
                pool = current.get(target.identity)
                if mode == "missing" and pool is not None:
                    raise GenerationError("Ein ursprünglich fehlender Zielpool ist nun vorhanden.")
                if mode == "append" and pool and len(pool.entries) + request.variants > MAX_LINES:
                    raise GenerationError("Offener Zielpool überschreitet das Variantenlimit.")
            rebuilt = build_request(catalog, request.targets, profile, fields, request.variants,
                                    related=related)
        if _request_data(rebuilt) != _request_data(request):
            raise GenerationError("Offene Anfrage passt nicht mehr zum ursprünglichen Plan.")
        remaining.append(rebuilt)
    # This separate executable job contains ONLY the freshly rebuilt suffix.
    # The full review job remains review_only, including after a restart.
    return Job(collection, mode, tuple(remaining))


def encode_workspace(path, workspace):
    job = workspace.job
    deps = _dependencies(job.requests)
    def pools(collection):
        return [asdict(p) for p in collection.pools if identity(p) in deps]
    rows = []
    for row in workspace.rows:
        _require(type(row.edited) is str and len(row.edited.encode("utf-8")) <= MAX_EDIT_BYTES)
        rows.append({"draft": asdict(row.draft), "edited": row.edited, "approved": row.approved})
    data = {"schema": 1, "scope": path.stem, "mode": job.mode,
            "requests": [_request_data(r) for r in job.requests],
            "before": pools(workspace.original), "current": pools(job.collection),
            "conflicts": sorted(job.conflicts), "completed": workspace.completed, "rows": rows}
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(raw) > MAX_WORKSPACE_BYTES:
        raise GenerationError("KI-Arbeitsstand überschreitet das Größenlimit.")
    return raw


def restore_workspace(path, raw, collection, catalog):
    """Decode and validate, then re-read SavedVariables; never send an API call."""
    try:
        _require(type(raw) is bytes and len(raw) <= MAX_WORKSPACE_BYTES)
        data = _object(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs),
                       "schema scope mode requests before current conflicts completed rows")
        _require(type(data["schema"]) is int and data["schema"] == 1
                 and data["scope"] == path.stem
                 and path.stem == workspace_path(collection.character, collection.addon).stem
                 and catalog.addon == collection.addon
                 and type(data["mode"]) is str and data["mode"] in MODES)
        addon, mode = collection.addon, data["mode"]
        requests = _parse_requests(addon, mode, data["requests"], catalog)
        deps = _dependencies(requests)
        before = _parse_pools(addon, data["before"], deps)
        current = _parse_pools(addon, data["current"], deps)
        _validate_originals(mode, requests, before)
        destinations = {t.identity for r in requests if isinstance(r, Request) for t in r.targets}
        destinations.update((r.locale, r.key, r.context) for r in requests if isinstance(r, RevisionRequest))
        conflicts = frozenset(_coord(c) for c in _list(data["conflicts"], len(destinations)))
        _require(conflicts <= destinations and len(conflicts) == len(data["conflicts"]))
        # Revision/translation/missing cannot acknowledge a changed baseline.
        if mode not in ("append", "replace"):
            for r in requests:
                if isinstance(r, RevisionRequest):
                    coord = (r.locale, r.key, r.context)
                    source = (r.source_locale, *coord[1:]) if isinstance(r, TranslationRequest) else coord
                    if before.get(coord) != current.get(coord) or before.get(source) != current.get(source):
                        _require(coord in conflicts)
                else:
                    for t in r.targets:
                        if before.get(t.identity) != current.get(t.identity):
                            _require(t.identity in conflicts)
        original = replace(collection, snapshot=None, pools=tuple(before.values()))
        checkpoint = replace(collection, snapshot=None, pools=tuple(current.values()))
        job = Job(checkpoint, mode, requests, conflicts, review_only=True)
        _require(0 < job.line_count <= MAX_DRAFT_LINES)
        completed = data["completed"]
        _require(type(completed) is int and 0 <= completed <= len(requests))
        rows = []
        for v in _list(data["rows"], MAX_DRAFT_LINES):
            v = _object(v, "draft edited approved")
            d = _object(v["draft"], "identity index original text")
            coord = _coord(d["identity"])
            _require(type(d["index"]) is int and 0 <= d["index"] < MAX_LINES
                     and (d["original"] is None or type(d["original"]) is str)
                     and type(d["text"]) is str and type(v["edited"]) is str
                     and len(v["edited"].encode("utf-8")) <= MAX_EDIT_BYTES
                     and type(v["approved"]) is bool)
            rows.append(ReviewRow(Draft(coord, d["index"], d["original"], d["text"]),
                                  v["edited"], v["approved"]))
        _validate_drafts(requests, completed, rows)
        job = reconcile_job(job)
        rows = tuple(replace(row, approved=False) if row.draft.identity in job.conflicts else row for row in rows)
        return Workspace(job, original, completed, rows)
    except GenerationError:
        raise
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        raise GenerationError("KI-Arbeitsstand ist ungültig oder nicht kompatibel.") from exc
