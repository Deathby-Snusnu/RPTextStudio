"""Model contract, disclosure and untrusted relationship reply validation."""
from dataclasses import replace
import json
import unittest
from unittest.mock import Mock, patch

from character_generation import GenerationError, Catalog, Target, build_request as generation_request
from character_generation_openai import OpenAIProvider, request_contract
from character_generation_ollama import OllamaProvider
from character_profiles import CharacterProfile
from character_relationship_suggestion import (
    build_request, suggest, validate_result, validate_draft, INSTRUCTIONS, SCHEMA,
)


class RelationshipSuggestionTests(unittest.TestCase):
    def setUp(self):
        self.main = CharacterProfile("Grimnir", race="Zwerg", personality="Ironisch",
                                     lore="PRIVATE_MAIN", relationships="PRIVATE_REL", avoid="PRIVATE_AVOID")
        self.contact = CharacterProfile("Biergar", race="Zwerg", lore="Fährtensucher",
                                        companions="PRIVATE_PET", relationships="PRIVATE_CONTACT")

    def test_explicit_directed_payload_and_no_hidden_fields(self):
        request = build_request(self.main, self.contact, ("personality",), ("lore",))
        self.assertEqual(json.loads(request.input_json), {
            "language": "Deutsch",
            "main_character": {"name": "Grimnir", "profile": {"personality": "Ironisch"}},
            "contact": {"name": "Biergar", "profile": {"lore": "Fährtensucher"}},
        })
        self.assertNotIn("PRIVATE", request.input_json)
        rev = build_request(self.contact, self.main, ("lore",), ("personality",), locale="enUS")
        self.assertEqual(json.loads(rev.input_json)["main_character"]["name"], "Biergar")
        self.assertEqual(json.loads(rev.input_json)["language"], "English")

    def test_existing_text_opt_in_and_no_empty_context(self):
        with self.assertRaises(GenerationError):
            build_request(self.main, self.contact)
        request = build_request(self.main, self.contact, existing="Vertraute Freunde", locale="frFR")
        self.assertEqual(json.loads(request.input_json)["existing_relationship"], "Vertraute Freunde")
        self.assertNotIn("PRIVATE", request.input_json)
        self.assertNotIn("existing_relationship", json.loads(
            build_request(self.main, self.contact, ("race",)).input_json))

    def test_rejects_bad_fields_scope_locale_and_size(self):
        for main, contact, keys, kwargs in [
            (self.main, self.main, ("race",), {}),
            (self.main, replace(self.contact, name=" grimnir "), ("race",), {}),
            (self.main, self.contact, ("no_such_field",), {}),
            (self.main, self.contact, ("race","race"), {}),
            (self.main, self.contact, ("speech",), {}),
            (self.main, self.contact, ("race",), {"locale":"unknown"}),
            (self.main, self.contact, ("race",), {"existing":"x"*601}),
            (replace(self.main, lore="\U0001f600"*8000),
             replace(self.contact, lore="\U0001f600"*8000), ("lore",), {"contact_fields":("lore",)}),
        ]:
            with self.subTest(keys=keys, kwargs=kwargs.keys()), self.assertRaises(GenerationError):
                build_request(main, contact, keys, **kwargs)

    def test_strict_response_and_edit_validation(self):
        self.assertEqual(validate_result('{"relationship":"  Freundlich verbunden.  "}'),
                         "Freundlich verbunden.")
        self.assertEqual(validate_draft("Ein Satz.\nNoch einer."), "Ein Satz.\nNoch einer.")
        for raw in ('{}', '[]', 'not json', '{"relationship":"a","relationship":"b"}',
                    '{"relationship":"a","extra":"b"}', '{"relationship":1}',
                    '{"relationship":" "}', '{"relationship":"a\\u202eb"}',
                    '{"relationship":"a\\u0000b"}', json.dumps({"relationship":"a"*601}),
                    'x'*8193, '{"relationship":"\\ud800"}'):
            with self.subTest(raw=raw[:80]), self.assertRaises(GenerationError):
                validate_result(raw)

    def test_provider_payloads_and_exact_single_request(self):
        request = build_request(self.main, self.contact, ("race",), ("lore",))
        openai = OpenAIProvider("test-key", "test-model")
        ollama = OllamaProvider("test-model")
        a, b = openai.payload(request), ollama.payload(request)
        self.assertEqual(a["input"], request.input_json)
        self.assertEqual(a["instructions"], INSTRUCTIONS)
        self.assertEqual(a["text"]["format"]["schema"], SCHEMA)
        self.assertFalse(a["store"])
        self.assertNotIn("test-key", json.dumps(a))
        self.assertEqual(b["messages"][1]["content"], request.input_json)
        self.assertEqual(b["format"], SCHEMA)
        self.assertFalse(b["stream"])
        fake = Mock(return_value='{"relationship":"Eine mögliche freundschaftliche Rivalität."}')
        self.assertEqual(suggest(request, fake), "Eine mögliche freundschaftliche Rivalität.")
        fake.assert_called_once_with(request)

    def test_openai_and_ollama_transport_with_mock_response(self):
        request = build_request(self.main, self.contact, ("race",), ("lore",))
        reply = '{"relationship":"Freunde im Clan."}'
        cloud = {"status":"completed","output":[{"type":"message","role":"assistant",
                 "status":"completed","content":[{"type":"output_text","text":reply}]}]}
        local = {"done":True,"done_reason":"stop","message":{"role":"assistant","content":reply}}
        with patch("character_generation_openai._fetch_with_deadline",
                   return_value=json.dumps(cloud).encode()) as send:
            self.assertEqual(suggest(request, OpenAIProvider("test-key","model")), "Freunde im Clan.")
            self.assertEqual(send.call_count, 1)
            req = send.call_args.args[0]
            self.assertEqual(json.loads(req.data)["input"], request.input_json)
        with patch("character_generation_ollama._fetch_with_deadline",
                   return_value=json.dumps(local).encode()) as send:
            self.assertEqual(suggest(request, OllamaProvider("model")), "Freunde im Clan.")
            self.assertEqual(send.call_count,1)
            self.assertTrue(send.call_args.kwargs["local"])
            self.assertEqual(json.loads(send.call_args.args[0].data)["messages"][1]["content"],
                             request.input_json)

    def test_invalid_reply_no_retry(self):
        request = build_request(self.main, self.contact, ("race",))
        fake = Mock(return_value='{"relationship":""}')
        with self.assertRaises(GenerationError):
            suggest(request, fake)
        fake.assert_called_once_with(request)

    def test_existing_generation_contract_unchanged(self):
        target = Target("deDE","HELLO","gruppe")
        request = generation_request(Catalog("RPChatMod",(target,)), (target,), self.main, ("race",), 1)
        self.assertEqual(request_contract(request)[1], "rp_drafts")


if __name__ == "__main__":
    unittest.main()
