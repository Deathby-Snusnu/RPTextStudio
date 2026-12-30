"""Opt-in OpenAI Responses adapter; no dependency, persistence or retries."""
from __future__ import annotations

from dataclasses import dataclass, field
import http.client
import json
import ssl
import multiprocessing
import re
import time
from typing import Callable
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from ai_costs import UsageTracker, tracked_fetch
from character_generation import GenerationError, INSTRUCTIONS, Request, unique_pairs
from character_relationship_suggestion import (
    RelationshipRequest, INSTRUCTIONS as RELATIONSHIP_SUGGESTION_INSTRUCTIONS,
    SCHEMA as RELATIONSHIP_SUGGESTION_SCHEMA,
)
from character_revision import RevisionRequest, INSTRUCTIONS as REVISION_INSTRUCTIONS
from character_quality import QualityRequest, INSTRUCTIONS as QUALITY_INSTRUCTIONS, SCHEMA as QUALITY_SCHEMA
from character_translation import TranslationRequest, INSTRUCTIONS as TRANSLATION_INSTRUCTIONS

ENDPOINT = "https://api.openai.com/v1/responses"
MAX_RESPONSE_BYTES = 512 * 1024
MAX_ERROR_BYTES = 16 * 1024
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


# Only exact, known error identifiers influence our fixed messages. Never
# render server messages, URLs, response headers, exception strings or prompts.
_QUOTA_CODES = frozenset({
    "insufficient_quota", "credit_balance_exhausted", "billing_hard_limit_reached",
    "organization_spend_limit_exceeded", "project_spend_limit_exceeded",
    "api_key_spend_limit_exceeded", "organization_usage_limit_exceeded",
})
_MODEL_CODES = frozenset({"model_not_found", "unsupported_model", "model_not_supported"})
_RATE_CODES = frozenset({"rate_limit_exceeded", "rate_limit_error", "slow_down"})
_PARAMETER_CODES = frozenset({"unsupported_parameter", "unsupported_value", "invalid_parameter", "invalid_json_schema"})


def _error_identifiers(error):
    if type(error) is not dict:
        return frozenset()
    return frozenset(error[name] for name in ("code", "type") if type(error.get(name)) is str)


def _read_error_identifiers(exc):
    try:
        # HTTPError may have no body, invalid JSON or a large/slow response.
        raw = exc.read(MAX_ERROR_BYTES + 1)
        if len(raw) > MAX_ERROR_BYTES:
            return frozenset()
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        return _error_identifiers(data.get("error")) if type(data) is dict else frozenset()
    except (OSError, http.client.HTTPException, ValueError, UnicodeError, RecursionError, AttributeError, TypeError):
        return frozenset()


def _openai_http_hint(status, identifiers):
    if 300 <= status <= 399:
        return "Unerwartete Weiterleitung blockiert. Zugangsdaten wurden nicht weitergeleitet."
    if status == 401:
        return "Authentifizierung fehlgeschlagen. API-Key, Projekt und Zugriffsregeln prüfen."
    if status == 403:
        return "Zugriff verweigert. Berechtigungen für Projekt, Modell oder API-Endpunkt prüfen."
    if status == 404 or (status == 400 and identifiers & _MODEL_CODES):
        return "Modell oder API-Ressource nicht gefunden bzw. nicht freigegeben. Modellkennung und Zugang prüfen."
    if status in (400, 402, 429) and (status == 402 or identifiers & _QUOTA_CODES):
        if "credit_balance_exhausted" in identifiers:
            return "API-Guthaben erschöpft. Abrechnung des verwendeten Projekts prüfen."
        if "project_spend_limit_exceeded" in identifiers:
            return "Ausgabenlimit des API-Projekts erreicht. Projektlimits prüfen."
        if "api_key_spend_limit_exceeded" in identifiers:
            return "Ausgabenlimit des API-Keys erreicht. Key-Limit im API-Projekt prüfen."
        if "organization_spend_limit_exceeded" in identifiers:
            return "Ausgabenlimit der Organisation erreicht. Abrechnung und Organisationslimit prüfen."
        if "organization_usage_limit_exceeded" in identifiers:
            return "Nutzungskontingent der Organisation erreicht. Organisationslimits prüfen."
        return "API-Guthaben, Kontingent oder Ausgabenlimit erreicht. Abrechnung und Projektlimits prüfen."
    if status == 429:
        if identifiers & _RATE_CODES:
            return "Anfragelimit erreicht (Rate-Limit). Kurz warten und Anfragen reduzieren."
        return "Anfragelimit oder Kontingent erreicht. Limits und Abrechnung prüfen."
    if status in (400, 422):
        if "context_length_exceeded" in identifiers:
            return "Eingabe überschreitet das Kontextlimit. Textsammlung oder Anfrage verkleinern."
        if identifiers & _PARAMETER_CODES:
            return "Modell unterstützt einen Anfrageparameter oder das geforderte Antwortformat nicht. Modellwahl prüfen."
        return "Anfrage abgelehnt. Modell und unterstützte Eingabe-/Antwortparameter prüfen."
    if status in (408, 504):
        return "Zeitlimit beim API-Dienst überschritten. Verbindung prüfen."
    if status == 409:
        return "Anfragekonflikt beim API-Dienst. Später erneut manuell versuchen."
    if 500 <= status <= 599:
        return "OpenAI-Dienst vorübergehend gestört oder ausgelastet. Später erneut manuell versuchen."
    return "Anfrage fehlgeschlagen. API-Zugang und Dienststatus prüfen."


