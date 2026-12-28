"""Collection plans, bounded jobs, cancellation, selective transactional writes."""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import multiprocessing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import Mock, patch

from character_collection import (
    Draft, MAX_DRAFT_LINES, build_job, bundle_bytes, capacity_warning, compose_bundle,
    discover_collection_catalog, estimate, identity, prepare_collection_import,
    read_collection, reconcile_job, acknowledge_generation_conflict, run_job, selectable,
)
from character_generation import Catalog, GenerationError, Request, Target
from character_generation_openai import OpenAIProvider
from character_profiles import CharacterProfile
from character_revision import RevisionRequest
from character_text_transfer import apply_transfer, parse_bundle
from character_texts import Character, CharacterDataError, PersonalPool, inventory_from_bytes

ADDON = "RPChatMod"
SOURCE = b'''RPChatMod_CharacterDB = {
    personalTextPriority = 67,
    personalTexts = { HELLO = {"Altbestand"} },
    personalTextsByLocale = {
        deDE = {
            HELLO = { ziel = {"Hallo, %s.", "Noch ein Gruss, %s."}, gruppe = {"Hallo euch."} },
            MY_ACTION = {"Individueller Text."},
        },
        enUS = { HELLO = { gruppe = {"Hello."} } },
    },
}
'''
SOURCE_KEYS = ["HELLO", "BYE", *("ACTION_" + str(i) for i in range(10))]


def fake_response(request):
    if isinstance(request, RevisionRequest):
        return json.dumps({"locale": request.locale, "key": request.key, "context": request.context,
                           "revisions": [{"index": row.index + 1,
                                          "text": "Neu: " + row.original} for row in request.rows]})
    return json.dumps({"pools": [
        {"locale": t.locale, "key": t.key, "context": t.context,
         "entries": [f"Neue Variante {i+1} {t.key}." for i in range(request.variants)]}
        for t in request.targets]})


class Fixture:
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.character = Character(self.root / "client", "SECRET_ACCOUNT", "SECRET_REALM", "Alda")
        self.character.saved_variables.mkdir(parents=True)
        self.path = self.character.saved_variables / (ADDON + ".lua")
        self.path.write_bytes(SOURCE)
        for locale in ("deDE", "enUS", "frFR"):
            folder = self.character.client_root / "Interface/AddOns/RPChatMod/locales" / locale
            folder.mkdir(parents=True)
            data = "\n".join(f'addon.localeData.{locale}.generalTexts.{key} = '
                             '{gruppe={"General."},ziel={"%s, general."}}'
                             for key in SOURCE_KEYS)
            (folder / "General.lua").write_text(data, encoding="utf-8")
        self.collection = read_collection(self.character, ADDON, SOURCE)
        self.catalog = discover_collection_catalog(self.character.client_root, ADDON)
        self.profile = CharacterProfile("Privater Name", race="Zwerg", personality="Ironisch",
                                        lore="Nicht freigegebene Lore")

    def job(self, mode="missing", count=10, variants=2):
        return build_job(self.collection, self.catalog, mode,
                         selectable(self.collection, self.catalog, mode)[:count],
                         self.profile, ("race",), variants)


