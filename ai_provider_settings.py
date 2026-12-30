"""User-wide non-secret defaults; secret storage is separate (ai_credentials)."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
import re
from pathlib import Path
import tempfile
import urllib.request
from urllib.parse import quote

from ai_credentials import validate_key
from ai_costs import tracked_fetch
from character_generation import GenerationError, unique_pairs
from character_generation_ollama import DEFAULT_PORT, DEFAULT_TIMEOUT, OllamaProvider
from character_generation_openai import (DEFAULT_MODEL, MAX_RESPONSE_BYTES, OpenAIProvider,
                                         _fetch_with_deadline, extract_openai_text)
from wow_installations import settings_path

SCHEMA = 1
MAX_BYTES = 4096


class SettingsError(ValueError):
    pass


@dataclass(frozen=True)
class ProviderPreferences:
    provider: str = "openai"
    openai_model: str = DEFAULT_MODEL
    ollama_model: str = ""
    ollama_port: int = DEFAULT_PORT
    ollama_timeout: int = DEFAULT_TIMEOUT


def validate_preferences(p: ProviderPreferences, *, secret="") -> ProviderPreferences:
    if p.provider not in ("openai", "ollama"):
        raise SettingsError("Unbekannter KI-Anbieter.")
    if type(p.openai_model) is not str or type(p.ollama_model) is not str:
        raise SettingsError("Modellkennung ungültig.")
    models = (p.openai_model.strip(), p.ollama_model.strip())
    # Guard accidental pasting of known or typical API credentials into
    # non-secret model inputs, including the inactive provider.
    for model in models:
        if model.lower().startswith(("sk-", "sk_", "bearer ")) or (secret and (model == secret or (len(secret) >= 8 and secret in model))):
            raise SettingsError("API-Key gehört nur in das geschützte Schlüsselfeld.")
    try:
        OpenAIProvider("validation-only", models[0])
        if models[1] or p.provider == "ollama":
            OllamaProvider(models[1], p.ollama_port, p.ollama_timeout)
    except GenerationError as exc:
        raise SettingsError(str(exc)) from None
    if (type(p.ollama_port) is not int or not 1 <= p.ollama_port <= 65535
            or type(p.ollama_timeout) is not int or not 10 <= p.ollama_timeout <= 600):
        raise SettingsError("Ungültiger lokaler Port oder ungültiges Zeitlimit.")
    return ProviderPreferences(p.provider, *models, p.ollama_port, p.ollama_timeout)


def preferences_path():
    return settings_path().with_name("ai_preferences.json")


def read_preferences(path=None) -> ProviderPreferences:
    path = preferences_path() if path is None else Path(path)
    try:
        with path.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return ProviderPreferences()
    except OSError:
        raise SettingsError("KI-Vorgaben konnten nicht gelesen werden.") from None
    try:
        if len(raw) > MAX_BYTES:
            raise ValueError()
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        if (type(data) is not dict or set(data) != {"schema", *asdict(ProviderPreferences())}
                or type(data["schema"]) is not int or data["schema"] != SCHEMA):
            raise ValueError()
        return validate_preferences(ProviderPreferences(**{k: v for k, v in data.items() if k != "schema"}))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise SettingsError("KI-Vorgaben sind ungültig; Standardwerte werden angezeigt.") from None


def preferences(path=None):
    try:
        return read_preferences(path)
    except SettingsError:
        return ProviderPreferences()


def save_preferences(p: ProviderPreferences, path=None, *, secret=""):
    p = validate_preferences(p, secret=secret)
    path = preferences_path() if path is None else Path(path)
    temp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            json.dump({"schema": SCHEMA, **asdict(p)}, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        temp = None
    except OSError:
        raise SettingsError("KI-Vorgaben konnten nicht gespeichert werden.") from None
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def test_openai_access(key: str, model: str):
    """Explicit model metadata check only: no prompt, character or generation."""
    key = validate_key(key)
    p = validate_preferences(ProviderPreferences(openai_model=model), secret=key)
    if not p.openai_model[0].isalnum():
        raise SettingsError("Ungültige Modellkennung.")
    req = urllib.request.Request(
        "https://api.openai.com/v1/models/" + quote(p.openai_model, safe=""),
        headers={"Authorization": "Bearer " + key}, method="GET",
    )
    raw = _fetch_with_deadline(req, 15)
    try:
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError()
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        if type(data) is not dict or data.get("object") != "model" or data.get("id") != p.openai_model:
            raise ValueError()
    except (ValueError, UnicodeError, RecursionError):
        raise SettingsError("OpenAI-Modellantwort ist ungültig.") from None


def generation_test_payload(model):
    return {
        "model": model.strip(),
        "instructions": "Return exactly the JSON object with the boolean property ok set to true.",
        "input": "Synthetic RPTextStudio connection test; no user data.",
        "store": False,
        "max_output_tokens": 1024,
        "text": {"format": {"type": "json_schema", "name": "connection_test", "strict": True,
                            "schema": {"type": "object", "properties": {"ok": {"type": "boolean"}},
                                       "required": ["ok"], "additionalProperties": False}}},
    }


def test_openai_generation(key: str, model: str, *, usage=None):
    """One explicit, potentially billable structured-output smoke test; no user content."""
    key = validate_key(key)
    p = validate_preferences(ProviderPreferences(openai_model=model), secret=key)
    provider = OpenAIProvider(key, p.openai_model)
    payload = generation_test_payload(provider.model)
    req = urllib.request.Request(
        provider.endpoint, data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST",
    )
    text = extract_openai_text(tracked_fetch(usage, _fetch_with_deadline, req, provider.timeout))
    try:
        data = json.loads(text, object_pairs_hook=unique_pairs)
        if type(data) is not dict or set(data) != {"ok"} or data["ok"] is not True:
            raise ValueError()
    except (ValueError, RecursionError):
        raise SettingsError("OpenAI-Testantwort entspricht nicht dem geforderten JSON-Schema.") from None


# The list endpoint gives metadata, not Responses/JSON-schema capability.
RECOMMENDED_TEXT_MODEL = "gpt-6-luna"
TEXT_MODEL = re.compile(
    r"(?:gpt-4o(?:-mini)?|gpt-4\.1(?:-mini|-nano)?|gpt-5(?:\.\d+)?(?:-mini|-nano|-pro)?"
    r"|gpt-6(?:\.\d+)?(?:-astra|-sol|-terra|-luna)?)(?:-\d{4}-\d{2}-\d{2})?"
)


@dataclass(frozen=True)
class ModelCatalog:
    ids: tuple[str, ...]
    suggested: tuple[str, ...]
    complete: bool


def list_openai_models(key: str) -> ModelCatalog:
    """Explicit metadata request with the current key; never generate text."""
    key = validate_key(key)
    req = urllib.request.Request(
        "https://api.openai.com/v1/models",
        headers={"Authorization": "Bearer " + key}, method="GET",
    )
    raw = _fetch_with_deadline(req, 15)
    try:
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError()
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        if (type(data) is not dict or data.get("object") != "list"
                or type(data.get("data")) is not list or len(data["data"]) > 4096
                or type(data.get("has_more", False)) is not bool):
            raise ValueError()
        ids = set()
        for item in data["data"]:
            if type(item) is not dict or item.get("object") != "model" or type(item.get("id")) is not str:
                raise ValueError()
            model = item["id"]
            if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,119}", model)
                    or model.lower().startswith(("sk-", "sk_"))
                    or model == key or (len(key) >= 8 and key in model)):
                continue
            ids.add(model)
        suggested = sorted((m for m in ids if TEXT_MODEL.fullmatch(m)),
                           key=lambda m: (m != RECOMMENDED_TEXT_MODEL, m))
        return ModelCatalog(tuple(sorted(ids)), tuple(suggested), not data.get("has_more", False))
    except (ValueError, UnicodeError, RecursionError):
        raise SettingsError("OpenAI-Modellliste ist ungültig.") from None
