"""Offline cost preview and run-scoped usage accounting; never contact a provider."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import tempfile
from threading import Lock

from character_profiles import _profile_lock, _read_optional
from wow_installations import settings_path

MILLION = Decimal(1_000_000)
MAX_RESPONSE = 512 * 1024
MAX_MODELS = 128


class CostError(ValueError):
    pass


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def price(value):
    """Fixed decimal strings; zero is explicit, never substituted for missing data."""
    if type(value) is not str or not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,6})?", value):
        raise CostError("Preis als nichtnegative USD-Zahl mit höchstens sechs Nachkommastellen eingeben.")
    return Decimal(value)


def model_id(value, secret=""):
    if (type(value) is not str or not re.fullmatch(r"[A-Za-z0-9._:-]{1,120}", value)
            or value.lower().startswith(("sk-", "sk_"))
            or (secret and (value == secret or (len(secret) >= 8 and secret in value)))):
        raise CostError("Ungültige Modellkennung; keine API-Schlüssel in Preisangaben.")
    return value


@dataclass(frozen=True)
class Rates:
    input: Decimal
    output: Decimal
    cached: Decimal | None = None

    def cost(self, inputs, outputs, cached=0):
        rate = self.input if self.cached is None else self.cached
        return ((inputs - cached) * self.input + cached * rate + outputs * self.output) / MILLION


@dataclass(frozen=True)
class CostSettings:
    models: tuple[tuple[str, Rates], ...] = ()
    warn_requests: int = 10
    warn_tokens: int = 100_000
    warn_usd: Decimal = Decimal("0.50")

    def rates(self, model):
        return dict(self.models).get(model)


@dataclass(frozen=True)
class CostSnapshot:
    settings: CostSettings
    raw: bytes | None


def cost_path():
    return settings_path().with_name("ai_cost_settings.json")


def _decode(raw):
    if raw is None:
        return CostSettings()
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    if (type(data) is not dict or set(data) != {"schema", "models", "warn_requests", "warn_tokens", "warn_usd"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or type(data["models"]) is not dict or len(data["models"]) > MAX_MODELS
            or type(data["warn_requests"]) is not int or not 1 <= data["warn_requests"] <= 10000
            or type(data["warn_tokens"]) is not int or not 1 <= data["warn_tokens"] <= 100_000_000):
        raise ValueError()
    models = []
    for model, rates in data["models"].items():
        model_id(model)
        if type(rates) is not dict or set(rates) != {"input", "output", "cached"}:
            raise ValueError()
        models.append((model, Rates(price(rates["input"]), price(rates["output"]),
                                    None if rates["cached"] is None else price(rates["cached"]))))
    return CostSettings(tuple(models), data["warn_requests"], data["warn_tokens"], price(data["warn_usd"]))


def _read_cost_file(path):
    raw = _read_optional(path)
    if raw is not None and path.lstat().st_nlink != 1:
        raise CostError("KI-Preiseinstellungen dürfen nicht verlinkt sein.")
    return raw


def read_costs(path=None):
    try:
        raw = _read_cost_file(Path(path or cost_path()).absolute())
        return CostSnapshot(_decode(raw), raw)
    except (OSError, ValueError, UnicodeError, RecursionError, TypeError):
        raise CostError("KI-Preiseinstellungen nicht lesbar oder ungültig. Keine Preise übernommen.") from None


def save_costs(settings, expected, path=None, *, secret=""):
    path = Path(path or cost_path()).absolute()
    models = {}
    for model, rates in settings.models:
        model_id(model, secret)
        if model in models:
            raise CostError("Doppelte Modellkennung.")
        models[model] = {"input": format(rates.input, "f"), "output": format(rates.output, "f"),
                         "cached": None if rates.cached is None else format(rates.cached, "f")}
    raw = (json.dumps({"schema": 1, "models": models, "warn_requests": settings.warn_requests,
                       "warn_tokens": settings.warn_tokens, "warn_usd": format(settings.warn_usd, "f")},
                      indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        _decode(raw)
        with _profile_lock(path):
            if _read_cost_file(path) != expected.raw:
                raise CostError("KI-Preise wurden inzwischen geändert. Dialog neu öffnen.")
            temp = None
            try:
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
                    temp = Path(stream.name)
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                if _read_cost_file(path) != expected.raw:
                    raise CostError("KI-Preise wurden inzwischen geändert. Dialog neu öffnen.")
                temp.replace(path)
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
    except CostError:
        raise
    except (OSError, ValueError, TypeError, RecursionError):
        raise CostError("KI-Preise konnten nicht gespeichert werden.") from None
    return CostSnapshot(_decode(raw), raw)


def _count(value):
    return value if type(value) is int and 0 <= value <= 1_000_000_000 else None


def usage_counts(raw, kind):
    """Read only bounded numerical counts, including incomplete/refused replies."""
    try:
        if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE:
            return None
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
        if type(data) is not dict:
            return None
        if kind == "openai":
            usage = data.get("usage")
            if type(usage) is not dict:
                return None
            i, o = _count(usage.get("input_tokens")), _count(usage.get("output_tokens"))
            detail = usage.get("input_tokens_details")
            cached = _count(detail.get("cached_tokens")) if type(detail) is dict else None
        else:
            i, o, cached = _count(data.get("prompt_eval_count")), _count(data.get("eval_count")), None
        if i is None or o is None:
            return None
        return i, o, cached if cached is not None and cached <= i else None
    except (ValueError, UnicodeError, RecursionError, TypeError):
        return None


def usd(amount):
    if 0 < amount < Decimal("0.000001"):
        return "unter 0,000001 USD"
    return f"{amount:.6f}".replace(".", ",") + " USD"


@dataclass(frozen=True)
class Estimate:
    requests: int
    inputs: int
    output_limit: int
    amount: Decimal | None
    warnings: tuple[str, ...]


class UsageTracker:
    """One explicit execution attempt, not a billing history; no retained prompts."""
    def __init__(self, kind, model, settings=None):
        self.kind = kind
        self.model = model.strip()
        self.settings_error = False
        if settings is None:
            try:
                settings = read_costs().settings
            except CostError:
                settings = CostSettings()
                self.settings_error = True
        self.settings = settings
        self.rate = settings.rates(self.model) if kind == "openai" else None
        self._lock = Lock()
        self._attempts = self._known = self._inputs = self._outputs = self._cached = 0
        self._cache_unknown = False

    def estimate(self, payloads):
        n = inputs = outputs = 0
        for payload in payloads:
            n += 1
            # Deliberately approximate; includes instructions and schema, is not a tokenizer.
            inputs += (len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) + 2) // 3
            outputs += (payload["max_output_tokens"] if self.kind == "openai"
                        else payload["options"]["num_predict"])
        amount = self.rate.cost(inputs, outputs) if self.rate is not None else None
        warnings = []
        if n >= self.settings.warn_requests:
            warnings.append("Anzahl der Anfragen erreicht Warnschwelle")
        if inputs + outputs >= self.settings.warn_tokens:
            warnings.append("geschätztes Tokenbudget erreicht Warnschwelle")
        if amount is not None and amount >= self.settings.warn_usd:
            warnings.append("Kostenschätzung erreicht Warnschwelle")
        if self.kind == "openai" and amount is None and n > 1:
            warnings.append("mehrere Cloud-Anfragen ohne hinterlegte Modellpreise")
        return Estimate(n, inputs, outputs, amount, tuple(warnings))

    def preview(self, estimate):
        e = estimate
        info = (f"{e.requests} Anfrage(n) · Eingabe grob ca. {e.inputs:,} Tokens "
                f"· Ausgabelimits zusammen {e.output_limit:,} Tokens.\n").replace(",", ".")
        if self.kind == "ollama":
            info += "Lokaler Dienst: keine direkte OpenAI-Gebühr; lokale Kosten nicht erfasst."
        elif e.amount is None:
            info += "Kosten unbekannt: keine Preise für genau dieses Modell hinterlegt."
        else:
            info += ("Kostenschätzung bei Ausschöpfung der Ausgabelimits, ohne Cache-Rabatt: "
                     + usd(e.amount) + " (eingetragene Preise, keine Kostengarantie).")
        info += " Eingabetokens sind nur eine Näherung; keine Abrechnungs- oder Kostengrenze."
        if self.settings_error:
            info += " Preiseinstellungen nicht lesbar."
        if e.warnings:
            info += "\nAchtung: " + "; ".join(e.warnings) + "."
        return info

    def record(self, raw):
        counts = usage_counts(raw, self.kind)
        with self._lock:
            self._attempts += 1
            if counts is not None:
                i, o, c = counts
                self._known += 1
                self._inputs += i
                self._outputs += o
                self._cached += c or 0
                self._cache_unknown |= c is None

    def summary(self):
        with self._lock:
            a, k, i, o, c, missing_cache = (self._attempts, self._known, self._inputs,
                                           self._outputs, self._cached, self._cache_unknown)
        text = f"Dieser Ausführungsversuch: Nutzungsdaten für {k}/{a} begonnenen Anfrage(n)."
        if k:
            text += f" Gemeldet: {i:,} Eingabe- und {o:,} Ausgabetokens.".replace(",", ".")
            if self.kind == "openai":
                text += f" Davon {c:,} bestätigte Cache-Eingabetokens.".replace(",", ".")
                if self.rate is not None:
                    text += " Kosten nach hinterlegten Modellpreisen: " + usd(self.rate.cost(i, o, c)) + "."
                    if missing_cache or (c and self.rate.cached is None):
                        text += " Unbekannte Cache-Rabatte nicht berücksichtigt."
                else:
                    text += " Kosten unbekannt (Modellpreise fehlen)."
        if self.kind == "ollama":
            text += " Lokaler Dienst; lokale Kosten nicht erfasst."
        elif a > k or not a:
            text += " Gesamtkosten unbekannt; fehlende Nutzungsdaten sind keine Kostenfreiheit."
        if self.kind == "openai":
            text += " Keine Abrechnung; frühere Läufe nicht enthalten."
        return text


def tracked_fetch(tracker, fetch, *args, **kwargs):
    """Record even a transport failure or incomplete response, without changing retries."""
    raw = None
    try:
        raw = fetch(*args, **kwargs)
        return raw
    finally:
        if tracker is not None:
            tracker.record(raw)
