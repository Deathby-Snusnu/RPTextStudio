"""Conservative, non-destructive audit of loaded literal RP text sources.

The report compares source identities, not inferred translations or runtime
behavior. Duplicate groups are review hints, never deletion instructions.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import csv
from io import StringIO
from pathlib import Path
import unicodedata

from source_index import association
from spell_key_classification import canonical_spell_key
from spell_registry_import import LANGS

KINDS = {
    "missing_pool": "Sprachpool nicht sichtbar",
    "count_difference": "Unterschiedliche Textanzahl",
    "unloaded_language": "Sprachquellen nicht geladen",
    "within_pool": "Dubletten im selben Pool",
    "across_keys": "Wiederverwendung über RP-Schlüssel",
    "across_pools": "Wiederverwendung über Poolpfade",
    "across_addons": "Wiederverwendung über AddOns",
}


@dataclass(frozen=True)
class Location:
    path: Path
    key: tuple[str, ...]
    index: int | None = None  # zero-based in the pool, not a Lua line number
    text: str = ""

    @property
    def addon(self):
        return self.path.parent.parent.parent.name

    @property
    def lang(self):
        return self.path.parent.name

    @property
    def description(self):
        suffix = "" if self.index is None else f" · Text {self.index + 1}"
        return f"{self.addon}/{self.lang}/{self.path.name} · {'/'.join(self.key)}{suffix}"


@dataclass(frozen=True)
class Finding:
    kind: str
    addons: tuple[str, ...]
    languages: tuple[str, ...]
    subject: str
    detail: str
    locations: tuple[Location, ...]

    @property
    def label(self):
        return KINDS[self.kind]


@dataclass(frozen=True)
class QualityReport:
    addons: tuple[str, ...]
    pool_count: int
    text_count: int
    findings: tuple[Finding, ...]


def normalized_text(text):
    """NFC + whitespace only; case, punctuation, * and placeholders stay distinct."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def _pool_identity(key, lang):
    # The parser emits localeData.<lang>; never replace a language-like token
    # buried in an ability, race or extension key.
    if len(key) >= 2 and key[:2] == ("localeData", lang):
        return (key[0], *key[2:])
    return key


def _sort_location(loc):
    return str(loc.path), loc.key, -1 if loc.index is None else loc.index


def _languages(langs):
    return tuple(lang for lang in LANGS if lang in langs)


