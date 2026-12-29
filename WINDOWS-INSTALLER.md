# Windows-Installer für RP Text Studio

Ein eigenständiges Windows-Setup kann auf einem Windows-Rechner mit Python,
Git und Inno Setup 6 erzeugt werden. Der bisher dokumentierte Python-Bereich
ist 3.11–3.13; eine vollständige Testmatrix ist nicht belegt.

## Voraussetzungen

- Python und `py` oder `python` im PATH
- Git im PATH und eine Git-Arbeitskopie ohne Änderungen an verfolgten
  Dateien; nicht verfolgte Dateien werden von der Build-Prüfung nicht erfasst
- Inno Setup 6 mit `ISCC.exe` im PATH oder unter dem Standardpfad in Program Files
- Zugriff auf PyPI für den erstmaligen PyInstaller/PySide6-Build
- Das gemeinsame Handbuch oder ein `HANDBUCH.md` neben dem Build-Skript
- Ein x64-kompatibles Windows für das Setup

## Erstellung

Im RPTextStudio-Verzeichnis `build_installer.bat` ausführen. Das Skript ruft
erst `build_exe.bat` auf und beendet sich bei einem Fehler. Danach baut Inno
Setup das Installationspaket unter `installer-dist`. Ein neuer Build heißt `RPTextStudio-Setup-<Version>.exe` (für den aktuellen
Quellstand beispielsweise `RPTextStudio-Setup-2.6.2.exe`); die Version
stammt aus `app_build_info.py` und wird beim Build nach `build_version.issinc`
übernommen. Vorhandene Build-Metadaten und Installer können noch zu einem
älteren Build gehören. `build_setup.bat` baut ebenfalls zuerst die EXE und
prüft anschließend die erzeugten Versionsdateien. Eine veröffentlichte
Version oder erfolgreiche Windows-Abnahme wird dadurch nicht belegt.

## Verhalten

- Pro-Benutzer-Installation nach `%LOCALAPPDATA%\Programs\RPTextStudio`, ohne Administratorrechte
- Startmenüeintrag und optionale Desktopverknüpfung
- Deinstallation über Windows „Installierte Apps“
- Bestehende Einstellungen und gemerkte WoW-Pfade unter `%LOCALAPPDATA%\RPTextStudio` bleiben erhalten
- Eine ausdrücklich gespeicherte OpenAI-Anmeldeinformation bleibt getrennt im Windows-Anmeldedatenspeicher erhalten; bei Bedarf vor Deinstallation über **KI-Einstellungen… → Key entfernen…** entfernen
- WoW-Clients, AddOns, Projektordner und Backups bleiben grundsätzlich außerhalb des Setups und werden nicht verändert
- Erneute Installation mit derselben `AppId` ist als Upgrade desselben Programms vorgesehen
- Ab S02b keine automatische Schließung laufender Anwendungen; Setup fordert zum manuellen Beenden von geschützten RPTextStudio-Instanzen auf

## Manuelle Abnahme unter Windows

1. `build_installer.bat` ausführen und prüfen, ob EXE und Setup vorhanden sind.
2. Paket auf separatem Windows-Testbenutzer installieren.
3. Startmenüeintrag sowie optionale Desktopverknüpfung prüfen.
4. Anwendung öffnen und eine AddOn-Projektwurzel lesen.
5. WoW-Installationspfad speichern, Anwendung schließen und Setup erneut installieren.
6. Prüfen, ob die Einstellung nach dem Upgrade erhalten geblieben ist.
7. Über Windows „Installierte Apps“ deinstallieren.
8. Prüfen, ob EXE/Startmenüeintrag weg sind, die RPTextStudio-Einstellungen und alle WoW-Dateien aber erhalten blieben.

## Einschränkungen

Die Paketierung und alle Upgrade- und Uninstall-Szenarien müssen vor einem
Release auf Windows getestet werden. Im unveröffentlichten Entwicklungsstand
ist eine App-Updateprüfung mit Release-Anzeige und Browser-Verweis enthalten;
der signierte Download und interaktive Installer-Start sind angebunden.
Das Backend prüft ein unabhängig Ed25519-signiertes Manifest sowie den
Installer. Der öffentliche Produktions-Prüfschlüssel ist im Quellcode
hinterlegt; ohne gültigen eingebetteten Prüfschlüssel bleibt der Download gesperrt. Der Installer prüft per AppMutex, dass
alle entsprechend gebauten RPTextStudio-Instanzen derselben Windows-Sitzung
beendet sind. Andere Anwendungen werden nicht automatisch geschlossen;
das Setup erhält keine Silent- oder Neustart-Freigabe. Praktische Windows-
Abnahme inklusive Upgrade mit bestehenden Einstellungen bleibt erforderlich. Details zur
lokalen Schlüsselerzeugung und zum Signieren der CI-Dateien:
[UPDATE-SIGNING.md](UPDATE-SIGNING.md). Eine Windows-Authenticode-Signatur ist nicht enthalten;
Windows SmartScreen kann bei nicht signierten Downloads warnen.

