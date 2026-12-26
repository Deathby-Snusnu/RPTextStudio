import json
import unittest
from unittest.mock import patch
from ai_translation import inspect_translation, translate

class TranslationTests(unittest.TestCase):
    def test_tokens(self):
        self.assertEqual(inspect_translation("Hallo %s und %p", "Bonjour %p et %s"), [])
        self.assertEqual(inspect_translation("100%% bereit", "100%% ready"), [])
        self.assertTrue(inspect_translation("Hallo %s", "Hello"))
        self.assertTrue(inspect_translation("%% %p", "%p"))
        self.assertTrue(inspect_translation("Hallo", "Hello %q"))

    def test_emotes_and_newlines(self):
        self.assertEqual(inspect_translation("*winkt*", "*waves*"), [])
        self.assertTrue(inspect_translation("*winkt*", "waves"))
        self.assertTrue(inspect_translation("Hallo", "*Hello*"))
        self.assertTrue(inspect_translation("Hallo", "Hello\\nthere".replace("\\n","\n")))

    def test_api_is_explicit_and_not_stored(self):
        raw = json.dumps({"output":[{"content":[
            {"type":"output_text","text":"Hello %s"}]}]}).encode()
        with patch("ai_translation._fetch_with_deadline",return_value=raw) as fetch:
            result=translate("Hallo %s","enUS",api_key="unit-test-key",
                             model="gpt-5-mini",addon="HexerRP")
            self.assertEqual(result,"Hello %s")
            payload=json.loads(fetch.call_args.args[0].data)
            self.assertIs(payload["store"],False)
            self.assertEqual(payload["model"],"gpt-5-mini")
        with self.assertRaises(ValueError):
            translate("Test","frFR",api_key="",model="gpt-5-mini",addon="HexerRP")

    def test_empty_source_is_rejected_before_request(self):
        with patch("ai_translation._fetch_with_deadline") as fetch:
            for source in ("", " \t\n"):
                with self.subTest(source=source), self.assertRaisesRegex(ValueError, "Ausgangstext ist erforderlich"):
                    translate(source, "enUS", api_key="unit-test-key",
                              model="gpt-5-mini", addon="HexerRP")
            fetch.assert_not_called()

if __name__ == "__main__":
    unittest.main()