def build_quality_report(files, changes=None):
    """Audit the editor's snapshot, including drafts, without mutating pools.

    Sources are limited to loaded locale files and recognized literal lists.
    Missing source paths are not proof of missing translations. A completely
    unavailable language is reported once per add-on, not for every pool.
    """
    partitions = defaultdict(set)
    by_identity = defaultdict(dict)
    counts = {}
    locations = {}
    families = {}
    matches = defaultdict(list)
    global_matches = defaultdict(list)
    findings = []
    pool_count = text_count = 0

    for raw_path, pools in files.items():
        path = Path(raw_path)
        lang = path.parent.name
        if (len(path.parts) < 4 or lang not in LANGS or
                path.parent.parent.name != "locales" or path.suffix.casefold() != ".lua"):
            continue
        addon_root = path.parent.parent.parent
        addon = addon_root.name
        if not pools:
            continue
        partitions[addon_root].add(lang)
        changes_for_path = (changes or {}).get(raw_path, {})
        for key, pool in pools.items():
            key = tuple(key)
            entries = tuple(changes_for_path.get(key, pool.entries))
            identity = (addon_root, path.name, _pool_identity(key, lang))
            pool_id = (path, key)
            loc = Location(path, key)
            by_identity[identity][lang] = pool_id
            counts[pool_id] = len(entries)
            locations[pool_id] = loc
            pool_count += 1
            text_count += len(entries)
            assoc = association(path, key, pool)
            families[pool_id] = canonical_spell_key(addon, assoc.key) if assoc else None

            per_pool = defaultdict(list)
            for index, text in enumerate(entries):
                norm = normalized_text(text)
                if not norm:
                    continue
                occurrence = Location(path, key, index, text)
                per_pool[norm].append(occurrence)
                matches[addon_root, lang, norm].append(occurrence)
                global_matches[lang, norm].append(occurrence)
            for norm, occurrences in per_pool.items():
                if len(occurrences) > 1:
                    findings.append(Finding(
                        "within_pool", (addon,), (lang,), norm,
                        f"{len(occurrences)} Einträge im selben Quellpool.",
                        tuple(occurrences)))

    # Pool alignment is an exact structural comparison across languages.
    for root, loaded in partitions.items():
        unavailable = _languages(set(LANGS) - loaded)
        if unavailable:
            findings.append(Finding(
                "unloaded_language", (root.name,), unavailable, "Keine sichtbaren Literalquellen",
                "Diese Sprachen sind im geladenen Editorbestand nicht sichtbar; "
                "keine Aussage über fehlende Übersetzungen.", ()))
    for (root, filename, identity), present in by_identity.items():
        available = partitions[root]
        missing = _languages(available - present.keys())
        locations_for_pool = tuple(locations[present[lang]] for lang in LANGS if lang in present)
        subject = f"{filename} · {'/'.join(identity)}"
        summary = " / ".join(
            f"{lang}: {counts[present[lang]]}" if lang in present else
            f"{lang}: {'nicht sichtbar' if lang in available else 'nicht geladen'}"
            for lang in LANGS)
        if missing:
            findings.append(Finding("missing_pool", (root.name,), missing, subject, summary,
                                    locations_for_pool))
        present_counts = {counts[pool_id] for pool_id in present.values()}
        if len(present_counts) > 1:
            findings.append(Finding("count_difference", (root.name,), _languages(present), subject,
                                    summary, locations_for_pool))

    # One group per normalized text, add-on and language. Identical ziel/
    # gruppe or racial variants of one ability are not an across-key issue.
    # Unassociated or same-key sharing is marked separately for review.
    for (root, lang, norm), occurrences in matches.items():
        pool_ids = {(loc.path, loc.key) for loc in occurrences}
        if len(pool_ids) < 2:
            continue
        keys = {families[pool_id] for pool_id in pool_ids if families[pool_id]}
        kind = "across_keys" if len(keys) >= 2 else "across_pools"
        detail = f"{len(occurrences)} Einträge in {len(pool_ids)} Quellpools."
        if keys:
            detail += " Erkannte RP-Schlüssel: " + ", ".join(sorted(keys)) + "."
        findings.append(Finding(kind, (root.name,), (lang,), norm, detail,
                                tuple(sorted(occurrences, key=_sort_location))))

    # Cross-addon reuse is an independent group: counts must not be added
    # to the per-addon categories as if they were unique offending entries.
    for (lang, norm), occurrences in global_matches.items():
        addons = tuple(sorted({loc.addon for loc in occurrences}))
        if len(addons) > 1:
            findings.append(Finding("across_addons", addons, (lang,), norm,
                                    f"{len(occurrences)} Einträge in {len(addons)} AddOns.",
                                    tuple(sorted(occurrences, key=_sort_location))))

    order = {kind: i for i, kind in enumerate(KINDS)}
    findings.sort(key=lambda f: (order[f.kind], f.addons, f.languages, f.subject,
                                 tuple(map(_sort_location, f.locations))))
    return QualityReport(tuple(sorted({root.name for root in partitions})), pool_count,
                         text_count, tuple(findings))


def filter_findings(report, addon="", language="", kind="", query=""):
    if kind and kind not in KINDS:
        raise ValueError("Unbekannter Qualitätsfilter.")
    if language and language not in LANGS:
        raise ValueError("Unbekannte Sprache.")
    needle = query.strip().casefold()
    return tuple(f for f in report.findings
                 if (not addon or addon in f.addons)
                 and (not language or language in f.languages)
                 and (not kind or f.kind == kind)
                 and (not needle or needle in f.subject.casefold()
                      or needle in f.detail.casefold()
                      or any(needle in loc.description.casefold() or needle in loc.text.casefold()
                             for loc in f.locations)))


def _csv_cell(value):
    """Protect spreadsheet readers from formula injection by user-authored text."""
    stripped = value.lstrip()
    if stripped.startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def export_quality_csv(findings):
    """One CSV row per finding/location; row without location if unavailable."""
    output = StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(("Befund", "AddOns", "Sprachen", "Pool / Text", "Hinweis",
                     "Quelle", "Textnummer im Pool", "Originaltext"))
    for finding in findings:
        for loc in finding.locations or (None,):
            row = (finding.label, ", ".join(finding.addons), ", ".join(finding.languages),
                   finding.subject, finding.detail, loc.description if loc else "",
                   str(loc.index + 1) if loc and loc.index is not None else "",
                   loc.text if loc else "")
            writer.writerow(tuple(_csv_cell(cell) for cell in row))
    return output.getvalue()