## Automatischer Windows-Build

Der Workflow `Windows installer build` baut die geprüfte Quellversion mit Python 3.12 und Inno Setup auf Windows. Das Artefakt enthält Setup, `build_info.json` und `SHA256SUMS.txt`; es bleibt zunächst 14 Tage als CI-Artefakt verfügbar und wird nicht automatisch veröffentlicht. Die PR-Version ist ein Test-Build, kein Release. Im eigenständigen Checkout wird das mitgelieferte Schnellstart-Handbuch eingebettet, im Sammlungs-Checkout bevorzugt das ausführliche Handbuch. Windows-GUI- und Ingame-Abnahme bleiben erforderlich.

## Manueller Release-Entwurf über GitHub Actions

Diese Option ist für Maintainer gedacht. Pushes, Pull Requests und normale
manuelle Builds bleiben schreibgeschützt. Ein Build veröffentlicht **niemals**
automatisch eine Version.

1. Änderungen mergen und die für den Hauptbranch relevanten CI-Prüfungen
   abwarten. Die deklarierte Version in `app_build_info.py` muss stimmen.
2. Unter [Actions → Windows installer build](https://github.com/Deathby-Snusnu/RPTextStudio/actions/workflows/windows-installer.yml)
   auf **Run workflow** klicken; Branch `main` wählen.
3. `prepare_draft_release` aktivieren und bei `release_version` die exakte
   numerische Quellversion ohne vorangestelltes `v` eintragen (für die Release-Vorbereitung `2.6.2`).
   Ohne aktivierte Option entsteht nur das normale CI-Artefakt.
4. Der Workflow baut und testet den Stand des ausgewählten Commits. Erst
   danach lädt der gesonderte Draft-Job das Artefakt aus demselben Lauf und
   prüft erneut Version, Commit, die drei erwarteten Dateien und SHA-256.
   Dabei darf weder der gewünschte Tag noch ein Release/Entwurf mit dieser
   Version bereits existieren. Netzwerk- oder API-Fehler brechen ab.
5. Unter [Releases](https://github.com/Deathby-Snusnu/RPTextStudio/releases)
   erscheint ein **unveröffentlichter Entwurf** mit dem Setup, `build_info.json`
   und `SHA256SUMS.txt`. Bei Uploadfehlern kann ein unvollständiger Entwurf
   zurückbleiben; nicht veröffentlichen und manuell prüfen/bereinigen. Der
   Workflow überschreibt weder vorhandene Entwürfe noch Tags.
6. Den Setup-Download mit dem Hash vergleichen, Versionsangabe und Commit
   im Programm prüfen und die oben dokumentierte Windows-Abnahme durchführen.
   Den [Praxistest der RPAddOns](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/docs/GESAMTINTEGRATION.md#manuelle-abnahme-am-wow-client-noch-offen)
   sowie die [Abnahme der KI-Charakterwerkstatt](docs/ai-character-workshop.md#release-abnahme)
   durchführen und deren Ergebnisse festhalten.
7. Das überprüfte Paket mit dem vorhandenen lokalen privaten Schlüssel
   signieren, wie in [UPDATE-SIGNING.md](UPDATE-SIGNING.md) beschrieben.
   Die zwei Signaturdateien zusätzlich in denselben Entwurf hochladen.
   Für 2.6.2 alle fünf Assets, Versions-/Commit-Zuordnung, die
   [Release-Notizen](docs/releases/2.6.2-notes.md) und die
   [Abnahmecheckliste](docs/releases/2.6.2-checklist.md) prüfen.
   Erst nach der manuellen Freigabe den Entwurf veröffentlichen; bis dahin
   bleibt die bisherige veröffentlichte Version unverändert.

Der Hash bestätigt Integrität der heruntergeladenen Datei, ersetzt jedoch
keine Codesignatur. Unter Windows lässt sich das heruntergeladene Setup
beispielsweise mit `Get-FileHash .\RPTextStudio-Setup-2.6.2.exe -Algorithm SHA256`
prüfen und mit `SHA256SUMS.txt` vergleichen. Der Workflow verändert weder
installierte AddOns noch lokale Charakterdaten. Er veröffentlicht niemals
automatisch. Die ab 2.6.2 enthaltene App-Updatefunktion erfordert für den
Installer-Start ein neueres, gültig signiertes Release und ausdrückliche
Zustimmung; von 2.6.1 aus wird 2.6.2 noch manuell installiert.
