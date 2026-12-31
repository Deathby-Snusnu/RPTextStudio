"""Small, read-only summaries for the settings hub.

No credentials, local paths, raw error messages or network operations.
"""
from ai_provider_settings import read_preferences


def provider_summary():
    try:
        p = read_preferences()
    except (OSError, ValueError):
        return "KI-Vorgaben nicht sicher lesbar. Bitte KI-Einstellungen öffnen."
    if p.provider == "openai":
        return "OpenAI · Modellvorgabe vorhanden" if p.openai_model else "OpenAI · Modell fehlt"
    if p.provider == "ollama":
        return "Ollama · Modellvorgabe vorhanden" if p.ollama_model else "Ollama · Modell fehlt"
    return "KI-Anbieter nicht eindeutig konfiguriert."


def update_summary(*, result=None, busy=False, downloading=False, staged=False, failed=False):
    """Describe only the existing update controller's state, never query it."""
    if busy:
        return "Update-Download und Prüfung laufen." if downloading else "App-Updateprüfung läuft."
    if failed:
        return "Letzte Update-Aktion meldete einen Fehler. Details im Update-Dialog."
    if staged:
        return "Geprüftes Installer-Paket bereit; Start nur nach Bestätigung im Update-Dialog."
    if result is None:
        return "Noch kein Release-Abgleich in dieser Sitzung."
    if result.newer:
        return f"Letzter Abgleich: Version {result.latest_version} verfügbar."
    return f"Letzter Abgleich: kein neueres Release ({result.latest_version})."
