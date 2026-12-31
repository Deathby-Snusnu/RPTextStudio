"""Offline RP text preview for one explicitly selected literal pool.

This is NOT the game runtime: no Lua, live WoW state, dynamic/legacy sources,
cross-context/language fallbacks, actual gates or cooldowns. The optional
weighted test models only the documented personal-priority source choice.
"""
from dataclasses import dataclass
import random
import re

from character_comparison import Comparison, ComparisonRow, compare_pools
from character_text_edit import validate_entries
from character_text_priority import Priority, read_priority, runtime_supported
from character_texts import CharacterDataError

PERSONAL = "personal"
STANDARD = "standard"
WEIGHTED = "weighted"
SOURCE_LABELS = {PERSONAL: "Persönlich", STANDARD: "Lokaler Standard",
                 WEIGHTED: "Gewichtete Testauswahl"}
TOKENS = re.compile(r"%%|%s|%p")


@dataclass(frozen=True)
class Simulator:
    comparison: Comparison
    priority: Priority | None
    version_supported: bool

    @property
    def weighted_available(self):
        return (self.version_supported and self.priority is not None
                and self.comparison.personal_complete)


def inspect_simulator(character, addon, locale, snapshot):
    comparison = compare_pools(character, addon, locale, snapshot)
    priority = read_priority(snapshot, addon) if snapshot is not None else None
    return Simulator(comparison, priority, runtime_supported(character.client_root, addon))


@dataclass(frozen=True)
class Variant:
    source: str
    index: int
    original: str
    rendered: str | None
    reason: str = ""


@dataclass(frozen=True)
class Sample:
    variant: Variant | None
    preferred: str
    roll: int | None
    fallback: bool
    explanation: str


def _safe_name(value):
    # Test input only. Reject control/format codes; never expand tokens
    # inside substituted names a second time.
    return (isinstance(value, str) and 0 < len(value) <= 120 and bool(value.strip())
            and not any(ord(c) < 32 or 127 <= ord(c) <= 159 or c in "|*" for c in value))


def render_variant(addon, key, context, line, *, target="", pet=""):
    """Conservative literal preview, including length after substitution."""
    validate_entries(addon, context, (line,), key=key)
    values = {"%s": target.strip() if isinstance(target, str) else target,
              "%p": pet.strip() if isinstance(pet, str) else pet, "%%": "%"}

    def substitute(match):
        token = match.group()
        value = values[token]
        if token != "%%" and not _safe_name(value):
            raise CharacterDataError("Zielname (%s) fehlt oder ist ungültig." if token == "%s"
                                     else "Dämonname (%p) fehlt oder ist ungültig.")
        return value

    value = TOKENS.sub(substitute, line)
    is_action = line.startswith("*") and line.endswith("*")
    payload = value[1:-1] if is_action else value
    if not payload.strip() or payload.lstrip().startswith("/"):
        raise CharacterDataError("Keine zulässige RP-Ausgabe nach Platzhalterersetzung.")
    try:
        # Keep the existing conservative 255-byte text limit, now also
        # after expansion; this is not a guarantee of actual chat length.
        if len(value.encode("utf-8")) > 255:
            raise CharacterDataError("Mehr als 255 UTF-8-Bytes nach Platzhalterersetzung.")
    except UnicodeError:
        raise CharacterDataError("Ausgabe enthält ungültiges UTF-8.") from None
    return value


def preview_variants(model: Simulator, row: ComparisonRow, source, *, target="", pet=""):
    if row not in model.comparison.rows or source not in (PERSONAL, STANDARD):
        raise CharacterDataError("Ungültige Pool- oder Quellauswahl.")
    pool = row.personal if source == PERSONAL else row.standard
    variants = []
    for index, line in enumerate(pool.entries if pool is not None else ()):
        try:
            rendered = render_variant(model.comparison.addon, row.key, row.context, line,
                                      target=target, pet=pet)
        except CharacterDataError as exc:
            variants.append(Variant(source, index, line, None, str(exc)))
        else:
            variants.append(Variant(source, index, line, rendered))
    return tuple(variants)


def simulate(model: Simulator, row: ComparisonRow, mode, *, target="", pet="",
             priority=None, variant_index=None, rng=None):
    """One explicit sample; weighted fallback never crosses exact pool identity."""
    if row not in model.comparison.rows or mode not in SOURCE_LABELS:
        raise CharacterDataError("Ungültige Simulatorauswahl.")
    rng = rng if rng is not None else random
    if mode != WEIGHTED:
        variants = preview_variants(model, row, mode, target=target, pet=pet)
        if variant_index is not None:
            if type(variant_index) is not int or not 0 <= variant_index < len(variants):
                raise CharacterDataError("Bitte eine gültige Variante auswählen.")
            variant = variants[variant_index]
            if variant.rendered is None:
                return Sample(None, mode, None, False, variant.reason)
            return Sample(variant, mode, None, False, "")
        usable = tuple(v for v in variants if v.rendered is not None)
        if usable:
            return Sample(rng.choice(usable), mode, None, False, "")
        return Sample(None, mode, None, False, "Keine verwendbare Variante dieser Quelle im gewählten Pool.")

    if not model.weighted_available or variant_index is not None:
        raise CharacterDataError("Gewichtete Auswahl nicht ausreichend belegt oder Einzelvariante gewählt.")
    chance = model.priority.value if priority is None else priority
    if type(chance) is not int or not 0 <= chance <= 100:
        raise CharacterDataError("Testpriorität muss ganzzahlig zwischen 0 und 100 liegen.")
    roll = rng.randint(1, 100) if 0 < chance < 100 else None
    preferred = PERSONAL if chance == 100 or (roll is not None and roll <= chance) else STANDARD
    other = STANDARD if preferred == PERSONAL else PERSONAL
    # In the documented baseline 0% is strictly standard-only.
    order = (preferred,) if chance == 0 else (preferred, other)
    for source in order:
        variants = preview_variants(model, row, source, target=target, pet=pet)
        usable = tuple(v for v in variants if v.rendered is not None)
        if usable:
            return Sample(rng.choice(usable), preferred, roll, source != preferred,
                          "Bevorzugte Quelle ohne verwendbare Variante; Modell-Rückfall."
                          if source != preferred else "")
    return Sample(None, preferred, roll, False,
                  "Keine verwendbare Variante im gewählten Pool des Testmodells.")


def format_output(character_name, variant: Variant):
    """Illustrative chat/action display, not a real channel or WoW dispatch."""
    if variant.rendered is None:
        raise CharacterDataError("Variante ist nicht darstellbar.")
    line = variant.rendered
    if variant.original.startswith("*") and variant.original.endswith("*"):
        return f"{character_name} {line[1:-1]}"
    return f"{character_name}: {line}"
