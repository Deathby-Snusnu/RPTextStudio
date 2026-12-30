"""Optional local Ollama chat adapter; no remote URLs, proxy, auth or retries."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Callable
import urllib.request

from ai_costs import UsageTracker, tracked_fetch
from character_generation import GenerationError, Request, unique_pairs
from character_relationship_suggestion import RelationshipRequest
from character_revision import RevisionRequest
from character_quality import QualityRequest
from character_generation_openai import MAX_RESPONSE_BYTES, _fetch_with_deadline, request_contract

DEFAULT_PORT = 11434
DEFAULT_TIMEOUT = 300
# A simple local model name or optional namespace, with an explicit optional tag.
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,80})?(?::[A-Za-z0-9_.-]{1,60})?")
_CLOUD_NAME = re.compile(r"(?:^|[-_:/\.])cloud(?:$|[-_:/\.])", re.I)


@dataclass(frozen=True)
class OllamaProvider:
    model: str
    port: int = DEFAULT_PORT
    timeout: int = DEFAULT_TIMEOUT
    cancelled: Callable[[], bool] | None = field(default=None, repr=False, compare=False)
    usage: UsageTracker | None = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if (type(self.model) is not str or len(self.model.strip()) > 120
                or not _MODEL.fullmatch(self.model.strip())
                or _CLOUD_NAME.search(self.model.strip())):
            raise GenerationError("Bitte den Namen eines installierten lokalen Ollama-Modells (kein Cloud-Modell) eingeben.")
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise GenerationError("Ungültiger lokaler Ollama-Port.")
        if type(self.timeout) is not int or not 1 <= self.timeout <= 600:
            raise GenerationError("Ungültiges Ollama-Zeitlimit.")

    @property
    def endpoint(self):
        return f"http://127.0.0.1:{self.port}/api/chat"

    def payload(self, request: Request | RevisionRequest | RelationshipRequest | QualityRequest):
        instructions, _, schema, tokens = request_contract(request)
        return {
            "model": self.model.strip(),
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": request.input_json},
            ],
            "stream": False,
            "format": schema,
            "options": {"temperature": 0.3, "num_predict": tokens},
        }

    def __call__(self, request: Request | RevisionRequest | RelationshipRequest | QualityRequest) -> str:
        req = urllib.request.Request(
            self.endpoint, data=json.dumps(self.payload(request), ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        raw = tracked_fetch(self.usage, _fetch_with_deadline, req, self.timeout, self.cancelled, local=True)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise GenerationError("Ollama-Antwort überschreitet das Größenlimit.")
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        except (ValueError, UnicodeError, RecursionError):
            raise GenerationError("Ollama-Antwort ist nicht lesbar.") from None
        # Stream disabled; a length-limited, partial, errored or tool response
        # is not an accepted draft even if some JSON could be recovered.
        if (type(data) is not dict or data.get("done") is not True
                or data.get("done_reason") != "stop" or "error" in data
                or type(data.get("message")) is not dict):
            raise GenerationError("Ollama-Anfrage unvollständig oder fehlgeschlagen. Keine automatische Wiederholung.")
        message = data["message"]
        if (message.get("role") != "assistant" or type(message.get("content")) is not str
                or not message["content"].strip() or message.get("tool_calls") not in (None, [])
                or message.get("images") not in (None, [])):
            raise GenerationError("Ollama hat keinen eindeutigen Antworttext geliefert.")
        return message["content"]
