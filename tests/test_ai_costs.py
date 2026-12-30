"""Offline estimate, usage/error accounting, local rates and consent."""
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from ai_costs import (CostError, CostSettings, Rates, UsageTracker, read_costs,
                      save_costs, tracked_fetch, usage_counts)
from ai_translation import translate, translation_payload
from character_generation import GenerationError
from character_generation_openai import OpenAIProvider
from character_generation_ollama import OllamaProvider
from test_character_collection import Fixture


def raw_usage(i=1000, o=500, cached=200, **details):
    return json.dumps({"usage": {"input_tokens": i, "output_tokens": o,
                                 "input_tokens_details": {"cached_tokens": cached},
                                 "output_tokens_details": {"reasoning_tokens": 400}}, **details}).encode()


class CostsTests(unittest.TestCase):
    def setUp(self):
        self.rate = Rates(D("2"), D("8"), D("0.5"))
        self.settings = CostSettings((("model-a", self.rate),))

    def test_exact_model_estimate_and_unknown_price(self):
        payload = {"model": "model-a", "input": "Hallo", "max_output_tokens": 3000}
        tracker = UsageTracker("openai", "model-a", self.settings)
        e = tracker.estimate([payload, payload])
        self.assertEqual(e.requests, 2)
        self.assertEqual(e.output_limit, 6000)
        self.assertEqual(e.amount, self.rate.cost(e.inputs, 6000))
        self.assertFalse(e.warnings)
        unknown = UsageTracker("openai", "model-a-2027", self.settings)
        e = unknown.estimate([payload, payload])
        self.assertIsNone(e.amount)
        self.assertTrue(e.warnings)
        self.assertIn("Kosten unbekannt", unknown.preview(e))
        self.assertNotIn("0,000000 USD", unknown.preview(e))

    def test_warning_thresholds(self):
        tracker = UsageTracker("openai", "model-a",
                               CostSettings(self.settings.models, 1, 1, D("0")))
        e = tracker.estimate([{"max_output_tokens": 3000}])
        self.assertEqual(len(e.warnings), 3)
        self.assertIn("keine", tracker.preview(e))

    def test_reported_usage_no_double_count_reasoning_and_partial_cost(self):
        tracker = UsageTracker("openai", "model-a", self.settings)
        tracker.record(raw_usage(status="incomplete"))
        tracker.record(None)
        self.assertEqual(usage_counts(raw_usage(), "openai"), (1000, 500, 200))
        self.assertEqual(self.rate.cost(1000, 500, 200), D("0.0057"))
        summary = tracker.summary()
        self.assertIn("1/2", summary)
        self.assertIn("0,005700 USD", summary)
        self.assertIn("Gesamtkosten unbekannt", summary)
        self.assertIn("500 Ausgabetokens", summary)
        self.assertIn("frühere Läufe nicht enthalten", summary)

    def test_malformed_usage_never_invents_zero(self):
        for raw in (None, b"{}", b'{"usage":{"input_tokens":true,"output_tokens":0}}',
                    b'{"usage":{"input_tokens":1,"input_tokens":2,"output_tokens":1}}',
                    b'{"usage":{"input_tokens":-1,"output_tokens":0}}',
                    b"x" * (512 * 1024 + 1)):
            self.assertIsNone(usage_counts(raw, "openai"))
        self.assertEqual(usage_counts(raw_usage(cached=1001), "openai"), (1000, 500, None))
        tracker = UsageTracker("openai", "model-a", self.settings)
        tracker.record(raw_usage(cached=None))
        self.assertIn("0,006000 USD", tracker.summary())
        self.assertIn("Unbekannte Cache-Rabatte", tracker.summary())

    def test_local_usage_and_no_cloud_rate(self):
        tracker = UsageTracker("ollama", "model-a", self.settings)
        tracker.record(b'{"prompt_eval_count":17,"eval_count":9,"done":false}')
        e = tracker.estimate([{"options":{"num_predict":100}}])
        self.assertIsNone(e.amount)
        self.assertFalse(e.warnings)
        self.assertIn("17 Eingabe- und 9 Ausgabetokens", tracker.summary())
        self.assertIn("keine direkte OpenAI", tracker.preview(e))
        self.assertNotIn("USD", tracker.summary())

    def test_transport_failure_recorded_once(self):
        tracker = UsageTracker("openai", "model-a", self.settings)
        def fail():
            raise GenerationError("cancelled")
        with self.assertRaises(GenerationError):
            tracked_fetch(tracker, fail)
        self.assertIn("0/1", tracker.summary())
        self.assertIn("Gesamtkosten unbekannt", tracker.summary())

    def test_settings_roundtrip_conflicts_and_secret_validation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "costs.json"
            initial = read_costs(path)
            saved = save_costs(self.settings, initial, path)
            self.assertEqual(read_costs(path).settings, self.settings)
            with self.assertRaises(CostError):
                save_costs(self.settings, initial, path)
            for model in ("sk-abc", "test-private-key"):
                with self.assertRaises(CostError):
                    save_costs(CostSettings(((model, self.rate),)), saved, path, secret="test-private-key")
            self.assertNotIn("test-private-key", path.read_text())
            path.write_text('{"schema":1}')
            with self.assertRaises(CostError):
                read_costs(path)
            with patch("ai_costs.cost_path", return_value=path):
                tracker = UsageTracker("openai", "model-a")
                self.assertIsNone(tracker.rate)
                self.assertTrue(tracker.settings_error)

    def test_mocked_legacy_translation_uses_same_bounded_payload(self):
        tracker = UsageTracker("openai", "model-a", self.settings)
        raw = raw_usage(status="incomplete", incomplete_details={"reason":"max_output_tokens"})
        with patch("ai_translation._fetch_with_deadline", return_value=raw) as fetch:
            with self.assertRaises(RuntimeError):
                translate("Hallo", "enUS", api_key="test-key", model="model-a", addon="RPChatMod", usage=tracker)
            fetch.assert_called_once()
            self.assertEqual(json.loads(fetch.call_args.args[0].data),
                             translation_payload("Hallo", "enUS", model="model-a", addon="RPChatMod"))
        self.assertIn("1/1", tracker.summary())