def _http_error_message(exc, *, local):
    status = exc.code if type(exc.code) is int and 100 <= exc.code <= 599 else 0
    try:
        if local:
            if 300 <= status <= 399:
                hint = "Weiterleitung blockiert; nur direkter lokaler Dienst erlaubt."
            elif status == 404:
                hint = "Lokales Modell oder API-Endpunkt nicht gefunden. Installation und Dienst prüfen."
            elif status in (408, 504):
                hint = "Zeitlimit beim lokalen Dienst überschritten."
            elif status == 429 or 500 <= status <= 599:
                hint = "Lokaler Dienst ausgelastet oder gestört. Modell und Ressourcen prüfen."
            else:
                hint = "Lokalen Dienst und installiertes Modell prüfen."
            label = "Ollama"
        else:
            identifiers = _read_error_identifiers(exc) if status in (400, 402, 429, 422) else frozenset()
            hint = _openai_http_hint(status, identifiers)
            label = "OpenAI"
        return f"{label} API HTTP {status}. {hint} Keine automatische Wiederholung."
    finally:
        try:
            exc.close()
        except (OSError, ValueError, AttributeError):
            pass


def _network_error(label, exc):
    reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    if isinstance(reason, TimeoutError):
        hint = "Zeitlimit überschritten."
    elif isinstance(reason, ssl.SSLError):
        hint = "Sichere TLS-Verbindung fehlgeschlagen. Zertifikate und Verbindung prüfen."
    else:
        hint = "API nicht erreichbar oder Verbindung unterbrochen. Dienst und Netzwerk prüfen."
    return f"{label}: {hint} Keine automatische Wiederholung."


def _fetch(req, timeout, *, local=False):
    label = "Ollama" if local else "OpenAI"
    handlers = [_NoRedirect()]
    if local:
        # Never route a local lore request through a proxy, follow a redirect
        # or connect to anything except the selected numeric loopback port.
        try:
            url = urlsplit(req.full_url)
            valid = (url.scheme == "http" and url.hostname == "127.0.0.1" and bool(url.port)
                     and url.username is None and url.password is None
                     and (url.path == "/api/chat" or
                          (url.path == "/api/tags" and req.get_method() == "GET"
                           and req.data is None))
                     and not url.query and not url.fragment)
        except ValueError:
            valid = False
        if not valid:
            raise GenerationError("Ungültiges lokales Ollama-Ziel.")
        handlers.insert(0, urllib.request.ProxyHandler({}))
    try:
        with urllib.request.build_opener(*handlers).open(req, timeout=timeout) as response:
            return response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise GenerationError(_http_error_message(exc, local=local)) from None
    except (OSError, urllib.error.URLError, http.client.HTTPException, ValueError) as exc:
        raise GenerationError(_network_error(label, exc)) from None


def _fetch_child(req, timeout, sender, start_receiver, local=False):
    try:
        try:
            start_receiver.recv()
        except EOFError:
            return
        try:
            sender.send((True, _fetch(req, timeout, local=local)))
        except GenerationError as exc:
            sender.send((False, str(exc)))
    finally:
        start_receiver.close()
        sender.close()