class CollectionTests(Fixture, unittest.TestCase):
    def test_multi_language_catalog_and_default_exclusion(self):
        self.assertEqual(len(self.catalog.targets), 72)
        selected = selectable(self.collection, self.catalog, "missing")
        self.assertEqual(len(selected), 69)
        self.assertNotIn(("deDE", "HELLO", "ziel"), {identity(t) for t in selected})
        self.assertIn(("frFR", "HELLO", "ziel"), {identity(t) for t in selected})
        self.assertEqual(len(selectable(self.collection, self.catalog, "revise")), 4)

    def test_requests_chunked_and_privacy(self):
        job = self.job(count=17)
        self.assertEqual([len(r.targets) for r in job.requests], [8, 8, 1])
        self.assertEqual(job.line_count, 34)
        for req in job.requests:
            self.assertNotIn("SECRET_", req.input_json)
            self.assertNotIn("Nicht freigegebene Lore", req.input_json)
            self.assertNotIn("Privater Name", req.input_json)
            self.assertNotIn("Individueller Text", req.input_json)
            self.assertNotIn(str(self.character.client_root), req.input_json)

    def test_revision_reads_custom_pool_and_only_selected_originals(self):
        choices = selectable(self.collection, self.catalog, "revise")
        target = next(p for p in choices if p.key == "MY_ACTION")
        job = build_job(self.collection, self.catalog, "revise", [target], None, (), 1)
        self.assertEqual(len(job.requests), 1)
        self.assertIsInstance(job.requests[0], RevisionRequest)
        self.assertIn("Individueller Text", job.requests[0].input_json)
        self.assertNotIn("Hallo euch.", job.requests[0].input_json)
        self.assertNotIn("Altbestand", job.requests[0].input_json)
        self.assertNotIn("SECRET_", job.requests[0].input_json)

    def test_revise_large_pool_split_with_exact_indices(self):
        raw = SOURCE.replace(b'{"Individueller Text."}', b'{' + b','.join(
            f'"Zeile {i}."'.encode() for i in range(19)) + b'}')
        self.path.write_bytes(raw)
        collection = read_collection(self.character, ADDON, raw)
        pool = next(p for p in collection.pools if p.key == "MY_ACTION")
        job = build_job(collection, self.catalog, "revise", [pool], None, (), 1)
        self.assertEqual([len(r.rows) for r in job.requests], [8,8,3])
        self.assertEqual([row.index for req in job.requests for row in req.rows], list(range(19)))

    def test_job_limits_and_unknown_choices(self):
        many = tuple(Target("deDE", f"KEY_{i}", "gruppe", ("%%",)) for i in range(200))
        cat = Catalog(ADDON, many)
        with self.assertRaisesRegex(GenerationError, "höchstens"):
            build_job(self.collection, cat, "missing", many, self.profile, ("race",), 8)
        with self.assertRaises(GenerationError):
            build_job(self.collection, self.catalog, "missing", [many[0]], self.profile, ("race",), 1)
        selected = selectable(self.collection, self.catalog, "missing")[:1]
        with self.assertRaises(GenerationError):
            build_job(self.collection, self.catalog, "missing", selected, None, ())
        with self.assertRaises(GenerationError):
            build_job(self.collection, self.catalog, "missing", selected * 2, self.profile, ("race",))

    def test_append_capacity_rejected_before_provider(self):
        raw = SOURCE.replace(b'{"Hallo euch."}', b'{' + b','.join(
            f'"Zeile {i}."'.encode() for i in range(99)) + b'}')
        self.path.write_bytes(raw)
        coll = read_collection(self.character, ADDON, raw)
        target = next(t for t in self.catalog.targets if identity(t)==("deDE","HELLO","gruppe"))
        with self.assertRaisesRegex(GenerationError, "maximal 100"):
            build_job(coll, self.catalog, "append", [target], self.profile, ("race",), 2)

    def test_pool_capacity_warning_counts_only_new_targets(self):
        pools = tuple(PersonalPool("deDE", f"KEY_{i}", "gruppe", ("Text.",))
                      for i in range(1500))
        collection = replace(self.collection, pools=pools)
        existing = Target("deDE", "KEY_0", "gruppe", ())
        new = Target("deDE", "NEW", "gruppe", ())
        self.assertIn("höchstens 0", capacity_warning(collection, "missing", [new]))
        self.assertEqual(capacity_warning(collection, "replace", [existing]), "")
        self.assertIn("1 neuen Pools", capacity_warning(collection, "append", [existing, new]))
        self.assertEqual(capacity_warning(replace(collection, pools=pools[:-1]), "missing", [new]), "")
        self.assertEqual(capacity_warning(collection, "revise", pools[:1]), "")
        self.assertEqual(capacity_warning(replace(collection, snapshot=None), "missing", [new]), "")

    def test_run_success_and_exact_calls(self):
        job = self.job(count=17)
        fake = Mock(side_effect=fake_response)
        step = Mock()
        result = run_job(job, fake, on_step=step)
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.completed, 3)
        self.assertEqual(len(result.drafts), 34)
        self.assertEqual(fake.call_count, 3)
        self.assertEqual(step.call_count, 3)
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_failure_retains_first_batch_and_prevents_remainder(self):
        job = self.job(count=17)
        fake = Mock(side_effect=[fake_response(job.requests[0]), "{}"])
        result = run_job(job, fake)
        self.assertEqual((result.status, result.completed, len(result.drafts)), ("error", 1, 16))
        self.assertEqual(fake.call_count, 2)

    def test_cancellation_between_requests_or_during_response(self):
        job = self.job(count=17)
        cancelled = Event()
        fake = Mock(side_effect=fake_response)
        result = run_job(job, fake, cancelled=cancelled.is_set, on_step=lambda *_: cancelled.set())
        self.assertEqual((result.status, result.completed), ("cancelled", 1))
        fake.assert_called_once()
        cancelled.clear()
        def abort(req):
            cancelled.set()
            return fake_response(req)
        fake = Mock(side_effect=abort)
        result = run_job(job, fake, cancelled=cancelled.is_set)
        self.assertEqual((result.status, result.completed, len(result.drafts)), ("cancelled", 0, 0))
        fake.assert_called_once()

    def test_stale_snapshot_before_next_request_prevents_leak_and_write(self):
        job = self.job(count=17)
        fake = Mock(side_effect=fake_response)
        result = run_job(job, fake, on_step=lambda *_: self.path.write_bytes(SOURCE + b"\n"))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.completed, 1)
        fake.assert_called_once()
        with self.assertRaises(GenerationError):
            prepare_collection_import(job, result.drafts[:1])

    def test_reconcile_unrelated_change_preserves_snapshot_and_new_data(self):
        job = self.job(count=2)
        drafts = run_job(job, fake_response).drafts
        newer = SOURCE.replace(b"personalTextPriority = 67", b"personalTextPriority = 42").replace(
            b"Individueller Text.", b"Aktuell geaendert.")
        self.path.write_bytes(newer)
        refreshed = reconcile_job(job)
        self.assertEqual(refreshed.collection.snapshot, newer)
        self.assertEqual(refreshed.requests, job.requests)
        self.assertEqual(refreshed.conflicts, frozenset())
        provider = Mock()
        result = run_job(refreshed, provider)
        self.assertEqual(result.status, "error")
        provider.assert_not_called()
        plan = prepare_collection_import(refreshed, [replace(drafts[0], text="Manuell angepasst.")])
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_transfer(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), newer)
        self.assertIn(b"personalTextPriority = 42", self.path.read_bytes())
        self.assertIn(b"Aktuell geaendert.", self.path.read_bytes())
        self.assertIn(b"Manuell angepasst.", self.path.read_bytes())

    def test_reconcile_new_missing_target_blocks_only_affected_pool(self):
        coords = (("deDE", "BYE", "gruppe"), ("deDE", "ACTION_0", "gruppe"))
        targets = [t for t in self.catalog.targets if t.identity in coords]
        job = build_job(self.collection, self.catalog, "missing", targets, self.profile, ("race",), 1)
        drafts = run_job(job, fake_response).drafts
        changed = SOURCE.replace(b'MY_ACTION = {"Individueller Text."},',
                                 b'MY_ACTION = {"Individueller Text."}, BYE = {gruppe={"Neue lokale Zeile."}},')
        self.path.write_bytes(changed)
        fresh = reconcile_job(job)
        self.assertEqual(fresh.conflicts, {coords[0]})
        self.assertEqual(reconcile_job(fresh).conflicts, {coords[0]})
        bad = next(d for d in drafts if d.identity == coords[0])
        good = next(d for d in drafts if d.identity == coords[1])
        with self.assertRaisesRegex(GenerationError, "Konfliktpool"):
            compose_bundle(fresh, [bad])
        with self.assertRaises(GenerationError):
            acknowledge_generation_conflict(fresh, coords[0], confirmed=True)
        self.assertEqual(compose_bundle(fresh, [good]).pools[0].key, "ACTION_0")
        self.assertEqual(self.path.read_bytes(), changed)

    def test_reconcile_append_replace_requires_fresh_explicit_review(self):
        coord = ("deDE", "HELLO", "gruppe")
        target = next(t for t in self.catalog.targets if t.identity == coord)
        changed = SOURCE.replace(b"Hallo euch.", b"Neue lokale Zeile.")
        again = changed.replace(b"Neue lokale Zeile.", b"Noch neuer.")
        for mode, expected in (("append", ("Neue lokale Zeile.", "Neue Variante 1 HELLO.")),
                               ("replace", ("Neue Variante 1 HELLO.",))):
            self.path.write_bytes(SOURCE)
            job = build_job(self.collection, self.catalog, mode, [target], self.profile, ("race",), 1)
            drafts = run_job(job, fake_response).drafts
            self.path.write_bytes(changed)
            refreshed = reconcile_job(job)
            self.assertEqual(refreshed.conflicts, {coord})
            with self.assertRaises(GenerationError):
                compose_bundle(refreshed, drafts)
            with self.assertRaises(GenerationError):
                acknowledge_generation_conflict(refreshed, coord)
            reviewed = acknowledge_generation_conflict(refreshed, coord, confirmed=True)
            self.assertEqual(reviewed.conflicts, frozenset())
            self.assertEqual(compose_bundle(reviewed, drafts).pools[0].entries, expected)
            self.assertEqual(self.path.read_bytes(), changed)
            self.path.write_bytes(again)
            with self.assertRaises(GenerationError):
                prepare_collection_import(reviewed, drafts)
            with self.assertRaises(GenerationError):
                acknowledge_generation_conflict(refreshed, coord, confirmed=True)
            self.assertEqual(reconcile_job(reviewed).conflicts, {coord})
        self.path.write_bytes(SOURCE)

    def test_reconcile_revision_blocks_entire_pool_when_one_original_changes(self):
        job = self.job("revise", 4)
        drafts = run_job(job, fake_response).drafts
        coord = ("deDE", "HELLO", "ziel")
        self.path.write_bytes(SOURCE.replace(b"Noch ein Gruss, %s.", b"Neu lokal, %s."))
        fresh = reconcile_job(job)
        self.assertEqual(fresh.conflicts, {coord})
        row = next(d for d in drafts if d.identity == coord and d.index == 0)
        with self.assertRaises(GenerationError):
            compose_bundle(fresh, [row])
        good = next(d for d in drafts if d.identity == ("deDE", "HELLO", "gruppe"))
        self.assertEqual(compose_bundle(fresh, [good]).pools[0].entries, ("Neu: Hallo euch.",))
        self.path.write_bytes(SOURCE)
        self.assertEqual(reconcile_job(fresh).conflicts, {coord})

    def test_reconcile_translation_checks_source_and_destination(self):
        choices = selectable(self.collection, self.catalog, "translate", source_locale="deDE")
        job = build_job(self.collection, self.catalog, "translate", choices, None, ())
        drafts = run_job(job, fake_response).drafts
        self.assertEqual(len(drafts), 5)
        changed = SOURCE.replace(b"Noch ein Gruss, %s.", b"Neu lokal, %s.").replace(
            b'enUS = { HELLO = { gruppe = {"Hello."} } },',
            b'enUS = { HELLO = { gruppe = {"Hello."} } }, frFR = {HELLO = {gruppe={"Bonjour."}}},')
        self.path.write_bytes(changed)
        fresh = reconcile_job(job)
        self.assertEqual(fresh.conflicts, {("enUS", "HELLO", "ziel"), ("frFR", "HELLO", "ziel"),
                                           ("frFR", "HELLO", "gruppe")})
        with self.assertRaises(GenerationError):
            compose_bundle(fresh, drafts)
        self.assertEqual(self.path.read_bytes(), changed)

    def test_reconcile_invalid_file_keeps_original_and_missing_file_never_writes(self):
        job = self.job("revise", 4)
        self.path.write_bytes(b"not valid Lua")
        with self.assertRaises(ValueError):
            reconcile_job(job)
        self.assertEqual(job.collection.snapshot, SOURCE)
        self.assertEqual(job.conflicts, frozenset())
        self.path.unlink()
        fresh = reconcile_job(job)
        self.assertIsNone(fresh.collection.snapshot)
        self.assertEqual(fresh.conflicts, {identity(p) for p in job.collection.pools})
        self.assertFalse(self.path.exists())

    def test_missing_mode_only_approved_pools_and_variants(self):
        job = self.job()
        result = run_job(job, fake_response)
        selected = result.drafts[:1] + result.drafts[2:3]
        bundle = compose_bundle(job, selected)
        self.assertEqual(len(bundle.pools), 2)
        self.assertTrue(all(len(p.entries) == 1 for p in bundle.pools))
        self.assertEqual(parse_bundle(bundle_bytes(bundle)), bundle)
        plan = prepare_collection_import(job, selected)
        self.assertEqual(plan.mode, "missing")
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_transfer(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), SOURCE)
        before = inventory_from_bytes(SOURCE, ADDON)
        after = inventory_from_bytes(self.path.read_bytes(), ADDON)
        self.assertTrue(all(p in after.pools for p in before.pools))
        self.assertIn(b"personalTextPriority = 67", self.path.read_bytes())

    def test_append_and_replace_semantics(self):
        coord = ("deDE", "HELLO", "gruppe")
        target = next(t for t in self.catalog.targets if identity(t) == coord)
        for mode, expected in (("append", ("Hallo euch.", "Neue Variante 1 HELLO.")),
                               ("replace", ("Neue Variante 1 HELLO.",))):
            job = build_job(self.collection, self.catalog, mode, [target], self.profile, ("race",), 2)
            result = run_job(job, fake_response)
            bundle = compose_bundle(job, result.drafts[:1])
            self.assertEqual(bundle.pools[0].entries, expected)
            self.assertEqual(prepare_collection_import(job, result.drafts[:1]).mode, "replace")

    def test_revision_bundle_keeps_unapproved_and_other_pool(self):
        job = self.job("revise", 4)
        result = run_job(job, fake_response)
        row = next(d for d in result.drafts if d.identity == ("deDE", "HELLO", "ziel") and d.index == 0)
        bundle = compose_bundle(job, [row])
        self.assertEqual(bundle.pools[0].entries, ("Neu: Hallo, %s.", "Noch ein Gruss, %s."))
        plan = prepare_collection_import(job, [row])
        self.assertEqual(len(plan.before), len(plan.after))
        with patch("character_text_edit.assert_wow_closed"):
            backup = apply_transfer(plan, confirmed_closed=True)
        self.assertEqual(backup.read_bytes(), SOURCE)
        self.assertIn(b"personalTextPriority = 67", self.path.read_bytes())

    def test_edited_approval_checks_placeholders_duplicates_and_identity(self):
        job = self.job("revise", 4)
        draft = next(d for d in run_job(job, fake_response).drafts if "%s" in d.text)
        with self.assertRaises(GenerationError):
            compose_bundle(job, [replace(draft, text="Keine Platzhalter.")])
        with self.assertRaises(GenerationError):
            compose_bundle(job, [replace(draft, original="Falscher Text")])
        job = self.job(count=2)
        d1, d2, *_ = run_job(job, fake_response).drafts
        with self.assertRaises(GenerationError):
            compose_bundle(job, [d1, replace(d2, text=d1.text)])
        with self.assertRaises(GenerationError):
            compose_bundle(job, [replace(d1, text="Ungültig %p.")])

    def test_export_without_savedvariables_but_never_write(self):
        self.path.unlink()
        coll = read_collection(self.character, ADDON, None)
        job = build_job(coll, self.catalog, "missing", self.catalog.targets[:2],
                        self.profile, ("race",), 1)
        drafts = run_job(job, fake_response).drafts
        self.assertEqual(len(compose_bundle(job, drafts).pools), 2)
        with self.assertRaises(CharacterDataError):
            prepare_collection_import(job, drafts)
        self.assertFalse(self.path.exists())


