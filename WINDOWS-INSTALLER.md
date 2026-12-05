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
Setup das Installationspaket unter `installer-dist`. Ein neuer Build des
aktuellen Quellstands würde `RPTextStudio-Setup-1.0.0.exe` heißen; die Version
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
- WoW-Clients, AddOns, Projektordner und Backups bleiben grundsätzlich außerhalb des Setups und werden nicht verändert
- Erneute Installation mit derselben `AppId` ist als Upgrade desselben Programms vorgesehen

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
Release auf Windows getestet werden. Der Installer bringt keine automatische
Aktualisierung aus GitHub mit. Eine Code-Signatur ist nicht enthalten;
Windows SmartScreen kann bei nicht signierten Downloads warnen.

## Automatischer Windows-Build

Der Workflow `Windows installer build` baut die geprüfte Quellversion mit Python 3.12 und Inno Setup auf Windows. Das Artefakt enthält Setup, `build_info.json` und `SHA256SUMS.txt`; es wird nicht automatisch veröffentlicht. Die PR-Version ist ein Test-Build, kein Release. Im eigenständigen Checkout wird das mitgelieferte Schnellstart-Handbuch eingebettet, im Sammlungs-Checkout bevorzugt das ausführliche Handbuch. Windows-GUI- und Ingame-Abnahme bleiben erforderlich.
