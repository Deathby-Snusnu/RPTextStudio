"""Private persistent contact books; independent of the four-active context cap."""
from dataclasses import replace
import json
import os
import unittest
from unittest.mock import patch

from character_contacts import (
    BookSnapshot, ContactBook, MAX_CONTACTS, book_path, decode_book, encode_book,
    load_book, new_contact, profile_ref, save_book, selected_contacts,
)
from character_profiles import CharacterProfile
from character_relationships import RelatedCharacter, make_related, related_payload
from character_texts import Character
from test_character_collection import Fixture, ADDON, SOURCE


class ContactBookTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.directory = self.root / "profiles"
        self.other = replace(self.character, name="Mira")
        self.profile_contact = CharacterProfile("Mira RP", race="Zwerg", personality="Besonnen",
                                                lore="Nicht freigegebene Lore", music="PRIVATE MUSIC")
        self.record = new_contact(make_related(self.profile_contact, "Vertraute Schwester", ("race", "personality")),
                                  profile_ref(self.other))
        self.path_book = book_path(self.character, self.directory)

    def load(self, character=None):
        return load_book(character or self.character, self.directory)

    def save(self, book, expected=None, character=None):
        character = character or self.character
        return save_book(character, book, expected if expected is not None else self.load(character), self.directory)

    def test_roundtrip_more_than_four_and_last_selection_no_private_metadata(self):
        records = (self.record, *(new_contact(RelatedCharacter(f"Kontakt {i}", "Freund")) for i in range(12)))
        book = ContactBook(records, (records[10].id, self.record.id, records[8].id))
        snap = self.save(book)
        self.assertEqual(self.load(), snap)
        self.assertEqual(snap.book, book)
        self.assertEqual(len(snap.book.contacts), 13)
        self.assertEqual(selected_contacts(book, book.last_active),
                         (records[10].related, self.record.related, records[8].related))
        data = related_payload(selected_contacts(book, (self.record.id,)))
        self.assertEqual(data, [{"name":"Mira RP", "relationship_to_main_character":"Vertraute Schwester",
                                 "profile":{"race":"Zwerg", "personality":"Besonnen"}}])
        raw = self.path_book.read_bytes()
        for forbidden in ("Nicht freigegebene Lore", "PRIVATE MUSIC", "SECRET_ACCOUNT",
                          "SECRET_REALM", str(self.root), "api_key"):
            self.assertNotIn(forbidden, raw.decode("utf-8"))
        self.assertNotIn(self.record.local_ref, json.dumps(data))
        self.assertNotIn(self.record.id, json.dumps(data))
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_exact_directional_character_scope_and_portable_copy(self):
        reverse = new_contact(RelatedCharacter(self.profile.name, "Sturer Verwandter"))
        self.save(ContactBook((self.record,), (self.record.id,)))
        self.save(ContactBook((reverse,), (reverse.id,)), character=self.other)
        self.assertEqual(self.load().book.contacts, (self.record,))
        self.assertEqual(self.load(self.other).book.contacts, (reverse,))
        for c in (replace(self.character, account="OTHER"), replace(self.character, realm="OTHER"),
                  replace(self.character, client_root=self.root/"other_client")):
            self.assertNotEqual(book_path(c, self.directory), self.path_book)
            self.assertEqual(self.load(c).book, ContactBook())
            with self.assertRaises(ValueError):
                decode_book(self.path_book.read_bytes(), profile_ref(c), subject_name=c.name)

    def test_no_automatic_selection_and_strict_active_limits(self):
        contacts = tuple(new_contact(RelatedCharacter(str(i), "Freund", (("lore", "ä"*8000),)))
                         for i in range(6))
        book = ContactBook(contacts)
        self.assertEqual(self.save(book).book.last_active, ())
        with self.assertRaisesRegex(ValueError, "Maximal"):
            selected_contacts(book, tuple(r.id for r in contacts[:5]))
        with self.assertRaisesRegex(ValueError, "zu groß"):
            selected_contacts(book, tuple(r.id for r in contacts[:2]))
        with self.assertRaises(ValueError):
            selected_contacts(book, (contacts[0].id, contacts[0].id))
        with self.assertRaises(ValueError):
            selected_contacts(book, ("0"*32,))
        with self.assertRaises(ValueError):
            selected_contacts(book, (contacts[0].id,), subject_name="0")

    def test_duplicate_names_local_refs_and_self_binding_rejected(self):
        scope = profile_ref(self.character)
        for record in (
            new_contact(RelatedCharacter("  MIRA  rp ", "Andere Beziehung")),
            new_contact(RelatedCharacter("Abweichender RP-Name", "Freund"), self.record.local_ref),
            replace(self.record, related=RelatedCharacter("Anderer", "Freund")),
            new_contact(RelatedCharacter("Selbst", "Freund"), scope),
            new_contact(RelatedCharacter("Ungültig", "Freund", (("account","PRIVATE"),))),
            new_contact(RelatedCharacter("Ungültig", "a\u202eb")),
        ):
            with self.subTest(record=record), self.assertRaises(ValueError):
                encode_book(ContactBook((self.record, record)), scope, subject_name=self.profile.name)
        self.assertFalse(self.path_book.exists())

    def test_self_name_rejected_in_inactive_contacts_on_encode_decode_and_persistence(self):
        scope = profile_ref(self.character)
        name = self.profile.name
        record = new_contact(RelatedCharacter(f"  {name.upper()}  ", "Selbst"))
        book = ContactBook((record,))
        with self.assertRaisesRegex(ValueError, "Hauptcharakter"):
            encode_book(book, scope, subject_name=name)
        raw = encode_book(book, scope, subject_name="Anderer")
        with self.assertRaisesRegex(ValueError, "Hauptcharakter"):
            decode_book(raw, scope, subject_name=name)
        with self.assertRaisesRegex(ValueError, "Hauptcharakter"):
            save_book(self.character, book, self.load(), self.directory, subject_name=name)
        self.assertFalse(self.path_book.exists())
        self.path_book.parent.mkdir(parents=True, exist_ok=True)
        self.path_book.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "Hauptcharakter"):
            load_book(self.character, self.directory, subject_name=name)

    def test_edit_remove_and_last_selection_are_atomic_and_stale_safe(self):
        old = self.save(ContactBook((self.record,), (self.record.id,)))
        changed = replace(self.record, related=make_related(self.profile_contact, "Neue Beziehung", ("race",)))
        new = self.save(ContactBook((changed,), (changed.id,)), old)
        self.assertEqual(self.load().book.contacts[0].related.relationship, "Neue Beziehung")
        self.assertEqual(new.book.last_active, (self.record.id,))
        for book in (old.book, ContactBook()):
            with self.assertRaisesRegex(ValueError, "inzwischen geändert"):
                self.save(book, old)
        self.assertEqual(self.load(), new)
        with patch("character_contacts.Path.replace", side_effect=OSError("test")):
            with self.assertRaises(OSError):
                self.save(old.book, new)
        self.assertEqual(self.load(), new)
        self.assertFalse(list(self.path_book.parent.glob("*.tmp")))
        empty = self.save(ContactBook(), new)
        self.assertIsNone(empty.raw)
        self.assertFalse(self.path_book.exists())

    def test_malformed_schema_names_fields_scope_and_last_selection(self):
        raw = encode_book(ContactBook((self.record,), (self.record.id,)), profile_ref(self.character),
                          subject_name=self.profile.name)
        edits = (lambda d: d.update(schema=True), lambda d: d.update(scope="other"),
                 lambda d: d["contacts"][0].update(local_ref="../../other"),
                 lambda d: d["contacts"][0]["fields"].update(api_key="PRIVATE"),
                 lambda d: d.update(last_active=["0"*32]),
                 lambda d: d.update(last_active=[self.record.id]*2),
                 lambda d: d["contacts"][0].update(relationship=""),
                 lambda d: d["contacts"][0].update(name=[]),
                 lambda d: d["contacts"][0].update(extra="not supported"),
                 lambda d: d["contacts"].extend([d["contacts"][0]]) )
        for mutate in edits:
            data = json.loads(raw)
            mutate(data)
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                decode_book(json.dumps(data).encode(), profile_ref(self.character), subject_name=self.profile.name)
        with self.assertRaises(ValueError):
            decode_book(raw.replace(b'"schema": 1', b'"schema": 1, "schema": 1'),
                        profile_ref(self.character), subject_name=self.profile.name)

    def test_maximum_storage_count_is_separate_from_request_limit(self):
        records = tuple(new_contact(RelatedCharacter(str(i), "Vertraut")) for i in range(MAX_CONTACTS))
        self.assertEqual(len(self.save(ContactBook(records)).book.contacts), MAX_CONTACTS)
        with self.assertRaises(ValueError):
            self.save(ContactBook(records + (new_contact(RelatedCharacter("Extra", "Vertraut")),)))

    def test_corrupt_file_and_hardlink_cannot_be_overwritten(self):
        self.path_book.parent.mkdir(parents=True)
        self.path_book.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.load()
        with self.assertRaises(ValueError):
            self.save(ContactBook((self.record,)), BookSnapshot(ContactBook(), None))
        self.assertEqual(self.path_book.read_bytes(), b"corrupt")
        self.path_book.unlink()
        innocent = self.root / "other.json"
        innocent.write_bytes(encode_book(ContactBook((self.record,)), self.path_book.stem,
                                         subject_name=self.profile.name))
        try:
            os.link(innocent, self.path_book)
        except OSError:
            self.skipTest("hard links unavailable")
        with self.assertRaises(ValueError):
            self.load()
        with self.assertRaises(ValueError):
            self.save(ContactBook((self.record,)), BookSnapshot(ContactBook(), innocent.read_bytes()))
        self.assertEqual(self.path_book.read_bytes(), innocent.read_bytes())
