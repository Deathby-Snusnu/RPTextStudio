"""Local provider contract, no implicit cloud, HTTP safety, cancellation and validation."""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import multiprocessing
import os
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch, Mock
import urllib.request

from character_collection import build_job, run_job, selectable
from character_generation import GenerationError, generate
from character_generation_openai import OpenAIProvider, MAX_RESPONSE_BYTES, _fetch
from character_generation_ollama import OllamaProvider
from test_character_collection import Fixture, fake_response


def reply(request):
    return {"model":"test-local:7b","done":True,"done_reason":"stop",
            "message":{"role":"assistant","content":fake_response(request)}}


class OllamaTests(Fixture, unittest.TestCase):
    def server(self, handler):
        server=ThreadingHTTPServer(("127.0.0.1",0),handler)
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def request(self):
        return self.job(count=1).requests[0]

    def test_same_schema_for_generation_revision_translation(self):
        local=OllamaProvider("test-local:7b")
        for mode in ("missing","append","replace","revise","translate"):
            with self.subTest(mode=mode):
                job=build_job(self.collection,self.catalog,mode,
                              selectable(self.collection,self.catalog,mode)[:2],
                              self.profile,("race",),2)
                for req in job.requests:
                    remote=OpenAIProvider("private-key").payload(req)
                    body=local.payload(req)
                    self.assertEqual(body["format"],remote["text"]["format"]["schema"])
                    self.assertEqual(body["messages"][0]["content"],remote["instructions"])
                    self.assertEqual(body["messages"][1]["content"],req.input_json)
                    self.assertEqual(body["options"]["num_predict"],remote["max_output_tokens"])
                    self.assertFalse(body["stream"])
                    self.assertNotIn("private-key",json.dumps(body))
                    self.assertFalse(set(body)&{"input","store","tools","Authorization"})

    def test_all_modes_use_existing_strict_result_validation(self):
        local=OllamaProvider("test-local:7b")
        for mode in ("missing","append","replace","revise","translate"):
            job=build_job(self.collection,self.catalog,mode,
                          selectable(self.collection,self.catalog,mode)[:2],
                          self.profile,("race",),2)
            responses=[json.dumps(reply(req)).encode() for req in job.requests]
            with patch("character_generation_ollama._fetch_with_deadline",side_effect=responses) as fetch:
                result=run_job(job,local)
            self.assertEqual(result.status,"completed")
            self.assertEqual(fetch.call_count,len(responses))
        req=self.request()
        data=reply(req)
        data["message"]["content"]='{"pools":[]}'
        with patch("character_generation_ollama._fetch_with_deadline",return_value=json.dumps(data).encode()):
            with self.assertRaises(GenerationError):
                generate(req,local)

    def test_response_fail_closed(self):
        req=self.request()
        local=OllamaProvider("test-local")
        good=reply(req)
        for bad in (
            dict(good,done=False), dict(good,done_reason="length"),
            dict(good,done_reason=None), dict(good,error="private"),
            dict(good,message={"role":"user","content":"{}"}),
            dict(good,message={"role":"assistant","content":""}),
            dict(good,message={"role":"assistant","content":"{}","tool_calls":[{}]}),
            dict(good,message={"role":"assistant","content":"{}","images":["x"]}),
            {"message":{"role":"assistant","content":"{}"}},
        ):
            with self.subTest(bad=bad),patch("character_generation_ollama._fetch_with_deadline",
                    return_value=json.dumps(bad).encode()),self.assertRaises(GenerationError):
                local(req)
        for raw in (b"{}",b"not-json",b'{"done":true,"done":false}',b"x"*(MAX_RESPONSE_BYTES+1)):
            with patch("character_generation_ollama._fetch_with_deadline",return_value=raw),self.assertRaises(GenerationError):
                local(req)

    def test_invalid_cloud_names_and_nonlocal_urls_blocked(self):
        for model in ("","https://example.com/model","qwen:cloud","gpt-oss:120b-cloud",
                      "cloud/model","model\nother","a/b/c"):
            with self.subTest(model=model),self.assertRaises(GenerationError):
                OllamaProvider(model)
        for port in (0,-1,65536,True,"11434"):
            with self.assertRaises(GenerationError):
                OllamaProvider("local",port=port)
        for url in ("http://example.com:11434/api/chat","http://localhost:11434/api/chat",
                    "https://127.0.0.1:11434/api/chat","http://127.0.0.1:11434/other",
                    "http://127.0.0.1:11434/api/chat?other=1",
                    "http://user@127.0.0.1:11434/api/chat",
                    "http://127.0.0.1:99999/api/chat"):
            with patch("character_generation_openai.urllib.request.build_opener") as opener:
                with self.assertRaises(GenerationError):
                    _fetch(urllib.request.Request(url),1,local=True)
                opener.assert_not_called()

    def test_actual_loopback_http_ignores_proxy_and_never_sends_key(self):
        req=self.request()
        received=[]
        body=json.dumps(reply(req)).encode()
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                raw=self.rfile.read(int(self.headers["Content-Length"]))
                received.append((self.path,dict(self.headers),json.loads(raw)))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
            def log_message(self,*_): pass
        server=self.server(Handler)
        class Proxy(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(("PROXY",{},{}))
                self.send_error(500)
            def log_message(self,*_): pass
        proxy=self.server(Proxy)
        provider=OllamaProvider("test-local:7b",port=server.server_port,timeout=10)
        before={p.pid for p in multiprocessing.active_children()}
        with patch.dict(os.environ,{"http_proxy":f"http://127.0.0.1:{proxy.server_port}",
                                    "HTTP_PROXY":f"http://127.0.0.1:{proxy.server_port}",
                                    "no_proxy":"","NO_PROXY":"","OPENAI_API_KEY":"private-key"}):
            result=generate(req,provider)
        self.assertEqual(len(result),1)
        self.assertEqual(len(received),1)
        path,headers,payload=received[0]
        self.assertEqual(path,"/api/chat")
        self.assertNotIn("authorization",{k.casefold() for k in headers})
        self.assertEqual(payload,provider.payload(req))
        self.assertEqual({p.pid for p in multiprocessing.active_children()}-before,set())

    def test_redirect_is_not_followed_and_never_falls_back_to_openai(self):
        seen=[]
        class Redirect(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.send_response(302)
                self.send_header("Location",f"http://127.0.0.1:{self.server.server_port}/leak")
                self.end_headers()
            def do_GET(self):
                seen.append(self.path)
                self.send_error(500)
            def log_message(self,*_): pass
        server=self.server(Redirect)
        with patch.object(OpenAIProvider,"__call__") as cloud:
            with self.assertRaisesRegex(GenerationError,"Ollama API HTTP 302"):
                OllamaProvider("local",port=server.server_port,timeout=10)(self.request())
            cloud.assert_not_called()
        self.assertEqual(seen,["/api/chat"])

    def test_actual_local_cancel_prevents_remaining_requests_and_reaps_worker(self):
        started=Event()
        calls=[]
        class Slow(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append(self.path)
                started.set()
                try:
                    self.send_response(200)
                    self.end_headers()
                    for _ in range(50):
                        self.wfile.write(b"x")
                        self.wfile.flush()
                        time.sleep(.1)
                except (BrokenPipeError,ConnectionResetError):
                    pass
            def log_message(self,*_): pass
        server=self.server(Slow)
        cancelled=Event()
        def cancel():
            started.wait(8)
            cancelled.set()
        Thread(target=cancel,daemon=True).start()
        provider=OllamaProvider("local",port=server.server_port,timeout=10,cancelled=cancelled.is_set)
        before={p.pid for p in multiprocessing.active_children()}
        job=self.job(count=17)
        result=run_job(job,provider,cancelled=cancelled.is_set)
        self.assertTrue(started.is_set())
        self.assertEqual((result.status,result.completed),("cancelled",0))
        self.assertEqual(calls,["/api/chat"])
        self.assertEqual({p.pid for p in multiprocessing.active_children()}-before,set())


if __name__=="__main__":
    unittest.main()
