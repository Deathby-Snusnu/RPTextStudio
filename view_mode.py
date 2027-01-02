"""Per-user UI preference; no project, WoW or API data in this setting."""

EXPERT = "expert"
USER = "user"
KEY = "ui/view_mode"
MODES = ((USER, "Anwenderansicht"), (EXPERT, "Expertenansicht"))


def valid_mode(value):
    return isinstance(value, str) and value in (EXPERT, USER)


def read_mode(settings):
    """Missing preference starts in user view; malformed stored values retain the old fallback."""
    value = settings.value(KEY, USER)
    return value if valid_mode(value) else EXPERT


def write_mode(settings, mode):
    if not valid_mode(mode):
        raise ValueError("Unbekannte Ansicht.")
    settings.setValue(KEY, mode)
    settings.sync()
