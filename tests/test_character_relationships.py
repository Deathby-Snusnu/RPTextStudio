"""Profile-context minimization and opt-in relationship request planning."""
from dataclasses import replace
import json
import unittest

from character_collection import build_job, selectable, run_job
from character_generation import build_request
from character_generation_openai import OpenAIProvider
from character_profiles import CharacterProfile
from character_relationships import (
    MAX_RELATED, RelatedCharacter, make_related, related_payload,
)
from character_revision import build_revision_request
from character_translation import build_translation_request
from test_character_collection import Fixture, ADDON, SOURCE, fake_response


class RelationshipTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.contact = CharacterProfile("Mira Eisen", race="Zwerg", personality="Besonnen",
                                        lore="PRIVATE_BACKSTORY", music="PRIVATE_MUSIC",
                                        relationships="PRIVATE_RELATIONS", avoid="PRIVATE_AVOID")
        self.related = make_related(self.contact, "Schwester; vertraut ihr", ("race", "personality"))
        self.expected = [{"name":"Mira Eisen", "relationship_to_main_character":"Schwester; vertraut ihr",
                          "profile":{"race":"Zwerg", "personality":"Besonnen"}}]

    def test_only_selected_fields_and_no_identifying_metadata(self):
        self.assertEqual(related_payload((self.related,)),self.expected)
        request = build_request(self.catalog,self.catalog.targets[:1],self.profile,("race",),2,
                                related=(self.related,))
        data = json.loads(request.input_json)
        self.assertEqual(data["related_characters"],self.expected)
        self.assertEqual(data["profile"],{"race":"Zwerg"})
        for secret in ("PRIVATE_", "SECRET_", "Nicht freigegebene Lore", "Privater Name", str(self.root)):
            self.assertNotIn(secret,request.input_json)
        payload = OpenAIProvider("fake-key").payload(request)
        self.assertIn("never assume the contact is nearby",payload["instructions"])
        self.assertIn("Never replace a target placeholder",payload["instructions"])
        self.assertNotIn("fake-key",json.dumps(payload))
        self.assertEqual(self.path.read_bytes(),SOURCE)

    def test_empty_selection_keeps_previous_payload_shape(self):
        request = build_request(self.catalog,self.catalog.targets[:1],self.profile,("race",),2)
        self.assertNotIn("related_characters",json.loads(request.input_json))

    def test_name_and_relationship_alone_are_sufficient(self):
        contact=make_related(self.contact,"Gildenmitglied")
        self.assertEqual(related_payload([contact])[0]["profile"],{})

    def test_invalid_or_duplicate_names_and_fields(self):
        for choices in (
            (self.related,self.related),
            (self.related,replace(self.related,name="  MIRA  EISEN ")),
            (replace(self.related,name=self.profile.name),),
            (replace(self.related,relationship=""),),
            (replace(self.related,relationship="x"*601),),
            (replace(self.related,relationship="a\u202eb"),),
            (replace(self.related,fields=(("account","PRIVATE"),)),),
            (replace(self.related,fields=(("race",""),)),),
            (replace(self.related,fields=(("race","Zwerg"),("race","Gnom"))),),
        ):
            with self.subTest(choices=choices),self.assertRaises(ValueError):
                related_payload(choices,subject_name=self.profile.name)
        with self.assertRaises(ValueError):
            make_related(self.contact,"Kontakt",("relationships",))
        with self.assertRaises(ValueError):
            make_related(self.contact,"Kontakt",("race","race"))
        with self.assertRaises(ValueError):
            make_related(self.contact,None)

    def test_limits_count_and_utf8_bytes(self):
        with self.assertRaises(ValueError):
            related_payload(tuple(RelatedCharacter(str(i),"Freunde") for i in range(MAX_RELATED+1)))
        large=tuple(RelatedCharacter(str(i),"Freunde",(("lore","ä"*8000),)) for i in range(2))
        with self.assertRaisesRegex(ValueError,"zu groß"):
            related_payload(large)

    def test_revision_and_translation_context_no_profile(self):
        pool=next(p for p in self.collection.pools if p.key=="HELLO" and p.context=="ziel")
        rev=build_revision_request(ADDON,pool,(1,),None,related=(self.related,),subject_name=self.character.name)
        data=json.loads(rev.input_json)
        self.assertEqual(data["related_characters"],self.expected)
        self.assertEqual(data["originals"],[{"index":2,"text":pool.entries[1]}])
        self.assertNotIn("profile",data)
        self.assertNotIn(self.character.name,rev.input_json)
        choice=selectable(self.collection,self.catalog,"translate")[0]
        req=build_translation_request(ADDON,choice,(0,),None,related=(self.related,),subject_name=self.character.name)
        data=json.loads(req.input_json)
        self.assertEqual(data["related_characters"],self.expected)
        self.assertNotIn("style",data)
        self.assertNotIn("profile",data)
        self.assertNotIn(self.character.name,req.input_json)
        self.assertIn("context must not introduce new encounters",req.preview())

    def test_profileless_requests_reject_self_and_missing_subject_name(self):
        pool=next(p for p in self.collection.pools if p.key=="HELLO" and p.context=="ziel")
        choice=selectable(self.collection,self.catalog,"translate")[0]
        builders=(
            lambda **kwargs: build_revision_request(ADDON,pool,(0,),None,**kwargs),
            lambda **kwargs: build_translation_request(ADDON,choice,(0,),None,**kwargs),
        )
        for build in builders:
            for name in (None, "", "   ", 42):
                with self.subTest(name=name),self.assertRaises(ValueError):
                    build(related=(self.related,),subject_name=name)
            with self.assertRaises(ValueError):
                build(related=(replace(self.related,name="  ALDA  "),),subject_name=self.character.name)
            self.assertNotIn("related_characters",json.loads(build().input_json))

    def test_profileless_collection_modes_exclude_main_character(self):
        for mode in ("revise","translate"):
            selected=selectable(self.collection,self.catalog,mode)[:1]
            with self.subTest(mode=mode):
                with self.assertRaises(ValueError):
                    build_job(self.collection,self.catalog,mode,selected,None,(),related=(
                        replace(self.related,name="  ALDA  "),))
                job=build_job(self.collection,self.catalog,mode,selected,None,(),related=(self.related,))
                self.assertEqual(json.loads(job.requests[0].input_json)["related_characters"],self.expected)
                self.assertNotIn(self.character.name,job.requests[0].input_json)

    def test_all_collection_modes_freeze_only_selected_context(self):
        for mode in ("missing","append","replace","revise","translate"):
            with self.subTest(mode=mode):
                selected=selectable(self.collection,self.catalog,mode)[:17]
                context=[self.related]
                job=build_job(self.collection,self.catalog,mode,selected,self.profile,("race",),2,
                              related=context)
                context.clear()
                self.assertTrue(job.requests)
                for req in job.requests:
                    self.assertEqual(json.loads(req.input_json)["related_characters"],self.expected)
                    self.assertNotIn("PRIVATE_",req.input_json)
                result=run_job(job,fake_response)
                self.assertEqual(result.status,"completed")
        self.assertEqual(self.path.read_bytes(),SOURCE)


if __name__=="__main__":
    unittest.main()