def _fetch_with_deadline(req, timeout, cancelled=None, *, local=False):
    label = "Ollama" if local else "OpenAI"
    deadline = time.monotonic() + timeout
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    start_receiver, start_sender = context.Pipe(duplex=False)
    process = context.Process(target=_fetch_child, args=(req, timeout, sender, start_receiver, local), daemon=True)
    started = False
    try:
        if cancelled is not None and cancelled():
            raise GenerationError(f"{label}-Anfrage abgebrochen.")
        process.start()
        started = True
        sender.close()
        start_receiver.close()
        if cancelled is not None and cancelled():
            raise GenerationError(f"{label}-Anfrage abgebrochen.")
        if time.monotonic() >= deadline:
            raise GenerationError(f"{label}-Anfrage hat das Zeitlimit überschritten.")
        # The child cannot send until the parent makes this start decision.
        start_sender.send(True)
        start_sender.close()
        while True:
            if cancelled is not None and cancelled():
                raise GenerationError(f"{label}-Anfrage abgebrochen.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise GenerationError(f"{label}-Anfrage hat das Zeitlimit überschritten.")
            if receiver.poll(min(remaining, 0.1) if cancelled is not None else remaining):
                break
        success, result = receiver.recv()
        if cancelled is not None and cancelled():
            raise GenerationError(f"{label}-Anfrage abgebrochen.")
        if time.monotonic() >= deadline:
            raise GenerationError(f"{label}-Anfrage hat das Zeitlimit überschritten.")
        if not success:
            raise GenerationError(result)
        return result
    except (OSError, EOFError, RuntimeError):
        raise GenerationError(f"{label} API nicht erreichbar oder Anfrage fehlgeschlagen.") from None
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


def request_contract(request):
    if isinstance(request, QualityRequest):
        return QUALITY_INSTRUCTIONS, "rp_quality", QUALITY_SCHEMA, 3000
    if isinstance(request, RelationshipRequest):
        return (RELATIONSHIP_SUGGESTION_INSTRUCTIONS, "rp_relationship",
                RELATIONSHIP_SUGGESTION_SCHEMA, 3000)
    translation = isinstance(request, TranslationRequest)
    revision = isinstance(request, RevisionRequest)
    entries = len(request.rows) if revision else len(request.targets) * request.variants
    instructions = TRANSLATION_INSTRUCTIONS if translation else (REVISION_INSTRUCTIONS if revision else INSTRUCTIONS)
    name = "rp_translations" if translation else ("rp_revisions" if revision else "rp_drafts")
    return instructions, name, REVISION_SCHEMA if revision else SCHEMA, min(16000, 3000 + entries * 160)


@dataclass(frozen=True)
class OpenAIProvider:
    api_key: str = field(repr=False)
    model: str = DEFAULT_MODEL
    timeout: int = 60
    cancelled: Callable[[], bool] | None = field(default=None, repr=False, compare=False)
    usage: UsageTracker | None = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if not re.fullmatch(r"[!-~]{1,512}", self.api_key.strip()):
            raise GenerationError("Bitte einen gültigen OpenAI API-Key eingeben.")
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,120}", self.model.strip()):
            raise GenerationError("Bitte eine gültige Modellkennung eingeben.")
        if type(self.timeout) is not int or not 1 <= self.timeout <= 120:
            raise GenerationError("Ungültiges Anfrage-Zeitlimit.")

    @property
    def endpoint(self):
        return ENDPOINT

    def payload(self, request: Request | RevisionRequest | RelationshipRequest | QualityRequest):
        instructions, name, schema, tokens = request_contract(request)
        return {
            "model": self.model.strip(), "instructions": instructions,
            "input": request.input_json, "store": False,
            "max_output_tokens": tokens,
            "text": {"format": {"type": "json_schema", "name": name,
                                "strict": True, "schema": schema}},
        }

    def __call__(self, request: Request | RevisionRequest | RelationshipRequest | QualityRequest) -> str:
        req = urllib.request.Request(
            ENDPOINT, data=json.dumps(self.payload(request), ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.api_key.strip(), "Content-Type": "application/json"},
            method="POST",
        )
        raw = (tracked_fetch(self.usage, _fetch_with_deadline, req, self.timeout) if self.cancelled is None
               else tracked_fetch(self.usage, _fetch_with_deadline, req, self.timeout, self.cancelled))
        return extract_openai_text(raw)


def extract_openai_text(raw: bytes) -> str:
    """Accept only a complete, unambiguous assistant message from Responses."""
    if len(raw) > MAX_RESPONSE_BYTES:
        raise GenerationError("OpenAI-Antwort überschreitet das Größenlimit.")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
    except (ValueError, UnicodeError, RecursionError):
        raise GenerationError("OpenAI-Antwort ist nicht lesbar.") from None
    if type(data) is not dict:
        raise GenerationError("Unerwartete OpenAI-Antwortstruktur.")
    status = data.get("status")
    if status == "incomplete":
        details = data.get("incomplete_details")
        reason = details.get("reason") if type(details) is dict else None
        if reason == "max_output_tokens":
            hint = "Ausgabelimit erreicht. Weniger Texte pro Anfrage auswählen."
        elif reason == "content_filter":
            hint = "Antwort durch Inhaltsfilter unvollständig."
        elif reason == "reasoning_deadline_exceeded":
            hint = "Modell-Zeitlimit erreicht."
        else:
            hint = "Antwort unvollständig."
        raise GenerationError(f"OpenAI: {hint} Keine automatische Wiederholung.")
    if status == "failed":
        ids = _error_identifiers(data.get("error"))
        if ids & _QUOTA_CODES:
            hint = _openai_http_hint(429, ids)
        elif ids & _RATE_CODES:
            hint = _openai_http_hint(429, ids)
        elif ids & _MODEL_CODES or ids & _PARAMETER_CODES or "context_length_exceeded" in ids:
            hint = _openai_http_hint(400, ids)
        else:
            hint = "Modellverarbeitung fehlgeschlagen."
        raise GenerationError(f"OpenAI: {hint} Keine automatische Wiederholung.")
    if status != "completed" or data.get("error") is not None or type(data.get("output")) is not list:
        raise GenerationError("OpenAI-Antwort nicht vollständig abgeschlossen oder ungültig. Keine automatische Wiederholung.")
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
