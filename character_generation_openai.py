"""Opt-in OpenAI Responses adapter; no dependency, persistence or retries."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import multiprocessing
import re
import time
from typing import Callable
import urllib.error
import urllib.request

from character_generation import GenerationError, INSTRUCTIONS, Request, unique_pairs
from character_revision import RevisionRequest, INSTRUCTIONS as REVISION_INSTRUCTIONS
from character_translation import TranslationRequest, INSTRUCTIONS as TRANSLATION_INSTRUCTIONS

ENDPOINT = "https://api.openai.com/v1/responses"
MAX_RESPONSE_BYTES = 512 * 1024
DEFAULT_MODEL = "gpt-5-mini"

SCHEMA = {
    "type": "object",
    "properties": {"pools": {"type": "array", "items": {
        "type": "object", "properties": {
            "locale": {"type": "string"}, "key": {"type": "string"},
            "context": {"type": "string"},
            "entries": {"type": "array", "items": {"type": "string"}},
        }, "required": ["locale", "key", "context", "entries"], "additionalProperties": False,
    }}},
    "required": ["pools"], "additionalProperties": False,
}


REVISION_SCHEMA = {
    "type": "object",
    "properties": {
        "locale": {"type": "string"}, "key": {"type": "string"},
        "context": {"type": "string"},
        "revisions": {"type": "array", "items": {
            "type": "object",
            "properties": {"index": {"type": "integer"}, "text": {"type": "string"}},
            "required": ["index", "text"], "additionalProperties": False,
        }},
    },
    "required": ["locale", "key", "context", "revisions"], "additionalProperties": False,
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward a bearer token or profile content to another URL.
        return None


def _fetch(req, timeout):
    try:
        with urllib.request.build_opener(_NoRedirect()).open(req, timeout=timeout) as response:
            return response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise GenerationError(f"OpenAI API HTTP {exc.code}. Schlüssel, Modell und Guthaben prüfen.") from None
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        raise GenerationError("OpenAI API nicht erreichbar oder Anfrage fehlgeschlagen.") from None


def _fetch_child(req, timeout, sender, start_receiver):
    try:
        try:
            start_receiver.recv()
        except EOFError:
            return
        try:
            sender.send((True, _fetch(req, timeout)))
        except GenerationError as exc:
            sender.send((False, str(exc)))
    finally:
        start_receiver.close()
        sender.close()


def _fetch_with_deadline(req, timeout, cancelled=None):
    deadline = time.monotonic() + timeout
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    start_receiver, start_sender = context.Pipe(duplex=False)
    process = context.Process(target=_fetch_child, args=(req, timeout, sender, start_receiver), daemon=True)
    started = False
    try:
        if cancelled is not None and cancelled():
            raise GenerationError("OpenAI-Anfrage abgebrochen.")
        process.start()
        started = True
        sender.close()
        start_receiver.close()
        if cancelled is not None and cancelled():
            raise GenerationError("OpenAI-Anfrage abgebrochen.")
        if time.monotonic() >= deadline:
            raise GenerationError("OpenAI-Anfrage hat das Zeitlimit überschritten.")
        # The child cannot send until the parent makes this start decision.
        start_sender.send(True)
        start_sender.close()
        while True:
            if cancelled is not None and cancelled():
                raise GenerationError("OpenAI-Anfrage abgebrochen.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise GenerationError("OpenAI-Anfrage hat das Zeitlimit überschritten.")
            if receiver.poll(min(remaining, 0.1) if cancelled is not None else remaining):
                break
        success, result = receiver.recv()
        if cancelled is not None and cancelled():
            raise GenerationError("OpenAI-Anfrage abgebrochen.")
        if time.monotonic() >= deadline:
            raise GenerationError("OpenAI-Anfrage hat das Zeitlimit überschritten.")
        if not success:
            raise GenerationError(result)
        return result
    except (OSError, EOFError, RuntimeError):
        raise GenerationError("OpenAI API nicht erreichbar oder Anfrage fehlgeschlagen.") from None
    finally:
        sender.close()
        receiver.close()
        start_receiver.close()
        start_sender.close()
        if started:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()


@dataclass(frozen=True)
class OpenAIProvider:
    api_key: str = field(repr=False)
    model: str = DEFAULT_MODEL
    timeout: int = 60
    cancelled: Callable[[], bool] | None = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if not re.fullmatch(r"[!-~]{1,512}", self.api_key.strip()):
            raise GenerationError("Bitte einen gültigen OpenAI API-Key eingeben.")
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,120}", self.model.strip()):
            raise GenerationError("Bitte eine gültige Modellkennung eingeben.")
        if type(self.timeout) is not int or not 1 <= self.timeout <= 120:
            raise GenerationError("Ungültiges Anfrage-Zeitlimit.")

    def payload(self, request: Request | RevisionRequest):
        translation = isinstance(request, TranslationRequest)
        revision = isinstance(request, RevisionRequest)
        entries = len(request.rows) if revision else len(request.targets) * request.variants
        return {
            "model": self.model.strip(), "instructions": TRANSLATION_INSTRUCTIONS if translation else (REVISION_INSTRUCTIONS if revision else INSTRUCTIONS),
            "input": request.input_json, "store": False,
            "max_output_tokens": min(16000, 3000 + entries * 160),
            "text": {"format": {"type": "json_schema", "name": "rp_translations" if translation else ("rp_revisions" if revision else "rp_drafts"),
                                "strict": True, "schema": REVISION_SCHEMA if revision else SCHEMA}},
        }

    def __call__(self, request: Request | RevisionRequest) -> str:
        req = urllib.request.Request(
            ENDPOINT, data=json.dumps(self.payload(request), ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.api_key.strip(), "Content-Type": "application/json"},
            method="POST",
        )
        raw = (_fetch_with_deadline(req, self.timeout) if self.cancelled is None
               else _fetch_with_deadline(req, self.timeout, self.cancelled))
        if len(raw) > MAX_RESPONSE_BYTES:
            raise GenerationError("OpenAI-Antwort überschreitet das Größenlimit.")
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        except (ValueError, UnicodeError, RecursionError):
            raise GenerationError("OpenAI-Antwort ist nicht lesbar.") from None
        if type(data) is not dict or data.get("status") != "completed" or type(data.get("output")) is not list:
            raise GenerationError("OpenAI-Anfrage unvollständig oder fehlgeschlagen. Keine automatische Wiederholung.")
        texts = []
        for item in data["output"]:
            if type(item) is not dict:
                raise GenerationError("Unerwartete OpenAI-Antwortstruktur.")
            if item.get("type") == "reasoning":
                continue
            if (item.get("type") != "message" or item.get("role") != "assistant"
                    or item.get("status") != "completed" or type(item.get("content")) is not list):
                raise GenerationError("Unerwartete oder unvollständige OpenAI-Nachricht.")
            for part in item["content"]:
                if type(part) is not dict:
                    raise GenerationError("Unerwartete OpenAI-Antwortstruktur.")
                if part.get("type") == "refusal":
                    raise GenerationError("Das Modell hat die Anfrage abgelehnt.")
                if part.get("type") != "output_text" or type(part.get("text")) is not str:
                    raise GenerationError("Unerwarteter OpenAI-Antwortinhalt.")
                texts.append(part["text"])
        if len(texts) != 1 or not texts[0].strip():
            raise GenerationError("OpenAI hat keinen eindeutigen Antworttext geliefert.")
        return texts[0]
