"""Pure offline simulator tests: literal rendering, exact identity and source choice."""
from unittest.mock import Mock
import unittest

from character_simulator import (
    PERSONAL, STANDARD, WEIGHTED, format_output, inspect_simulator, preview_variants,
    render_variant, simulate,
)
from character_texts import CharacterDataError
from test_character_comparison import ADDON, SAVED, SOURCE, Fixture


class SimulatorTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.toc = self.source.parents[2] / (ADDON + ".toc")
        self.toc.write_text("## Version: 0.7.9\n", encoding="utf-8")

    def model(self, locale="deDE", raw=SAVED):
        return inspect_simulator(self.char, ADDON, locale, raw)

    def rng(self, roll):
        result = Mock()
        result.randint.return_value = roll
        result.choice.side_effect = lambda v: v[0]
        return result

    def test_exact_locale_key_context_and_explicit_variant(self):
        model = self.model()
        row = self.row(model.comparison, context="ziel")
        sample = simulate(model, row, PERSONAL, target="Testziel", variant_index=0)
        self.assertEqual(sample.variant.original, "Mein Ziel %s")
        self.assertEqual(sample.variant.rendered, "Mein Ziel Testziel")
        self.assertEqual(format_output(self.char.name, sample.variant), "SameName: Mein Ziel Testziel")
        standard = simulate(model, row, STANDARD, target="Testziel", variant_index=0)
        self.assertEqual(standard.variant.rendered, "Testziel, ja!")
        missing = simulate(model, row, PERSONAL, variant_index=0)
        self.assertIsNone(missing.variant)
        self.assertIn("Zielname", missing.explanation)
        group = self.row(model.comparison)
        self.assertEqual([x.original for x in preview_variants(model, group, PERSONAL)],
                         ["Ja", "Meine Meinung"])
        english = self.model("enUS")
        self.assertEqual(self.row(english.comparison).personal.entries, ("Sure",))
        self.assertIsNone(self.row(english.comparison).standard)
        self.assertEqual(self.path.read_bytes(), SAVED)
        self.assertEqual(self.other_path.read_bytes(), SAVED)
        self.assertEqual(self.source.read_text(encoding="utf-8"), SOURCE)

    def test_placeholder_rendering_is_single_pass_and_conservative(self):
        self.assertEqual(render_variant("HexerRP", "SHADOW_BOLT", "ziel",
                         "*grüßt %s und %p zu 100%%*", target="Test%p", pet="Dämon"),
                         "*grüßt Test%p und Dämon zu 100%*")
        for addon, key, context, line, target, pet in (
                ("HexerRP", "SHADOW_BOLT", "ziel", "%s / %p", "Ziel", ""),
                ("JaegerRP", "HUNTERS_MARK", "ziel", "%p", "Ziel", "Pet"),
                ("HexerRP", "SHADOW_BOLT", "gruppe", "%s", "Ziel", ""),
                ("JaegerRP", "AMBIENT_PET", "direkt", "%s", "Ziel", ""),
                ("RPChatMod", "HELLO", "direkt", "*winkt*", "", ""),
                ("HexerRP", "SHADOW_BOLT", "ziel", "%d", "", ""),
                ("HexerRP", "SHADOW_BOLT", "ziel", "%s", "Ziel|cff", ""),
                ("HexerRP", "SHADOW_BOLT", "ziel", "%s", "/say", ""),
                ("HexerRP", "SHADOW_BOLT", "ziel", "x" * 250 + "%s", "Zielname", "")):
            with self.subTest(line=line, addon=addon), self.assertRaises(CharacterDataError):
                render_variant(addon, key, context, line, target=target, pet=pet)

    def test_weighted_priority_boundaries_and_fallback(self):
        model = self.model()
        self.assertTrue(model.weighted_available)
        self.assertEqual(model.priority.value, 40)
        row = self.row(model.comparison)
        for pct, roll, expected in ((0, 1, STANDARD), (100, 100, PERSONAL),
                                    (40, 40, PERSONAL), (40, 41, STANDARD)):
            rng = self.rng(roll)
            with self.subTest(pct=pct, roll=roll):
                sample = simulate(model, row, WEIGHTED, priority=pct, rng=rng)
                self.assertEqual(sample.variant.source, expected)
                self.assertEqual(sample.roll, roll if pct not in (0, 100) else None)
                self.assertFalse(sample.fallback)
                if pct in (0, 100):
                    rng.randint.assert_not_called()
        personal_only = self.row(model.comparison, "CUSTOM")
        self.assertIsNone(simulate(model, personal_only, WEIGHTED, priority=0, rng=self.rng(1)).variant)
        sample = simulate(model, personal_only, WEIGHTED, priority=40, rng=self.rng(90))
        self.assertEqual(sample.variant.source, PERSONAL)
        self.assertTrue(sample.fallback)
        standard_only = self.row(model.comparison, "THANK")
        sample = simulate(model, standard_only, WEIGHTED, priority=100, rng=self.rng(1))
        self.assertEqual(sample.variant.source, STANDARD)
        self.assertTrue(sample.fallback)
        self.assertEqual(self.path.read_bytes(), SAVED)

    def test_missing_placeholder_fallback_is_within_selected_context(self):
        changed = SAVED.replace(b"Mein Ziel %s", b"Mein Ziel")
        self.path.write_bytes(changed)
        model = self.model(raw=changed)
        row = self.row(model.comparison, context="ziel")
        sample = simulate(model, row, WEIGHTED, priority=10, rng=self.rng(80))
        self.assertEqual(sample.variant.rendered, "Mein Ziel")
        self.assertTrue(sample.fallback)
        self.assertIsNone(simulate(model, row, WEIGHTED, priority=0, rng=self.rng(80)).variant)
        self.assertEqual(self.path.read_bytes(), changed)

    def test_unverified_or_partial_runtime_keeps_manual_preview_only(self):
        self.toc.unlink()
        model = self.model()
        self.assertFalse(model.weighted_available)
        row = self.row(model.comparison)
        self.assertIsNotNone(simulate(model, row, PERSONAL, variant_index=0).variant)
        with self.assertRaises(CharacterDataError):
            simulate(model, row, WEIGHTED)
        self.toc.write_text("## Version: 0.7.9\n", encoding="utf-8")
        partial = SAVED.replace(b'"Ja", "Meine Meinung"', b'"Ja", 123')
        self.path.write_bytes(partial)
        model = self.model(raw=partial)
        self.assertFalse(model.weighted_available)
        self.assertFalse(model.comparison.personal_complete)
        self.path.unlink()
        model = self.model(raw=None)
        self.assertFalse(model.weighted_available)
        self.assertIsNotNone(simulate(model, self.row(model.comparison), STANDARD, variant_index=0).variant)
        self.assertFalse(self.path.exists())

    def test_stale_snapshot_and_invalid_variants_are_rejected(self):
        model = self.model()
        bad = self.row(model.comparison, "BAD")
        variants = preview_variants(model, bad, STANDARD, target="Ziel")
        self.assertIsNone(variants[0].rendered)
        self.assertEqual(variants[1].rendered, "Gut")
        self.assertIsNone(simulate(model, bad, STANDARD, target="Ziel", variant_index=0).variant)
        with self.assertRaises(CharacterDataError):
            simulate(model, bad, STANDARD, variant_index=7)
        self.path.write_bytes(SAVED + b"\n-- changed")
        with self.assertRaises(CharacterDataError):
            self.model()
