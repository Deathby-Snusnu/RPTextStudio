"""Private, local feedback drafts; no GitHub credentials or API requests."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import platform
import re
import unicodedata
from urllib.parse import urlencode

from app_build_info import APP_VERSION, build_identity
from character_texts import _safe_path

ISSUES_URL = "https://github.com/Deathby-Snusnu/RPTextStudio/issues"
NEW_ISSUE_URL = ISSUES_URL + "/new"
# Conservative budget, not a claim about GitHub's actual server limit.
MAX_URL_BYTES = 4000
MAX_TITLE = 120
MAX_FIELD = 6000
MAX_BODY_BYTES = 24 * 1024
CATEGORIES = {
    "bug": ("Fehler melden", "bug_report.md"),
    "feature": ("Funktionswunsch", "feature_request.md"),
    "ux": ("Bedienung / UX/UI", "ux_feedback.md"),
    "general": ("Allgemeines Feedback", "general_feedback.md"),
}
# Defense in depth for recognizable tokens only. User review remains required.
_SECRET = re.compile(
    r"(?i)(?:\bsk-[a-z0-9_-]{12,}|\bgh[pousr]_[a-z0-9]{12,}|"
    r"\bgithub_pat_[a-z0-9_]{12,}|\bbearer[ \t]+[a-z0-9._~-]{12,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)


class FeedbackError(ValueError):
    """Invalid or unsafe feedback draft."""


@dataclass(frozen=True)
class FeedbackDraft:
    category: str
    title: str
    body: str


def _text(value, label, limit, *, required=False, multiline=True):
    if type(value) is not str:
        raise FeedbackError(f"{label}: ungültiger Text.")
    if len(value) > limit:
        raise FeedbackError(f"{label}: maximal {limit} Zeichen.")
    if any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"}
           and not (multiline and c in "\n\t") for c in value):
        raise FeedbackError(f"{label}: unzulässige Steuerzeichen.")
    value = value.strip()
    if required and not value:
        raise FeedbackError(f"{label} ausfüllen.")
    if _SECRET.search(value):
        raise FeedbackError(f"{label} enthält möglicherweise Zugangsdaten. Bitte vor dem Teilen entfernen.")
    return value


def technical_info():
    """Only public app identifiers and a coarse OS family, no user/environment scan."""
    family = platform.system()
    if family not in {"Windows", "Linux", "Darwin"}:
        family = "Andere Plattform"
    if family == "Darwin":
        family = "macOS"
    identity = build_identity()
    if not re.fullmatch(r"[0-9a-f]{12}|Quellcode", identity):
        identity = "Nicht verfügbar"
    return f"RPTextStudio: {APP_VERSION}\nBuild: {identity}\nBetriebssystem: {family}"


def build_draft(category, title, description, *, steps="", expected="", actual="",
                include_technical=False):
    if type(category) is not str or category not in CATEGORIES:
        raise FeedbackError("Unbekannte Feedback-Kategorie.")
    title = _text(title, "Titel", MAX_TITLE, required=True, multiline=False)
    description = _text(description, "Beschreibung", MAX_FIELD, required=True)
    sections = [("Kategorie", CATEGORIES[category][0]), ("Beschreibung", description)]
    if category == "bug":
        for label, value in (("Schritte zur Reproduktion", steps),
                             ("Erwartetes Verhalten", expected),
                             ("Tatsächliches Verhalten", actual)):
            sections.append((label, _text(value, label, MAX_FIELD) or "Nicht angegeben."))
    if include_technical is True:
        sections.append(("Technische Informationen (optional)", technical_info()))
    elif include_technical is not False:
        raise FeedbackError("Ungültige Freigabe technischer Informationen.")
    body = "\n\n".join(f"## {label}\n\n{value}" for label, value in sections)
    if len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise FeedbackError("Feedback ist zu groß. Bitte kürzen.")
    return FeedbackDraft(category, title, body)


def _check_draft(draft):
    if (type(draft) is not FeedbackDraft or type(draft.category) is not str
            or draft.category not in CATEGORIES):
        raise FeedbackError("Ungültiger Feedback-Entwurf.")
    _text(draft.title, "Titel", MAX_TITLE, required=True, multiline=False)
    _text(draft.body, "Feedback", MAX_BODY_BYTES, required=True)
    if len(draft.body.encode("utf-8")) > MAX_BODY_BYTES:
        raise FeedbackError("Feedback ist zu groß.")


def template_url(category):
    if type(category) is not str or category not in CATEGORIES:
        raise FeedbackError("Unbekannte Feedback-Kategorie.")
    return NEW_ISSUE_URL + "?" + urlencode({"template": CATEGORIES[category][1]})


def prefilled_url(draft):
    """Do not truncate: return None for longer drafts; use template + copy."""
    _check_draft(draft)
    url = template_url(draft.category) + "&" + urlencode({"title": draft.title, "body": draft.body})
    return url if len(url.encode("ascii")) <= MAX_URL_BYTES else None


def markdown(draft):
    _check_draft(draft)
    return f"# {draft.title}\n\n{draft.body}\n"


def export_markdown(path, draft):
    """Explicit, exclusive local export; no overwrite or existing symlink target."""
    raw = markdown(draft).encode("utf-8")
    path = Path(path).absolute()
    if path.suffix.casefold() != ".md" or not _safe_path(path.parent, directory=True):
        raise FeedbackError("Bitte eine neue lokale Markdown-Datei auswählen.")
    created = False
    try:
        with path.open("xb") as stream:
            created = True
            stream.write(raw)
            stream.flush()
    except OSError:
        if created:
            path.unlink(missing_ok=True)
        raise