class AdapterCostsTests(Fixture, unittest.TestCase):
    def test_workshop_adapters_record_incomplete_response(self):
        request = self.job(count=1).requests[0]
        for kind, factory, module, raw in (
            ("openai", lambda t: OpenAIProvider("test-key", "model-a", usage=t),
             "character_generation_openai", raw_usage(status="incomplete")),
            ("ollama", lambda t: OllamaProvider("model-a", usage=t),
             "character_generation_ollama", b'{"done":true,"done_reason":"length","prompt_eval_count":1000,"eval_count":500}'),
        ):
            with self.subTest(kind=kind):
                tracker = UsageTracker(kind, "model-a", CostSettings())
                provider = factory(tracker)
                e = tracker.estimate((provider.payload(request),))
                self.assertGreater(e.output_limit, 0)
                with patch(module + "._fetch_with_deadline", return_value=raw) as fetch:
                    with self.assertRaises(GenerationError):
                        provider(request)
                    fetch.assert_called_once()
                self.assertIn("1/1", tracker.summary())


try:
    from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QPushButton, QVBoxLayout
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class CostDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_warning_acknowledgement_and_config_save(self):
        from ai_costs_dialog import CostDialog, add_cost_preview
        dlg = QDialog()
        layout = QVBoxLayout(dlg)
        send = QPushButton("Send")
        tracker = UsageTracker("openai", "model-a", CostSettings())
        add_cost_preview(layout, tracker, [{"max_output_tokens": 100}] * 2, send)
        self.assertFalse(send.isEnabled())
        confirm = dlg.findChild(QCheckBox)
        confirm.setChecked(True)
        self.assertTrue(send.isEnabled())
        confirm.setChecked(False)
        self.assertFalse(send.isEnabled())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "costs.json"
            editor = CostDialog(dlg, "model-a", path=path)
            self.assertFalse(path.exists())
            editor.configured.setChecked(True)
            editor.input.setValue(2)
            editor.output.setValue(8)
            editor.save()
            self.assertEqual(read_costs(path).settings.rates("model-a").output, D("8"))
        dlg.deleteLater()
