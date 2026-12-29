"""Private per-character relationship address books, separate from API context.

Only the chosen RP fields are copied. Source references are local opaque
profile bindings; no paths, accounts, API credentials or full profiles are
stored here or passed to the AI. Nothing is selected merely by loading a book.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tempfile
from uuid import uuid4

from character_profiles import profile_path, _check_directory, _profile_lock, _unique_pairs
from character_relationships import MAX_RELATED, RelatedCharacter, _name_key, related_payload
from character_texts import _safe_path
from wow_installations import settings_path

FORMAT = "rptextstudio-character-contacts"
SCHEMA = 1
MAX_CONTACTS = 256  # independent of the four-contact API context limit
MAX_BOOK_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class Contact:
    id: str
    related: RelatedCharacter
    local_ref: str | None = None  # hash of an exact local profile binding; otherwise an imported snapshot


@dataclass(frozen=True)
class ContactBook:
    contacts: tuple[Contact, ...] = ()
    last_active: tuple[str, ...] = ()


@dataclass(frozen=True)
class BookSnapshot:
    book: ContactBook
    raw: bytes | None


def profile_ref(character):
    return profile_path(character).stem


def book_path(character, profile_directory=None):
    base = (Path(profile_directory) / "relationships" if profile_directory is not None
            else settings_path().with_name("character_relationships"))
    return base.absolute() / f"{profile_ref(character)}.json"


def new_contact(related, local_ref=None):
    return Contact(uuid4().hex, related, local_ref)


def validate_contacts(contacts, scope, *, subject_name):
    if type(contacts) is not tuple or len(contacts) > MAX_CONTACTS:
        raise ValueError(f"Maximal {MAX_CONTACTS} gespeicherte Bezugspersonen pro Charakter.")
    ids, names, sources = set(), set(), set()
    for item in contacts:
        if (type(item) is not Contact or type(item.id) is not str
                or not re.fullmatch(r"[0-9a-f]{32}", item.id) or item.id in ids):
            raise ValueError("Ungültige oder doppelte Kontaktkennung.")
        # Validate each entry separately. The API count/combined size limit
        # applies only when explicitly choosing a group of active contacts.
        related_payload((item.related,), subject_name=subject_name)
        name = _name_key(item.related.name)
        if name in names:
            raise ValueError("RP-Name bereits gespeichert. Vorhandene Bezugsperson bearbeiten.")
        names.add(name)
        ids.add(item.id)
        ref = item.local_ref
        if ref is not None:
            if (type(ref) is not str or not re.fullmatch(r"[0-9a-f]{64}", ref)
                    or ref == scope or ref in sources):
                raise ValueError("Lokales Profil ist bereits gespeichert oder gehört zum Hauptcharakter.")
            sources.add(ref)


def selected_contacts(book, ids, *, subject_name=None):
    """Resolve *explicitly supplied* IDs, then apply the unchanged AI limits."""
    ids = tuple(ids)
    if (len(ids) > MAX_RELATED or any(type(i) is not str for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError(f"Maximal {MAX_RELATED} unterschiedliche Bezugspersonen pro Anfrage.")
    index = {item.id: item.related for item in book.contacts}
    if any(i not in index for i in ids):
        raise ValueError("Gespeicherte Bezugsperson fehlt. Auswahl erneut treffen.")
    result = tuple(index[i] for i in ids)
    related_payload(result, subject_name=subject_name)
    return result


def validate_book(book, scope, *, subject_name):
    if type(book) is not ContactBook or type(book.last_active) is not tuple:
        raise ValueError("Ungültiger Beziehungsbestand.")
    validate_contacts(book.contacts, scope, subject_name=subject_name)
    selected_contacts(book, book.last_active, subject_name=subject_name)


def encode_book(book, scope, *, subject_name):
    validate_book(book, scope, subject_name=subject_name)
    data = {"format": FORMAT, "schema": SCHEMA, "scope": scope, "contacts": [
        {"id": c.id, "local_ref": c.local_ref, "name": c.related.name,
         "relationship": c.related.relationship, "fields": dict(c.related.fields)}
        for c in book.contacts], "last_active": list(book.last_active)}
    raw = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    if len(raw) > MAX_BOOK_BYTES:
        raise ValueError("Beziehungsbestand ist zu groß.")
    return raw


def decode_book(raw, scope, *, subject_name):
    if type(raw) is not bytes or len(raw) > MAX_BOOK_BYTES:
        raise ValueError("Beziehungsbestand ist zu groß oder nicht lesbar.")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
        if (type(data) is not dict or set(data) != {"format", "schema", "scope", "contacts", "last_active"}
                or data["format"] != FORMAT or type(data["schema"]) is not int or data["schema"] != SCHEMA
                or data["scope"] != scope or type(data["contacts"]) is not list
                or len(data["contacts"]) > MAX_CONTACTS or type(data["last_active"]) is not list):
            raise ValueError("Unbekanntes Format oder falscher Charakter.")
        contacts = []
        for item in data["contacts"]:
            if (type(item) is not dict or set(item) != {"id", "local_ref", "name", "relationship", "fields"}
                    or type(item["fields"]) is not dict):
                raise ValueError("Ungültiger gespeicherter Kontakt.")
            contacts.append(Contact(item["id"], RelatedCharacter(item["name"], item["relationship"],
                                                                    tuple(item["fields"].items())),
                                    item["local_ref"]))
        book = ContactBook(tuple(contacts), tuple(data["last_active"]))
        validate_book(book, scope, subject_name=subject_name)
        return book
    except (TypeError, RecursionError, UnicodeError) as exc:
        raise ValueError("Ungültiger Beziehungsbestand.") from exc


def _read_book(path):
    if not _check_directory(path.parent):
        return None
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not _safe_path(path, directory=False) or info.st_nlink != 1:
        raise ValueError("Beziehungsbestand ist keine lokale, unverlinkte Datei.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BOOK_BYTES + 1)
    if len(raw) > MAX_BOOK_BYTES:
        raise ValueError("Beziehungsbestand ist zu groß.")
    return raw


def load_book(character, profile_directory=None, *, subject_name=None):
    path = book_path(character, profile_directory)
    raw = _read_book(path)
    return BookSnapshot(decode_book(raw, path.stem, subject_name=subject_name or character.name)
                        if raw is not None else ContactBook(), raw)


def save_book(character, book, expected, profile_directory=None, *, subject_name=None):
    """Atomically save an explicitly confirmed edit, with stale-file protection."""
    if type(expected) is not BookSnapshot:
        raise ValueError("Beziehungsbestand wurde nicht eingelesen.")
    path = book_path(character, profile_directory)
    subject_name = subject_name or character.name
    raw = encode_book(book, path.stem, subject_name=subject_name) if book.contacts else None
    if raw is None:
        validate_book(book, path.stem, subject_name=subject_name)
    with _profile_lock(path):
        if _read_book(path) != expected.raw:
            raise ValueError("Beziehungsbestand wurde inzwischen geändert. Dialog neu öffnen.")
        if raw == expected.raw:
            return BookSnapshot(book, raw)
        if raw is None:
            path.unlink()
            return BookSnapshot(book, None)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", prefix=".contacts-", suffix=".tmp",
                                             dir=path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            if _read_book(path) != expected.raw:
                raise ValueError("Beziehungsbestand wurde inzwischen geändert. Dialog neu öffnen.")
            tmp.replace(path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    return BookSnapshot(book, raw)
