"""Per-user UI preference; no project, WoW or API data in this setting."""

EXPERT = "expert"
USER = "user"
KEY = "ui/view_mode"
MODES = ((USER, "Anwenderansicht"), (EXPERT, "Expertenansicht"))


def valid_mode(value):
    return isinstance(value, str) and value in (EXPERT, USER)


def read_mode(settings):
    """Existing installations keep their editor unless a view was chosen."""
    value = settings.value(KEY, EXPERT)
    return value if valid_mode(value) else EXPERT


def write_mode(settings, mode):
    if not valid_mode(mode):
        raise ValueError("Unbekannte Ansicht.")
    settings.setValue(KEY, mode)
    settings.sync()