class CancellationTests(Fixture, unittest.TestCase):
    def test_cancel_during_process_start_does_not_send(self):
        received = Event()
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.set()
                self.send_response(200)
                self.end_headers()
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        cancelled = Event()
        original_start = multiprocessing.process.BaseProcess.start
        def delayed_start(process):
            original_start(process)
            time.sleep(0.5)
            cancelled.set()
        before = {p.pid for p in multiprocessing.active_children()}
        provider = OpenAIProvider("test-not-real", timeout=10, cancelled=cancelled.is_set)
        with patch("multiprocessing.process.BaseProcess.start", delayed_start), \
             patch("character_generation_openai.ENDPOINT", f"http://127.0.0.1:{server.server_port}/"):
            result = run_job(self.job(count=1), provider, cancelled=cancelled.is_set)
        self.assertEqual(result.status, "cancelled")
        self.assertFalse(received.wait(0.3))
        self.assertEqual({p.pid for p in multiprocessing.active_children()} - before, set())

    def test_actual_local_http_wait_cancelled_and_child_reaped(self):
        started = Event()
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                started.set()
                self.send_response(200)
                self.end_headers()
                try:
                    for _ in range(50):
                        self.wfile.write(b"x")
                        self.wfile.flush()
                        time.sleep(0.1)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        cancelled = Event()
        def cancel_after_request_starts():
            started.wait(8)
            cancelled.set()
        canceller = Thread(target=cancel_after_request_starts, daemon=True)
        canceller.start()
        before = {p.pid for p in multiprocessing.active_children()}
        start = time.monotonic()
        provider = OpenAIProvider("test-not-real", timeout=10, cancelled=cancelled.is_set)
        with patch("character_generation_openai.ENDPOINT", f"http://127.0.0.1:{server.server_port}/"):
            result = run_job(self.job(count=17), provider, cancelled=cancelled.is_set)
        self.assertEqual((result.status, result.completed), ("cancelled", 0))
        self.assertTrue(started.is_set())
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual({p.pid for p in multiprocessing.active_children()} - before, set())
