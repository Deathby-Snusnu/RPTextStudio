# App-Updates: unabhängige Release-Signatur (S02a/S02b)

**Status:** Signatur- und Downloadprüfung sowie kontrollierter interaktiver
Installer-Start sind seit v2.6.2 veröffentlicht. Der öffentliche
Produktions-Prüfschlüssel ist im Quellcode hinterlegt; der private Schlüssel
bleibt beim Maintainer. Native Windows-PR-CI ist erfolgreich; v2.6.2 ist der
erste Release mit signiertem Update-Manifest. Die praktische Upgrade-Abnahme
auf einen neueren signierten Release steht noch aus.

## Warum zwei zusätzliche Dateien?

Die bisherigen Release-Artefakte bleiben unverändert:

- `RPTextStudio-Setup-<Version>.exe`
- `build_info.json`
- `SHA256SUMS.txt`

Ein Hash aus derselben Release-Quelle schützt allein nicht vor dem Austausch
von EXE und Hash. Der Maintainer signiert deshalb nach Prüfung des CI-Pakets
separat ein Manifest mit einem lokal verwahrten Ed25519-Schlüssel. Der
öffentliche Prüfschlüssel ist im RPTextStudio-Quellcode fest hinterlegt und
in die Anwendung eingebaut. Die beiden zusätzlichen Release-Assets sind:

- `update-manifest.json` – exakt Repository, Version, vollständiger Git-Commit,
  Installer-Dateiname, Byte-Größe und SHA-256; deterministisch serialisiert.
- `update-manifest.sig` – genau 64 Byte Ed25519-Signatur über das unveränderte
  Manifest. Kein öffentlicher Schlüssel wird aus dem Release übernommen.

Die Bibliothek `cryptography` übernimmt Schlüsselerzeugung, verschlüsselte
PKCS#8-Speicherung, Signatur und Verifikation (siehe
[Ed25519-Dokumentation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/)).
Das ist keine Windows-Authenticode-Code-Signatur; SmartScreen kann weiterhin
warnen. Ein vertrauenswürdiger Ausgangsinstaller und eine geprüfte CI-Herkunft
des zu signierenden Pakets bleiben erforderlich.

## Einmalig: privaten Schlüssel lokal erzeugen

Im RPTextStudio-Repository in PowerShell, mit einer vorhandenen Python-3.12-
Umgebung (oder einer entsprechend unterstützten Python-Version). Beide Befehle
benötigen einen sauberen Git-Checkout ohne unversionierte **oder ignorierte**
Dateien (auch keine Bytecode-Caches); die Python-Umgebung muss außerhalb der
Arbeitskopie liegen:

```powershell
py -3.12 -m venv "$env:LOCALAPPDATA\RPTextStudioSigningVenv"
& "$env:LOCALAPPDATA\RPTextStudioSigningVenv\Scripts\python.exe" -m pip install -r requirements.txt
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\RPTextStudioSigning"
& "$env:LOCALAPPDATA\RPTextStudioSigningVenv\Scripts\python.exe" -I sign_update.py generate-key --private-key "$env:LOCALAPPDATA\RPTextStudioSigning\release-key.pem"
```

Die Passphrase wird verdeckt eingegeben und muss bestätigt werden.
Die Befehle erfordern ein interaktives Terminal; bei umgeleiteter Eingabe
oder in unbeaufsichtigten CI-Läufen wird die Passphrase nicht abgefragt. Der
verschlüsselte private Schlüssel wird ausschließlich an diesem lokalen Pfad
erstellt; eine bestehende Datei wird nicht überschrieben. Verwende eine starke,
einzigartige Passphrase und bewahre eine geschützte Offline-Sicherung auf.
Private Schlüssel außerhalb **aller** Git-Arbeitskopien und Cloud-Sync-Ordner
aufbewahren; nicht ins Repository, in GitHub-Secrets, in den Release-Entwurf,
in Chat, E-Mail, Protokolle oder KI-Anfragen kopieren.

Das Skript gibt ausschließlich den **öffentlichen** Schlüssel als 64
Kleinbuchstaben-Hexzeichen aus. Nur diesen öffentlichen Wert in
`trusted_update_keys.py` eintragen und per geprüftem PR committen:

```python
TRUSTED_PUBLIC_KEYS_HEX: tuple[str, ...] = ("HIER_DEN_64_STELLIGEN_OEFFENTLICHEN_HEXWERT_EINTRAGEN",)
```

Der Platzhalter ist absichtlich kein gültiger Schlüssel. Der öffentliche Produktions-Prüfschlüssel ist in `trusted_update_keys.py`
hinterlegt. Ein privater Produktionsschlüssel wird niemals im Repository
mitgeliefert oder automatisch erzeugt. Der Schlüssel in einer veröffentlichten App ist eine
Vertrauenswurzel; Änderungen müssen genauso sorgfältig geprüft werden wie
ausführbarer Code.

## Pro Release: offizielle CI-Dateien signieren

1. Nach gemergten Änderungen, korrekter Versionsnummer und erfolgreichen
   Prüfungen den bisherigen manuellen Windows-Build mit unveröffentlichtem
   Release-Entwurf auslösen. Den Workflow und den vollständigen Git-Commit
   prüfen. Genau das dort erzeugte Drei-Dateien-Paket in einen separaten
   lokalen Ordner entpacken; keinen beliebigen Installer signieren.
2. Einen sauberen Git-Checkout des **exakten** Release-Commits verwenden, der
   bereits den öffentlichen Schlüssel enthält und keine unversionierten oder
   ignorierten Dateien enthält. Beide Befehle prüfen den Checkout vor den
   Projektimporten; der Signaturbefehl prüft außerdem das Paket (Version,
   Commit, Dateinamen, SHA-256). Die Python-Option `-I` ist für beide Befehle
   erforderlich und verhindert Importe aus der Arbeitskopie beim Start.
