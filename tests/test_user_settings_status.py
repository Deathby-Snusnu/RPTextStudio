"""Read-only, bounded presentation of AI preferences and existing update state."""
import unittest
from unittest.mock import patch

from ai_provider_settings import ProviderPreferences, SettingsError
from app_updates import ReleaseCheck
from user_settings_status import provider_summary, update_summary


class SettingsStatusTests(unittest.TestCase):
    def test_provider_summary_never_contains_model_or_secret(self):
        for p, expected in (
                (ProviderPreferences(openai_model="private-model-identifier"), "OpenAI · Modellvorgabe vorhanden"),
                (ProviderPreferences(provider="ollama", ollama_model="local-model"), "Ollama · Modellvorgabe vorhanden"),
                (ProviderPreferences(provider="ollama"), "Ollama · Modell fehlt")):
            with self.subTest(provider=p.provider), patch("user_settings_status.read_preferences", return_value=p):
                self.assertEqual(provider_summary(), expected)

    def test_failed_preferences_omit_raw_error(self):
        with patch("user_settings_status.read_preferences", side_effect=SettingsError("private-path/secret")):
            result = provider_summary()
            self.assertIn("nicht sicher lesbar", result)
            self.assertNotIn("secret", result)

    def test_cached_update_states_no_raw_notes_or_network(self):
        self.assertIn("Noch kein", update_summary())
        result = ReleaseCheck("2.6.2", "3.0.0", "private notes", 1234)
        self.assertEqual(update_summary(result=result), "Letzter Abgleich: Version 3.0.0 verfügbar.")
        self.assertIn("kein neueres Release", update_summary(result=ReleaseCheck("2.6.2", "2.6.2", "", None)))
        self.assertIn("läuft", update_summary(busy=True))
        self.assertIn("Download", update_summary(busy=True, downloading=True))
        self.assertIn("Bestätigung", update_summary(staged=True, result=result))
        self.assertIn("Fehler", update_summary(failed=True, result=result))


if __name__ == "__main__":
    unittest.main()
