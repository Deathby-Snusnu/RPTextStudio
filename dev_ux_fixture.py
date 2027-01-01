"""Developer-only synthetic WoW fixtures for Windows UI acceptance.

Run from an isolated checkout with Python: python dev_ux_fixture.py
Creates a fresh temporary directory; never reads an existing game, app settings,
credentials or network. Empty Wow.exe files are detection markers, not programs.
The normal Studio UI is NOT sandboxed by this helper; use a separate user/VM.
"""
from dataclasses import dataclass
from pathlib import Path
from tempfile import mkdtemp

from character_texts import Character

ADDON = "RPChatMod"
STANDARD = {
    "deDE": 'addon.localeData.deDE.generalTexts = { AGREE = {gruppe={"Einverstanden"}, ziel={"Ja, %s!"}}, THANK = {gruppe={"Vielen Dank"}} }',
    "enUS": 'addon.localeData.enUS.generalTexts = { AGREE = {gruppe={"Agreed"}, ziel={"Yes, %s!"}}, THANK = {gruppe={"Thank you"}} }',
    "frFR": 'addon.localeData.frFR.generalTexts = { AGREE = {gruppe={"D’accord"}, ziel={"Oui, %s !"}}, THANK = {gruppe={"Merci"}} }',
}


def character_data(marker):
    return (f'RPChatMod_CharacterDB = {{ personalTextChance = 40, outputLanguage = "deDE", '
            f'personalTexts = {{ AGREE = {{gruppe={{"Altbestand"}}}} }}, '
            f'personalTextsByLocale = {{ deDE = {{ AGREE = {{gruppe={{"{marker} stimmt zu"}}, '
            f'ziel={{"{marker} grüßt %s"}}}}, THANK = {{gruppe={{"Danke von {marker}"}}}} }}, '
            f'enUS = {{ AGREE = {{gruppe={{"{marker} agrees"}}}} }} }} }}').encode("utf-8")


@dataclass(frozen=True)
class UXFixture:
    root: Path
    client_a: Path
    client_b: Path
    first: Character
    second: Character
    third: Character
    fourth: Character
    backup: Path


def _create_client(client):
    addon = client / "Interface" / "AddOns" / ADDON
    addon.mkdir(parents=True)
    (client / "Wow.exe").touch()  # empty detection marker, never executed
    (addon / (ADDON + ".toc")).write_text("## Interface: 16001\n## Version: 0.7.9\n", encoding="utf-8")
    for locale, source in STANDARD.items():
        folder = addon / "locales" / locale
        folder.mkdir(parents=True)
        (folder / "General.lua").write_text(source, encoding="utf-8")


def _create_character(root, account, realm, marker):
    c = Character(root, account, realm, "Pruefzwerg")
    c.saved_variables.mkdir(parents=True)
    (c.saved_variables / (ADDON + ".lua")).write_bytes(character_data(marker))
    return c


def create_ux_fixture(root: Path) -> UXFixture:
    """Create both synthetic clients in a NEW directory; existing roots rejected.

    The caller supplies an existing parent directory. No production settings
    or SavedVariables are opened; all data is generated from literals above.
    """
    root = Path(root).absolute()
    root.mkdir(exist_ok=False)
    client_a = root / "WoW-Test-A"
    client_b = root / "WoW-Test-B"
    for client in (client_a, client_b):
        _create_client(client)
    first = _create_character(client_a, "Konto-A", "Realm-A", "Alpha")
    second = _create_character(client_a, "Konto-B", "Realm-B", "Beta")
    third = _create_character(client_b, "Konto-A", "Realm-A", "Gamma")
    fourth = _create_character(client_b, "Konto-B", "Realm-B", "Delta")
    backup = first.saved_variables / f"{ADDON}.lua.rptextstudio.prev.bak"
    backup.write_bytes(character_data("Frueher"))
    return UXFixture(root, client_a, client_b, first, second, third, fourth, backup)


def main():
    # A new random directory on each invocation, with no user-provided target.
    # Retain it intentionally so the tester can choose the clients in Studio.
    fixture = create_ux_fixture(Path(mkdtemp(prefix="RPTextStudio-UX-")) / "Testbestand")
    print("Synthetischer Testbestand erstellt. Kein WoW starten; Wow.exe ist leer.")
    print("Nur im getrennten Windows-Testbenutzer/in der VM verwenden.")
    print(f"Testclient A: {fixture.client_a}")
    print(f"Testclient B: {fixture.client_b}")
    print(f"Testordner:   {fixture.root}")
    print("Nur diese beiden WoW-Ordner in RPTextStudio auswählen.")
    print("Profile und Bezugspersonen im Test-UI anlegen; keine echten Schlüssel.")


if __name__ == "__main__":
    main()
