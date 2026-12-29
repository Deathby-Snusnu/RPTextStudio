"""Local, review-only recovery with strict scope and stale-data checks."""
from dataclasses import replace
import json
import os
import unittest
from unittest.mock import Mock, patch

from character_collection import (build_job, compose_bundle, run_job, reconcile_job, read_collection,
                                  selectable, acknowledge_generation_conflict)
from character_generation import Catalog, GenerationError
from character_texts import Character
from character_workspace import (
    ReviewRow, Workspace, checkpoint_entry, discard_unreadable_checkpoint, encode_workspace, read_checkpoint, restore_workspace,
    acquire_run_guard, prepare_remaining, workspace_path, write_checkpoint,
)
from test_character_collection import Fixture, ADDON, SOURCE, fake_response


class WorkspaceTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.workspace_dir = self.root / "workspaces"
        self.checkpoint = workspace_path(self.character, ADDON, self.workspace_dir)

    def state(self, mode="missing", count=10, fail_after=None):
        job = self.job(mode, count)
        calls = 0
        def provider(req):
            nonlocal calls
            calls += 1
            if fail_after is not None and calls > fail_after:
                return "{}"
            return fake_response(req)
        result = run_job(job, provider)
        rows = tuple(ReviewRow(d, d.text, True) for d in result.drafts)
        return Workspace(job, job.collection, result.completed, rows)

    def restore(self, raw):
        return restore_workspace(self.checkpoint, raw, self.collection, self.catalog)

    def test_roundtrip_partial_with_manual_edits_no_payload_or_api(self):
        state = self.state(fail_after=1)
        self.assertEqual(state.completed, 1)
        rows = (replace(state.rows[0], edited="Bearbeitet.", approved=False), *state.rows[1:])
        state = replace(state, rows=rows)
        raw = encode_workspace(self.checkpoint, state)
        for forbidden in (b"input_json", b"style", b"SECRET_ACCOUNT", b"SECRET_REALM",
                          b"Privater Name", b"Nicht freigegebene Lore", b"Altbestand",
                          b"personalTextPriority"):
            self.assertNotIn(forbidden, raw)
        self.assertIsNone(read_checkpoint(self.checkpoint))
        write_checkpoint(self.checkpoint, raw, None)
        recovered = self.restore(read_checkpoint(self.checkpoint))
        self.assertEqual(recovered.completed, 1)
        self.assertEqual(recovered.rows, rows)
        self.assertTrue(recovered.job.review_only)
        self.assertTrue(all(r.input_json == "" for r in recovered.job.requests))
        provider = Mock()
        result = run_job(recovered.job, provider)
        self.assertEqual(result.status, "error")
        provider.assert_not_called()
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertEqual(read_checkpoint(self.checkpoint), raw)

    def test_all_modes_restore_and_compose(self):
        for mode in ("missing", "append", "replace", "revise", "translate"):
            with self.subTest(mode=mode):
                state = self.state(mode, 3)
                restored = self.restore(encode_workspace(self.checkpoint, state))
                approved = tuple(replace(r.draft, text=r.edited) for r in restored.rows if r.approved)
                self.assertEqual(compose_bundle(restored.job, approved),
                                 compose_bundle(state.job, approved))
                self.assertEqual(restored.rows, state.rows)

    def test_changed_target_clears_affected_approvals_and_sticky_conflict(self):
        state = self.state("append", 30)
        coord = ("deDE", "HELLO", "gruppe")
        self.assertIn(coord, {r.draft.identity for r in state.rows})
        raw = encode_workspace(self.checkpoint, state)
        self.path.write_bytes(SOURCE.replace(b"Hallo euch.", b"Geaendert."))
        restored = self.restore(raw)
        self.assertIn(coord, restored.job.conflicts)
        self.assertTrue(all(r.approved == (r.draft.identity != coord) for r in restored.rows))
        self.assertEqual(restored.original.pools, tuple(
            p for p in state.original.pools if p in restored.original.pools))
        self.path.write_bytes(SOURCE)
        rec = self.restore(encode_workspace(self.checkpoint, restored))
        self.assertIn(coord, rec.job.conflicts)
        acknowledged = acknowledge_generation_conflict(rec.job, coord, confirmed=True)
        rec = self.restore(encode_workspace(self.checkpoint, replace(rec, job=acknowledged)))
        self.assertNotIn(coord, rec.job.conflicts)
        self.assertTrue(all(not r.approved for r in rec.rows if r.draft.identity == coord))

    def test_translation_source_conflict(self):
        state = self.state("translate", 10)
        before = encode_workspace(self.checkpoint, state)
        self.path.write_bytes(SOURCE.replace(b"Hallo euch.", b"Geaendert."))
        rec = self.restore(before)
        self.assertIn(("frFR", "HELLO", "gruppe"), rec.job.conflicts)
        self.assertTrue(all(not r.approved for r in rec.rows if r.draft.identity in rec.job.conflicts))

    def test_exact_scope_and_no_cross_character(self):
        state = self.state(count=1)
        raw = encode_workspace(self.checkpoint, state)
        for char in (replace(self.character, name="Other"),
                     replace(self.character, account="Other"),
                     replace(self.character, realm="Other"),
                     replace(self.character, client_root=self.root / "other")):
            path = workspace_path(char, ADDON, self.workspace_dir)
            self.assertNotEqual(path, self.checkpoint)
            with self.assertRaises(GenerationError):
                restore_workspace(path, raw, replace(self.collection, character=char), self.catalog)
        self.assertNotEqual(workspace_path(self.character, "SchurkenRP", self.workspace_dir), self.checkpoint)

    def test_reject_malformed_or_partial_success_prefix(self):
        raw = encode_workspace(self.checkpoint, self.state())
        edits = (lambda d: d.update(schema=True), lambda d: d.update(completed=0),
                 lambda d: d["rows"].pop(), lambda d: d["rows"][0]["draft"].update(index=True),
                 lambda d: d["rows"][0]["draft"].update(text="/run bad"),
                 lambda d: d["rows"][0].update(approved=1),
                 lambda d: d["rows"][0].update(edited="x"*4097),
                 lambda d: d["requests"][0].update(input_json="payload"),
                 lambda d: d["requests"][0]["targets"][0].update(key="INVALID_KEY"))
        for edit in edits:
            data = json.loads(raw)
            edit(data)
            with self.subTest(edit=edit), self.assertRaises(GenerationError):
                self.restore(json.dumps(data).encode())
        with self.assertRaises(GenerationError):
            self.restore(raw.replace(b'"schema":1', b'"schema":1,"schema":1'))
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_invalid_manual_draft_can_be_recovered_but_not_applied(self):
        state = self.state(count=1)
        state = replace(state, rows=(replace(state.rows[0], edited="/run invalid"), *state.rows[1:]))
        restored = self.restore(encode_workspace(self.checkpoint, state))
        self.assertEqual(restored.rows[0].edited, "/run invalid")
        with self.assertRaises(GenerationError):
            compose_bundle(restored.job, (replace(restored.rows[0].draft, text=restored.rows[0].edited),))

    def test_atomic_stale_write_and_delete(self):
        first = encode_workspace(self.checkpoint, self.state(count=1))
        second = encode_workspace(self.checkpoint, self.state(count=2))
        write_checkpoint(self.checkpoint, first, None)
        write_checkpoint(self.checkpoint, second, first)
        for candidate in (first, None):
            with self.assertRaises(GenerationError):
                write_checkpoint(self.checkpoint, candidate, first)
        self.assertEqual(read_checkpoint(self.checkpoint), second)
        with patch("character_workspace.Path.replace", side_effect=OSError("test")):
            with self.assertRaises(OSError):
                write_checkpoint(self.checkpoint, first, second)
        self.assertEqual(read_checkpoint(self.checkpoint), second)
        self.assertFalse(list(self.workspace_dir.glob("*.tmp")))
        write_checkpoint(self.checkpoint, None, second)
        self.assertIsNone(read_checkpoint(self.checkpoint))
        with self.assertRaises(GenerationError):
            write_checkpoint(self.checkpoint, None, second)
        write_checkpoint(self.checkpoint, None, second, missing_ok=True)

    def test_missing_ok_does_not_remove_changed_checkpoint(self):
        first = encode_workspace(self.checkpoint, self.state(count=1))
        second = encode_workspace(self.checkpoint, self.state(count=2))
        write_checkpoint(self.checkpoint, second, None)
        with self.assertRaises(GenerationError):
            write_checkpoint(self.checkpoint, None, first, missing_ok=True)
        self.assertEqual(read_checkpoint(self.checkpoint), second)

    def test_hardlink_rejected_and_not_modified(self):
        raw = encode_workspace(self.checkpoint, self.state(count=1))
        self.checkpoint.parent.mkdir()
        target = self.root / "unrelated.json"
        target.write_bytes(raw)
        try:
            os.link(target, self.checkpoint)
        except OSError:
            self.skipTest("hard links unavailable")
        with self.assertRaises(GenerationError):
            read_checkpoint(self.checkpoint)
        with self.assertRaises(GenerationError):
            write_checkpoint(self.checkpoint, None, raw)
        self.assertEqual(target.read_bytes(), raw)

    def test_discard_unreadable_symlink_only_unlinks_entry(self):
        self.checkpoint.parent.mkdir()
        target = self.root / "unrelated.json"
        target.write_bytes(b"keep")
        try:
            self.checkpoint.symlink_to(target)
        except OSError:
            self.skipTest("symbolic links unavailable")
        entry = checkpoint_entry(self.checkpoint)
        discard_unreadable_checkpoint(self.checkpoint, entry)
        self.assertFalse(self.checkpoint.is_symlink())
        self.assertEqual(target.read_bytes(), b"keep")

    def test_corrupt_savedvariables_does_not_change_checkpoint(self):
        raw = encode_workspace(self.checkpoint, self.state(count=1))
        write_checkpoint(self.checkpoint, raw, None)
        self.path.write_bytes(b"not valid Lua")
        with self.assertRaises(ValueError):
            self.restore(raw)
        self.assertEqual(read_checkpoint(self.checkpoint), raw)

    def test_resume_only_missing_request_suffix_across_multiple_restarts(self):
        initial = self.state(count=17, fail_after=1)
        self.assertEqual(len(initial.job.requests), 3)
        self.assertEqual(initial.completed, 1)
        initial = replace(initial, rows=(replace(initial.rows[0], edited="Manuell.", approved=False),
                                         *initial.rows[1:]))
        recovered = self.restore(encode_workspace(self.checkpoint, initial))
        profile = replace(self.profile, race="Gnom")
        pending = prepare_remaining(recovered, self.catalog, profile, ("race",))
        self.assertFalse(pending.review_only)
        self.assertTrue(recovered.job.review_only)
        self.assertEqual(len(pending.requests), 2)
        self.assertEqual([r.targets for r in pending.requests],
                         [r.targets for r in initial.job.requests[1:]])
        self.assertTrue(all("Gnom" in r.input_json for r in pending.requests))
        self.assertTrue(all("Privater Name" not in r.input_json for r in pending.requests))
        provider = Mock(side_effect=[fake_response(pending.requests[0]), "{}"])
        result = run_job(pending, provider)
        self.assertEqual(result.completed, 1)
        self.assertEqual(result.status, "error")
        self.assertEqual(provider.call_count, 2)
        second = replace(recovered, completed=recovered.completed + result.completed,
                         rows=recovered.rows + tuple(ReviewRow(d, d.text, False) for d in result.drafts))
        reopened = self.restore(encode_workspace(self.checkpoint, second))
        self.assertEqual(reopened.rows[:len(initial.rows)], initial.rows)
        final = prepare_remaining(reopened, self.catalog, profile, ("race",))
        self.assertEqual(len(final.requests), 1)
        self.assertEqual(final.requests[0].targets, initial.job.requests[-1].targets)
        provider = Mock(side_effect=fake_response)
        result = run_job(final, provider)
        provider.assert_called_once()
        finished = replace(reopened, completed=3, rows=reopened.rows + tuple(
            ReviewRow(d, d.text, False) for d in result.drafts))
        self.assertEqual(len(finished.rows), 34)
        self.assertEqual(len({(r.draft.identity, r.draft.index) for r in finished.rows}), 34)
        with self.assertRaisesRegex(GenerationError, "bereits"):
            prepare_remaining(finished, self.catalog, profile, ("race",))
        self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_resume_zero_completed_and_all_generation_modes(self):
        for mode in ("missing", "append", "replace"):
            with self.subTest(mode=mode):
                initial = self.state(mode, count=17, fail_after=0)
                recovered = self.restore(encode_workspace(self.checkpoint, initial))
                pending = prepare_remaining(recovered, self.catalog, self.profile, ("race",))
                self.assertEqual(len(pending.requests), 3)
                for original, new in zip(initial.job.requests, pending.requests):
                    self.assertEqual((new.targets, new.variants), (original.targets, original.variants))
                provider = Mock(side_effect=fake_response)
                result = run_job(pending, provider)
                self.assertEqual(result.completed, 3)
                self.assertEqual(provider.call_count, 3)

    def split_revision_or_translation(self, mode):
        raw = SOURCE.replace(b'{"Hallo euch."}', b'{' + b','.join(
            f'"Zeile {i}."'.encode() for i in range(19)) + b'}')
        self.path.write_bytes(raw)
        self.collection = read_collection(self.character, ADDON, raw)
        choices = selectable(self.collection, self.catalog, mode, source_locale="deDE")
        pool = next(p for p in choices if p.key == "HELLO" and p.context == "gruppe"
                    and p.locale == ("deDE" if mode == "revise" else "frFR"))
        job = build_job(self.collection, self.catalog, mode, (pool,), self.profile, ("race",))
        self.assertEqual([len(r.rows) for r in job.requests], [8, 8, 3])
        provider = Mock(side_effect=[fake_response(job.requests[0]), "{}"])
        result = run_job(job, provider)
        self.assertEqual(result.completed, 1)
        rows = tuple(ReviewRow(d, d.text, False) for d in result.drafts)
        return Workspace(job, job.collection, 1, rows)

    def test_resume_revision_and_translation_preserve_exact_remaining_indices(self):
        for mode in ("revise", "translate"):
            with self.subTest(mode=mode):
                initial = self.split_revision_or_translation(mode)
                recovered = self.restore(encode_workspace(self.checkpoint, initial))
                pending = prepare_remaining(recovered, self.catalog, self.profile, ("race",), goal="concise")
                self.assertEqual(len(pending.requests), 2)
                for original, new in zip(initial.job.requests[1:], pending.requests):
                    self.assertEqual(new.rows, original.rows)
                    self.assertEqual((new.locale, new.key, new.context), (original.locale, original.key, original.context))
                    if mode == "translate":
                        self.assertEqual(new.source_locale, original.source_locale)
                        self.assertEqual(new.target, original.target)
                result = run_job(pending, fake_response)
                self.assertEqual(result.completed, 2)
                self.assertEqual([d.index for d in result.drafts], list(range(8, 19)))
                full = tuple(r.draft for r in recovered.rows) + result.drafts
                self.assertEqual(len(compose_bundle(recovered.job, full).pools[0].entries), 19)

    def test_changed_pending_source_or_target_blocks_resume_without_mutation(self):
        for mode in ("revise", "translate"):
            with self.subTest(mode=mode):
                initial = self.split_revision_or_translation(mode)
                raw = encode_workspace(self.checkpoint, initial)
                self.path.write_bytes(self.path.read_bytes().replace(b"Zeile 0.", b"Geaendert."))
                rec = self.restore(raw)
                self.assertTrue(rec.job.conflicts)
                with self.assertRaisesRegex(GenerationError, "geändert"):
                    prepare_remaining(rec, self.catalog, self.profile, ("race",))
                self.assertEqual(len(rec.rows), 8)
                self.assertEqual(rec.completed, 1)
        self.path.write_bytes(SOURCE)
        self.collection = read_collection(self.character, ADDON, SOURCE)
        initial = self.state("missing", 17, fail_after=0)
        pending_target = initial.job.requests[0].targets[0]
        # Create exactly the formerly missing pool.
        from character_text_transfer import Bundle, prepare_import, apply_transfer
        from character_texts import PersonalPool
        pool = PersonalPool(*pending_target.identity, ("Neu vorhanden.",))
        with patch("character_text_edit.assert_wow_closed"):
            plan = prepare_import(self.character, ADDON, SOURCE, Bundle(ADDON, (pool,)), mode="missing")
            apply_transfer(plan, confirmed_closed=True)
        recovered = self.restore(encode_workspace(self.checkpoint, initial))
        with self.assertRaisesRegex(GenerationError, "geändert"):
            prepare_remaining(recovered, self.catalog, self.profile, ("race",))

    def test_rebuild_refuses_changed_local_source_incomplete_prefix_and_stale_snapshot(self):
        initial = self.state(count=17, fail_after=1)
        recovered = self.restore(encode_workspace(self.checkpoint, initial))
        target = recovered.job.requests[1].targets[0]
        catalog = Catalog(ADDON, tuple(t for t in self.catalog.targets if t != target))
        with self.assertRaises(GenerationError):
            prepare_remaining(recovered, catalog, self.profile, ("race",))
        with self.assertRaises(GenerationError):
            prepare_remaining(replace(recovered, rows=recovered.rows[:-1]), self.catalog, self.profile, ("race",))
        with self.assertRaises(GenerationError):
            prepare_remaining(initial, self.catalog, self.profile, ("race",))
        self.path.write_bytes(SOURCE + b"\n")
        with self.assertRaisesRegex(GenerationError, "geändert"):
            prepare_remaining(recovered, self.catalog, self.profile, ("race",))

    def test_run_guard_is_exclusive_and_released_after_close(self):
        with acquire_run_guard(self.checkpoint):
            with self.assertRaises(GenerationError):
                with acquire_run_guard(self.checkpoint):
                    self.fail("Concurrent run acquired the same workspace")
            other = workspace_path(replace(self.character, name="Other"), ADDON, self.workspace_dir)
            with acquire_run_guard(other):
                pass
        with acquire_run_guard(self.checkpoint):
            pass

    def test_completed_pool_conflict_does_not_repeat_or_block_unaffected_suffix(self):
        target = next(t for t in self.catalog.targets if t.identity == ("deDE", "HELLO", "gruppe"))
        others = [t for t in self.catalog.targets if t != target][:16]
        job = build_job(self.collection, self.catalog, "append", (target, *others),
                        self.profile, ("race",), 2)
        provider = Mock(side_effect=[fake_response(job.requests[0]), "{}"])
        result = run_job(job, provider)
        initial = Workspace(job, job.collection, 1, tuple(ReviewRow(d, d.text, True) for d in result.drafts))
        self.path.write_bytes(SOURCE.replace(b"Hallo euch.", b"Geaendert."))
        recovered = self.restore(encode_workspace(self.checkpoint, initial))
        self.assertIn(target.identity, recovered.job.conflicts)
        pending = prepare_remaining(recovered, self.catalog, self.profile, ("race",))
        self.assertEqual(len(pending.requests), 2)
        self.assertNotIn(target, [t for r in pending.requests for t in r.targets])
        provider = Mock(side_effect=fake_response)
        result = run_job(pending, provider)
        self.assertEqual(result.completed, 2)
        self.assertTrue(all(not r.approved for r in recovered.rows if r.draft.identity == target.identity))
