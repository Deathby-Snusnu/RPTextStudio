"""One reviewed destination at a time: no cross-file transaction promise."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path
import tempfile
import os

from character_contacts import (
    ContactBook, BookSnapshot, load_book, save_book, new_contact, validate_book, profile_ref,
)
from character_package import LANGUAGE_FIELD, read_package_personal_bytes, validate_contacts
from character_profiles import (
    CharacterProfile, ProfileSnapshot, ProfileError, _check_directory,
    load_profile, save_profile, profile_path, validate_profile,
)
from character_relationships import RelatedCharacter, _name_key
from character_text_edit import _preview_diff, _save_verified_bytes
from character_text_priority import runtime_supported
from character_text_transfer import _parse_db, _patched_bytes
from character_texts import (
    ADDONS, LOCALES, Character, CharacterDataError,
)


@dataclass(frozen=True)
class LanguagePlan:
    character: Character
    addon: str
    original: bytes
    updated: bytes
    before: str | None
    after: str

    @property
    def changed(self):
        return self.original != self.updated

    @property
    def placeholder_changed(self):
        return False

    @property
    def review_description(self):
        return f"RP-Ausgabesprache: {self.before or 'nicht bestätigt'} → {self.after}"

    def diff(self):
        return _preview_diff(self.original, self.updated, self.addon)


def _language_plan(character, addon, snapshot, value):
    if addon not in ADDONS or value not in LOCALES:
        raise CharacterDataError("Nicht unterstützte RP-Ausgabesprache.")
    source, parser, db = _parse_db(snapshot, addon, spans=True)
    before = db.get(LANGUAGE_FIELD)
    expected = deepcopy(db)
    expected[LANGUAGE_FIELD] = value
    updated = _patched_bytes(snapshot, source, parser, db, expected, addon)
    return LanguagePlan(character, addon, snapshot, updated, before if before in LOCALES else None, value)


def prepare_language(character, addon, snapshot, value):
    if snapshot is None or read_package_personal_bytes(character, addon) != snapshot:
        raise CharacterDataError("SavedVariables fehlen oder wurden geändert. Bitte neu einlesen.")
    if not runtime_supported(character.client_root, addon):
        raise CharacterDataError("Bitte zuerst ein kompatibles AddOn installieren.")
    return _language_plan(character, addon, snapshot, value)


def apply_language(plan, *, confirmed_closed):
    if not confirmed_closed:
        raise CharacterDataError("Bitte bestätigen, dass alle WoW-Clients geschlossen sind.")
    if not runtime_supported(plan.character.client_root, plan.addon):
        raise CharacterDataError("Kompatible AddOn-Version nicht mehr nachweisbar.")
    if read_package_personal_bytes(plan.character, plan.addon) != plan.original:
        raise CharacterDataError("Zieldatei wurde seit der Vorschau geändert.")
    if _language_plan(plan.character, plan.addon, plan.original, plan.after) != plan:
        raise CharacterDataError("Änderungsvorschau ist nicht mehr konsistent.")
    return _save_verified_bytes(plan.character, plan.addon, plan.original, plan.updated,
                                confirmed_closed=confirmed_closed, read_snapshot=read_package_personal_bytes)


@dataclass(frozen=True)
class ProfilePlan:
    character: Character
    target_path: Path
    snapshot: ProfileSnapshot
    contacts: BookSnapshot
    incoming: CharacterProfile
    after: CharacterProfile
    keep_name: bool

    @property
    def changed(self):
        return self.snapshot.profile != self.after


def _subject(character, snapshot):
    return snapshot.profile.name if snapshot.profile is not None else character.name


def prepare_profile(character, incoming, *, keep_name=True, directory=None):
    validate_profile(incoming)
    snapshot = load_profile(character, directory)
    current_subject = _subject(character, snapshot)
    contacts = load_book(character, directory, subject_name=current_subject)
    after = replace(incoming, name=current_subject) if keep_name else incoming
    validate_profile(after)
    # An imported RP name must not make an existing address book invalid.
    validate_book(contacts.book, profile_ref(character), subject_name=after.name)
    return ProfilePlan(character, profile_path(character, directory), snapshot, contacts, incoming, after, keep_name)


def _profile_backup(character, raw, directory):
    base = profile_path(character, directory).parent / "package_backups"
    _check_directory(base, create=True)
    backup = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix="Profil-", suffix=".json",
                                         dir=base, delete=False) as stream:
            backup = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        if backup is not None:
            backup.unlink(missing_ok=True)
        raise
    return backup


def apply_profile(plan, *, confirmed, directory=None):
    if not confirmed:
        raise ProfileError("Bitte die Profilübernahme ausdrücklich bestätigen.")
    if prepare_profile(plan.character, plan.incoming, keep_name=plan.keep_name, directory=directory) != plan:
        raise ProfileError("Profil oder Bezugspersonen inzwischen geändert. Bitte neu prüfen.")
    if not plan.changed:
        return None
    backup = None
    if plan.snapshot.raw is not None:
        backup = _profile_backup(plan.character, plan.snapshot.raw, directory)
    save_profile(plan.character, plan.after, plan.snapshot, directory)
    return backup


@dataclass(frozen=True)
class ContactsPlan:
    character: Character
    target_path: Path
    profile: ProfileSnapshot
    snapshot: BookSnapshot
    incoming: tuple[RelatedCharacter, ...]
    additions: tuple[RelatedCharacter, ...]
    skipped: tuple[str, ...]
    self_skipped: tuple[str, ...]

    @property
    def changed(self):
        return bool(self.additions)


def prepare_contacts(character, incoming, *, directory=None):
    validate_contacts(incoming)
    profile = load_profile(character, directory)
    name = _subject(character, profile)
    snapshot = load_book(character, directory, subject_name=name)
    existing = {_name_key(c.related.name) for c in snapshot.book.contacts}
    additions, skipped, self_skipped = [], [], []
    for item in incoming:
        key = _name_key(item.name)
        if key == _name_key(name):
            self_skipped.append(item.name)
        elif key in existing:
            skipped.append(item.name)
        else:
            additions.append(item)
    # Validate combined capacity and every new private record, without
    # changing any existing IDs, references or last-active selection.
    combined = ContactBook(snapshot.book.contacts + tuple(new_contact(item) for item in additions),
                           snapshot.book.last_active)
    validate_book(combined, profile_ref(character), subject_name=name)
    return ContactsPlan(character, profile_path(character, directory), profile, snapshot, incoming, tuple(additions), tuple(skipped), tuple(self_skipped))


def apply_contacts(plan, *, confirmed, directory=None):
    if not confirmed:
        raise ProfileError("Bitte die Bezugspersonenübernahme ausdrücklich bestätigen.")
    if prepare_contacts(plan.character, plan.incoming, directory=directory) != plan:
        raise ProfileError("Profil oder Bezugspersonen inzwischen geändert. Bitte neu prüfen.")
    if not plan.changed:
        return plan.snapshot
    book = ContactBook(plan.snapshot.book.contacts + tuple(new_contact(item) for item in plan.additions),
                       plan.snapshot.book.last_active)
    return save_book(plan.character, book, plan.snapshot, directory,
                     subject_name=_subject(plan.character, plan.profile))