3. Für einen zukünftigen Release beispielsweise (Versionsnummer und Commit
   durch die tatsächlichen Werte ersetzen; Ausgabeverzeichnis muss neu sein):

```powershell
& "$env:LOCALAPPDATA\RPTextStudioSigningVenv\Scripts\python.exe" -I sign_update.py sign `
  --private-key "$env:LOCALAPPDATA\RPTextStudioSigning\release-key.pem" `
  --package "$env:USERPROFILE\Downloads\RPTextStudio-Setup-2.6.3" `
  --output "$env:USERPROFILE\Downloads\RPTextStudio-2.6.3-signature" `
  --version 2.6.3 --commit "<VOLLSTAENDIGER_40_STELLIGER_RELEASE_COMMIT>"
```

4. Die beiden erzeugten Dateien `update-manifest.json` und
   `update-manifest.sig` unverändert als zusätzliche Assets in denselben
   GitHub-Release-Entwurf hochladen. Das Skript hat keine Schreibberechtigung
   auf GitHub, veröffentlicht nichts und ändert die drei CI-Artefakte nicht.
   Signierte Inhalte nicht nachträglich austauschen.
5. Release vollständig manuell prüfen (als historische Vorlage siehe die
   [2.6.2-Abnahmecheckliste](docs/releases/2.6.2-checklist.md)) und erst danach veröffentlichen. Das
   bisherige CI-Verfahren bleibt nutzbar; unsignierte Releases sind jedoch
   niemals für die spätere programmgesteuerte Installation geeignet.

## Backend-Prüfkette

- Öffentlicher Prüfschlüssel vorhanden und expliziter Download-Aufruf.
- Frische, anonyme GitHub-Abfrage des neuesten stabilen Releases und
  eindeutiger Tag-Commit, unter Wahrung der gemeinsamen Rate-Limits; kein
  Rückgriff auf veraltete Cache-Daten für die Downloadfreigabe.
- Konstruierte URLs nur aus dem offiziellen Repository und exakten Dateinamen.
  Weiterleitungen ausschließlich per HTTPS auf vorgesehene GitHub-CDN-Hosts;
  keine App-/KI-Zugangsdaten oder GitHub-Token beim Download.
- Manifest und Signatur begrenzt herunterladen, gegen eingebetteten Schlüssel
  prüfen und mit erwartetem Repository, neuerer Version, Commit, Dateiname
  und Dateigröße abgleichen; **erst danach** die EXE laden.
- Größen-/Zeitgrenzen, Abbruch, SHA-256 und erneute vollständige Prüfung des
  gestagten Pakets. Bei Fehler wird das temporäre Paket verworfen (Bereinigung
  im Rahmen der Dateisystemmöglichkeiten). Keine Ausführung im Backend.
- S02b: separate Zustimmung zum Installer-Start; bei ungespeicherten
  Änderungen oder anderen offenen Bearbeitungs-/KI-Dialogen blockieren.
  Erst nach zugelassener Schließung und Rückkehr aus dem Qt-Ereignisloop
  nochmals das vollständige dreiteilige Staging-Paket mit dem eingebetteten
  Schlüssel prüfen. Windows-Dateihandles verweigern Schreib- und
  Löschfreigaben für die drei Dateien; Verzeichnishandles schützen gegen
  Umbenennung. Diese Handles bleiben bis zur Rückkehr von CreateProcess
  offen. Der Pfad muss im dafür erzeugten Temp-Verzeichnis liegen.
- Keine Shell, keine stille Installation, kein automatisches Schließen anderer
  Programme oder erzwungener Neustart. AppMutex im Inno-Setup blockiert
  entsprechend gebaute laufende Instanzen derselben Windows-Sitzung.
  Bei Startfehler Rückkehr in den Editor. Ein gestartetes Setup ist noch
  keine abgeschlossene Installation. Native Lock-Tests und echte
  Upgrade-Abnahme bleiben Pflicht.
- Der Schutz richtet sich gegen manipulierte Downloads und versehentliche
  bzw. konkurrierende Dateiänderungen, nicht gegen einen bereits vollständig
  kompromittierten lokalen Benutzer oder Betriebssystem. Erfolgreich
  gestartete Pakete bleiben zunächst in Windows-Temp; abgebrochene bzw.
  verworfene Pakete werden soweit möglich bereinigt, ohne rekursive Löschung
  fremder Verzeichnisse.

## Erster vertrauenswürdiger Build und Schlüsselwechsel

2.6.1 ist nicht mit diesem Verfahren ausgestattet. Die erste App-Version
mit überprüftem eingebettetem Schlüssel und vollständiger Updatefunktion
muss aus einer unabhängig geprüften offiziellen Quelle manuell installiert
werden (erstmals veröffentlicht mit 2.6.2). Erst dann können nachfolgende signierte Releases automatisch
verifiziert werden. Es gibt keinen Trust-on-first-use-Download eines Schlüssels.

Bei geplanter Rotation zunächst mit dem alten Schlüssel einen überprüften
Build signieren, der den neuen öffentlichen Schlüssel zusätzlich enthält.
Nach Verteilung können spätere Releases mit dem neuen Schlüssel signiert
werden; die alte Wurzel nach Übergang aus neuen Builds entfernen. Bei
Verlust oder Kompromittierung des privaten Schlüssels den automatischen
Updateweg aus betroffenen Installationen nicht als vertrauenswürdig
betrachten; ein manuell unabhängig geprüfter Ersatzbuild ist erforderlich.
