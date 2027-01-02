# RPTextStudio – Abnahme der Anwenderbereiche U01–U08

Stand: 02.01.2027. **Interner Entwicklungsstand, kein Release.**
Die Aufgabenbereiche und A01 sind gemergt; die praktische Abnahme bleibt offen.
PR [#112](https://github.com/Deathby-Snusnu/RPTextStudio/pull/112) enthält
U08, und alle sechs Workflows des finalen PR-Commits
`c409b95fc2bf3788565e78bc121a68980be4fe54` sind erfolgreich.
Der [Windows-Workflow](https://github.com/Deathby-Snusnu/RPTextStudio/actions/runs/52886021127)
baute auch ein CI-Setup. Das ist **nicht** der veröffentlichte und signierte
2.6.2-Installer. Die Versionsnummer des Entwicklungsstands ist noch unverändert.

## A. Reproduzierbare technische Vorprüfung (A01)

PR [#113](https://github.com/Deathby-Snusnu/RPTextStudio/pull/113) wurde
gemergt. Alle sieben Workflows von
`1b0987f037984aedb9ec36a7e949e45fcf0d234d` waren erfolgreich, darunter
der [Windows-Workflow 53073984324](https://github.com/Deathby-Snusnu/RPTextStudio/actions/runs/53073984324)
mit dem bestandenen neuen GUI-Regressionstest und dem Vorschauartefakt
[RPTextStudio-UX-Vorschau](https://github.com/Deathby-Snusnu/RPTextStudio/actions/runs/53073984324/artifacts/18374993629).
Die anschließende Bildsichtung (A02a) zeigte jedoch zwei Abnahmehindernisse:

| Befund | Nachweis aus A01 | Korrektur (A02a) |
| --- | --- | --- |
| UI-02a: Fenster zu breit | Alle 18 PNGs und Manifest-Einträge: 1944 Pixel/Widget-Einheiten Breite, statt 1320 bzw. 1024; Höhe wie angefordert. | Editor-, Charakter-, eingebetteten AddOn-Bereich und Seitenleiste scrollbar kapseln, lange Gruppen auf mehrere Zeilen verteilen. Keine Verkleinerung der Schrift oder Abschneiden von Buttons erzwingen. |
| UI-02b: Schrift unlesbar | Alle 18 PNGs zeigen Kästchen statt lesbarer Buchstaben; vollständiger Text-/Kontrast-/Umbruchcheck daher nicht möglich. | Bildstrecke mit Qt-Plattform `windows` (native Font-Engine), Glyphentest für DE/EN/FR-Zeichen, Plattform/Schrift im Manifest protokollieren. Kein Rückschluss auf die Schrift der installierten App aus dem fehlerhaften Offscreen-Artefakt. |

### A02b – erneute Bildsichtung (01.01.2027)

PR [#114](https://github.com/Deathby-Snusnu/RPTextStudio/pull/114) ist gemergt.
Alle sieben Workflows des finalen PR-Commits
`ef1b2b3acedf403e69c6c444752b20fc13626d28` waren erfolgreich. Die
[Windows-Bildstrecke 53079116302](https://github.com/Deathby-Snusnu/RPTextStudio/actions/runs/53079116302/artifacts/18377557274)
wurde heruntergeladen und alle 18 PNGs bei beiden Größen gesichtet.

| Prüfkriterium | Befund |
| --- | --- |
| UI-02a: Fenstergröße | Bestanden: alle 18 Widget- und Bildgrößen exakt 1320 × 800 bzw. 1024 × 768, DPR 1; alle protokollierten horizontalen QScrollArea-Bereiche 0. |
| UI-02b: Schrift | Bestanden für diese Bildstrecke: native Qt-Plattform windows, Segoe UI, Glyphentest bestanden, lesbare Beschriftungen mit Umlauten. |
| Startseite, AddOns, Charaktere, KI-Werkstatt, Einstellungen | Navigation und sichtbare Kernaktionen lesbar; vertikaler Scrollweg für weitere Inhalte. Bedienung und Fokus noch praktisch prüfen. |
| UI-02c: RP-Texte, Übersetzungen, Simulator, Sichern | Tabellen nehmen bei wenigen Testzeilen viel Höhe ein; wichtige Aktionen/Detailvorschauen stehen teils unterhalb des sichtbaren Ausschnitts. Bei Sprache/Bereich/Datum sind einzelne Tabellenzellen unnötig gekürzt. |

A02b verbessert die Platzverteilung im gemeinsamen Charakter-Arbeitsbereich:
nur die aktive Seite bestimmt dessen bevorzugte Größe; Tabellen haben eine
kompakte, zeilenabhängige Größenempfehlung und bleiben scrollbar und größenveränderlich.
Textpool- und Übersetzungsaktionen stehen vor der Tabelle, Spalten erhalten
Schrift-/Stilreserve und vollständige Tooltips. Die bestehenden Seiteninstanzen,
Zielauswahl, Dialoge und Schreib-/Freigabewege bleiben erhalten.
Der nächste Windows-Lauf muss die Verbesserung bestätigen; die 18
Vorschauen erneut bewerten. Der erweiterte Regressionstest prüft die
vollständige Scroll-Erreichbarkeit ausgewählter realer Aktionsbuttons in
beiden Fenstergrößen (auch verschachtelte Scrollbereiche) und protokolliert
deren initiale Sichtbarkeit sowie Erreichbarkeit. Die Scrollpositionen werden
vor der Bildaufnahme wiederhergestellt. Das ersetzt keine Tastatur-, DPI-,
Dialog- oder praktische Testabnahme.

### A02c – technisches Ergebnis und Übergabe zur Praxis (01.01.2027)

PR [#115](https://github.com/Deathby-Snusnu/RPTextStudio/pull/115) ist gemergt.
Alle sechs Workflows des finalen PR-Commits
`f73bdd01682fae120a163ddf3694930e73d8f617` sind erfolgreich; der optionale
Draft-Release-Job wurde erwartungsgemäß übersprungen.
Die [Windows-Bildstrecke 53081456483](https://github.com/Deathby-Snusnu/RPTextStudio/actions/runs/53081456483/artifacts/18377949438)
wurde heruntergeladen, das ZIP stimmt mit dem GitHub-SHA256-Digest überein,
und alle 18 PNGs und Manifest-Einträge wurden erneut geprüft.

| Kriterium | Ergebnis |
| --- | --- |
| Größen, Schrift, horizontale Arbeitsbereich-Scrollwege | 18/18 Widget-/Bildgrößen exakt, DPR 1; Segoe UI, Glyphentest bestanden; alle protokollierten horizontalen QScrollArea-Bereiche 0. |
| RP-Texte und Übersetzungen | Hauptaktionen bei beiden Größen direkt sichtbar, Sprach-/Bereichsbezeichnungen vollständig dargestellt; Textvorschau per vertikalem Scrollen vollständig erreichbar zu prüfen. |
| Übrige Seiten | Lesbare Überschriften, Bedienelemente und Daten; weiterhin vorgesehene vertikale Scrollwege, auch in der KI-Werkstatt, im Simulator und bei Sicherungen. |
| Protokollierte Aktionsprüfungen | 42/42 vollständig in den sichtbaren Bereich scrollbar; 32/42 bereits initial sichtbar (je geprüfter Aktion und Größe). Die verbleibenden zehn betreffen Sammlungswerkstatt, Simulator und Sicherungswiederherstellung. |
| Nicht abgedeckt | Keine vollständige Prüfung aller Dialoge, bedingter Aktionen (z. B. Übersetzungsarbeitsstand), langer realer Datenbestände, DPI-Skalierung, Tastatur-/Mausbedienung oder tatsächlicher Spielausgabe. |

UI-02a/UI-02b und die technischen Kriterien für UI-02c sind damit an diesem
synthetischen Windows-Stand ausreichend bestätigt, um in die praktische
Abnahme überzugehen. Die übrigen vertikalen Scrollwege werden nicht als
Barrierefreiheitsnachweis gewertet; Nutzerfeedback entscheidet über weitere
Layoutkorrekturen. **Keine weitere Layoutänderung ohne konkreten Praxisbefund.**
Die reale Windows-Abnahme ist offen; keine Freigabe und kein neues Release.

Für einen reproduzierbaren manuellen Einstieg erzeugt das Entwicklerskript
`dev_ux_fixture.py` einen neuen temporären Testbestand mit denselben zwei
Clients, vier künstlichen Figuren und einer Sicherung wie in der CI.
Es liest keine Produktionsdaten, konfiguriert Studio nicht und startet kein
WoW. Der normale Programmstart bleibt nicht sandboxed; deshalb in einer
isolierten Windows-VM bzw. einem getrennten Testbenutzer ohne Zugriff auf
Produktionsdaten arbeiten. Der [Windows-Kurztest](ux-kurztest.md) beschreibt
den Start, konkrete Soll-Ergebnisse und ein Rückmeldeprotokoll. Die
vollständige Prüfliste in Abschnitt B bleibt maßgeblich.

Der Windows-Workflow führt den bereichsübergreifenden Test
`tests/test_user_workspace_acceptance.py` aus. Zwei künstliche WoW-Verzeichnisse
mit gleichnamigen Figuren in unterschiedlichen Accounts/Realms, getrennten
RP-Texten, Profilen, Bezugspersonen, Sprachpools und einer Testsicherung
ermöglichen eine Prüfung ohne echten WoW-Client, echten Zugangsdaten oder
Produktionsdaten. Leere WoW-Programmdateien dienen ausschließlich als
Erkennungsmarker und werden **niemals ausgeführt**.

Der Test kontrolliert:

- Gemeinsame Navigation U01–U08, lokale AddOn-Inspektion und ausdrückliche
  Übergabe des ausgewählten WoW-Clients in den Charakter-Arbeitsbereich.
- Exakte Auswahl von Client, Account, Realm, Charakter und AddOn; keine
  stillschweigende Ersatzwahl bei entferntem Charakter; keine alten Daten
  nach Wechsel zu einem gleichnamigen Charakter/anderen Client.
- Lokale Profilanzeige, manuelle Textvorschau, KI-/Übersetzungsbereitschaft,
  Simulator mit Zielnamen und Auswahl einer tatsächlich vorhandenen Sicherung.
- Unveränderte Test-Dateien und erhaltene ungespeicherte Expertenentwürfe.
  Python-Netzwerkverbindungen, Browseraufrufe und ungewollte KI-Dialoge
  werden abgefangen und sind im Test nicht zulässig. Keine echte
  KI-Anfrage, Installation, Änderung oder Wiederherstellung.

### Bildstrecke

Im erfolgreichen [Windows-Workflow](https://github.com/Deathby-Snusnu/RPTextStudio/actions/workflows/windows-installer.yml)
des **zu prüfenden** Commits das Artefakt **RPTextStudio-UX-Vorschau**
herunterladen. Es enthält 18 PNG-Dateien (Startseite und acht Anwenderbereiche
jeweils bei angeforderten 1320 × 800 und 1024 × 768 Widget-Einheiten) sowie
`manifest.json` mit Commit, Dateinamen, angeforderter und tatsächlicher
Widget-/Bildgröße, Geräte-Pixelverhältnis (DPR), Qt-Plattform,
Schriftfamilie/Glyphenprüfung, Scrollbereiche und ausgewählte Aktionsprüfungen. Die erfasste Widget-Größe
muss der Anforderung entsprechen; Bildpixel dürfen sich durch DPR
unterscheiden. Fehlende Glyphen oder abweichende Widget-Größen lassen den
Test fehlschlagen. Vorhandene PNGs, vollständiges Manifest und grüne CI
**beweisen keine visuelle Abnahme**. Inhalte sind ausschließlich
Testdaten und temporäre Pfade des Test-Runners.

Abnahme der Bilder: je Seite Überschriften, Bedienelemente, lesbare Tabellen,
Zeilenumbrüche, sichtbare Aktionen, Scrollmöglichkeiten und Statusmeldungen
prüfen. Horizontale Scrollwege, Fokus und erreichbare Buttons besonders beachten;
auch bei passender Fenstergröße bleibt der Inhalt zu prüfen. Auf echtem Windows zusätzlich
Tastaturfokus, Hoch-DPI-Skalierung und gewünschte Farbschemata prüfen.

### Quellcode lokal unter Windows prüfen (optional Entwicklerweg)

In einem **separaten** Checkout des konkret zu prüfenden Commits mit Python
3.12 und PowerShell, nicht in der installierten Produktionsversion:

```powershell
git rev-parse HEAD
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:QT_QPA_PLATFORM = "windows"  # native Qt-Schrift unter Windows
$env:RPTEXTSTUDIO_UX_COMMIT = (git rev-parse HEAD).Trim()
$env:RPTEXTSTUDIO_UX_CAPTURE_DIR = Join-Path $env:TEMP ("RPTextStudio-UX-" + [guid]::NewGuid())
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_user_workspace_acceptance.py -v
$env:RPTEXTSTUDIO_UX_CAPTURE_DIR
Remove-Item Env:QT_QPA_PLATFORM, Env:RPTEXTSTUDIO_UX_COMMIT, Env:RPTEXTSTUDIO_UX_CAPTURE_DIR
```

Der letzte Befehl entfernt nur die drei Prozess-Umgebungsvariablen, **nicht**
die Bilddateien. Der Test muss mit installiertem PySide6 tatsächlich laufen;
übersprungene GUI-Tests gelten nicht als bestanden. Die neue Bildstrecke kann
in dem ausgegebenen temporären Ordner angesehen werden. Sie wird mit
QWidget.grab erzeugt, nicht als Screenshot des persönlichen Desktops. Das Ausgangsverzeichnis
muss eindeutig sein; bestehende Screenshots werden nicht überschrieben.

## B. Praktische Windows-Abnahme

### Vorbereitung und Protokoll

Für einen schnellen Einstieg siehe [Windows-Kurztest](ux-kurztest.md).

- [ ] Datum, exakter Git-Commit/Build, Testsystem (Windows-Version, Auflösung,
      Anzeigeskalierung) und Tester notieren. Keine persönlichen Pfade,
      Zugangsdaten oder Rohkopien von SavedVariables veröffentlichen.
- [ ] Separaten Testbenutzer/VM und einen gesicherten Testbestand verwenden.
      Ein bestehendes produktives 2.6.2 **nicht** mit dem gleichnamigen,
      unveröffentlichten CI-Setup überschreiben. Entwickler können den
      geprüften Quellstand im isolierten Checkout über
      `.\.venv\Scripts\python.exe main.py` starten. Ein eigenständiger
      Setup-/Upgrade-Test erfolgt erst mit eindeutig identifiziertem Testpaket.
- [ ] Für Schreibtests nur geklonte Testordner bzw. ausdrücklich ausgewählte
      Testcharaktere verwenden. Originale sichern. Ein laufender WoW-Client
      darf nur für einen bewusst geplanten Schreibschutztest verwendet werden.
      Keine kostenpflichtigen KI-Anfragen ohne eigene Freigabe.
- [ ] Je Fall „bestanden“, „Fehler“ oder „nicht geprüft“ dokumentieren.
      Nicht ausgeführte Netzwerk-/KI-/Installerprüfungen niemals abhaken.

### B1. Acht Arbeitsbereiche und übergreifende Bedienung

| ID | Handlung im Testbestand | Erwartetes Ergebnis |
| --- | --- | --- |
| U01 | AddOn-Bestand bei zwei Installationen ansehen, Filter wechseln und zu Charakteren wechseln; optional ausdrücklich GitHub-Abgleich/Installationsvorschau prüfen, vor Ausführung abbrechen | Keine ungefragte Suche im Netz/Installation; richtige Zielinstallation; laufender AddOn-Vorgang blockiert Ansichtswechsel |
| U02 | Gleichnamige Figuren in verschiedenen Realms/Accounts auswählen, Testprofil und Kontakt öffnen, Abbruch und gezieltes Speichern erproben | Eindeutige Identität; Daten anderer Figuren unverändert; Kontakte nicht automatisch für KI aktiv |
| U03 | DE-/EN-/FR- und Bereichsfilter, Schlüssel-/Textsuche, Vorschau; Testpool ändern, Abbruch, bestätigtes Speichern und Priorität prüfen | Nur ausgewählte Datei und Pool; Altbestand geschützt; alte Datei gesichert; bei laufendem WoW oder geändertem Snapshot Speicherung blockiert |
| U04 | Einzelentwurf/fehlende Pools/Überarbeitung vorbereiten, Sprach- und Zielvorgabe prüfen; bestehenden Testarbeitsstand öffnen und abbrechen | Keine Anfrage beim Öffnen, keine ungewollt markierten Pools, Freigabe und Kostenhinweis; keine ungefragte Übernahme |
| U05 | DE→EN und EN→FR wählen, vorhandene und fehlende Zielpools ansehen; fehlende Übersetzung vorbereiten und abbrechen | Vorhandene persönliche Sprachpools bleiben erhalten, uneindeutige Quellen und inkompatible Platzhalter werden nicht als sichere Ziele angeboten |
| U06 | Persönlich/Standard wählen, Zielnamen setzen, einzelne und zufällige Varianten testen; bei belegter Priorität 0/100 testen | Platzhalter korrekt, keine Textdatei geändert; gewichtete Tests nachvollziehbar und klar als Modell gekennzeichnet; keine WoW-Laufzeitbehauptung |
| U07 | Testpaketbestand auswählen und exportieren, Import prüfen/abbrechen; Sammlung mit fehlenden Pools testen, vorhandene Sicherung explizit auswählen und in Testkopie wiederherstellen | Kein automatischer Import; keine neuen SavedVariables; Vorschau, Konfliktprüfung, neue Sicherung; nur lokalisierte persönliche Pools bei Wiederherstellung |
| U08 | KI-Einstellungen/Handbuch/Diagnose/Feedback/Unterstützung/Update-Dialog öffnen und jeweils abbrechen oder rein lokal prüfen; bei Bedarf ausdrücklich Metadaten abfragen | Übersicht startet keine Anfrage, Feedback nur Entwurf, Browserlinks erst auf Klick; Zugangsdaten fehlen in Diagnose/Feedback; bestehende Update-Sicherheit bleibt |
| UI-01 | Anwender-/Expertenansicht mehrfach wechseln, Quellenentwurf öffnen, ändern, nicht speichern, zurückkehren; Programm ohne Entwurf neu starten | Editorinstanz/Entwurf erhalten, Quellaktionen in Anwenderansicht gesperrt, ausdrückliche Ansicht lokal gemerkt |
| UI-02 | Alle Seiten auf 1920 × 1080 und kompakterem Bildschirm prüfen; Windows-Skalierung 100 %, 125 %, 150 %, ggf. 200 %; Tab/Shift+Tab, Leertaste auf fokussierter Schaltfläche, Enter in Texteditor/Dialog, Escape, F1 | Aktionen erreichbar, kein unfreiwilliges Abschneiden oder blockierter Dialog; sinnvolle Fokusfolge, übersichtliche Statusmeldungen und Darstellung |
| UI-03 | Testcharakter entfernen/umbenennen, Installation wechseln, erneut laden; danach andere gleichnamige Figur ausdrücklich wählen | Keine automatische Ersatzwahl; alte Vorschau/Backup-Auswahl wird nicht auf neues Ziel übertragen |

### Rückmeldung aus der praktischen Abnahme (01.01.2027)

- U01: Lokale Übersicht des künstlichen Testclients A zeigt RPChatMod
  0.7.9/16001, ein installiertes und zehn fehlende AddOns. Kein Online-Abgleich.
- U02: Testprofil Arko Testbart und Bezugsperson Fiora Testfreundin lokal
  angelegt und angezeigt; keine aktive KI-Auswahl.
- U03: Gleichnamige Figuren aus Konto-A/Realm-A und Konto-B/Realm-B zeigen
  in der Bearbeitung unterschiedliche Texte (Alpha/Beta), mit jeweils korrekter
  Zielidentität. Bestätigtes Schreiben und übrige Sicherheitsfälle bleiben offen.
- UI-02d: Der persönliche Textpool-Dialog zeigte den englischen Standardbutton
  „Cancel“ neben „Änderungsvorschau…“. Korrektur: zentrale deutsche Qt-Übersetzung
  für beide Ansichten; Qt-eigene Datei-/Ordnerdialoge, unabhängig von der
  Betriebssystemsprache. Keine Änderung der RP-Textsprachen. Windows-CI prüft
  Standardbuttons, Abbruch des gemeldeten Dialogs und die eingebettete Sprachdatei.
  Praktisch erneut öffnen und Abbrechen, Ja/Nein sowie Speicher-/Dateidialoge
  kontrollieren. Die praktische Freigabe bleibt offen.

### Fortsetzung des lokalen Kurztests (01.01.2027, nach PR #117)

- U04: KI-Textwerkstatt zeigt Profil und drei deutsche persönliche Pools.
  Einzelentwurf und ausdrückliche Auswahl/Abwahl einer Bezugsperson geprüft.
  Fehlende französische Pools und Überarbeitung vorhandener deutscher Pools
  korrekt gefiltert, keine automatische Auswahl. Lokale Anfragevorschau für
  einen französischen Pool mit vier Vorschlägen zeigt Nutzdaten und
  Kostenhinweis (Modellpreis nicht hinterlegt); abgebrochen, keine Anfrage
  abgeschickt. Tatsächlicher KI-Lauf und Wiederaufnahme bleiben offen.
- U05: DE → EN: AGREE/Gruppe bereits vorhanden; AGREE/Ziel und THANK/Gruppe
  fehlen und sind die einzigen angebotenen Zielpools. Kein Pool vorausgewählt.
  Tatsächliche Übersetzung/Speicherung nicht durchgeführt.
- U06: Persönliche Vorschau für AGREE/Ziel ergab „Alpha grüßt Testziel“,
  Quelle persönlich, Platzhalter umgesetzt. Keine reale Spielausgabe getestet.
- U07: Eine Sicherung bei Alpha erkannt, bei Beta keine angezeigt und
  Wiederherstellung deaktiviert. Vorschau bei Alpha: vier ersetzte Pools,
  keine neuen/entfernten Pools; Einstellungen und Altbestand im Diff
  unverändert. Ohne Bestätigung Speichern gesperrt; Abbruch statt Wiederherstellung.
- U08: Übersicht lokal; Zugang nicht geprüft, kein Release-Abgleich in der
  Sitzung. Handbuch, Diagnose und Feedback-Entwurf laut Tester positiv;
  keine echte Übermittlung/Update-Abfrage im Kurztest.
- UI-02d: PR #117 gemergt; 6/6 PR- und 6/6 Main-Workflows erfolgreich.
  Deutsche KI-Titel und „Abbrechen“ sichtbar. Vollständige sprachliche
  Praxisprüfung einschließlich der Datei-/Speicherdialoge bleibt offen.
- UI-02e: Fortschrittsanzeige zeigte vor dem Start „0/1 Anfragen“ trotz
  leerer Auswahl; Einzahl im Versandbutton fehlerhaft. Korrektur: neutraler
  Leerlauftext und korrekte Einzahl/Mehrzahl in Auswahl, Vorschau und Fortschritt.
- UI-02f: Wiederherstellungs-Diff ist bei einzeiligen Lua-Dateien für
  Anwender schwer lesbar. Ergänzt: schreibgeschützter Textvergleich pro
  geändertem lokalisiertem Pool (Sprache, Schlüssel, Kontext, Änderung,
  Vorher/Nachher); unveränderte Pools ausgeblendet. Technischer Lua-Diff im
  zweiten Reiter vollständig verfügbar. Speicherfreigabe und geprüfter Plan
  unverändert. UI-02e/UI-02f nach Implementierung praktisch erneut prüfen.

Erster lokaler Durchlauf durch U01–U08 abgeschlossen, jedoch keine vollständige
Abnahme: Testclient B, bestätigte Speicher-/Import-/Wiederherstellungsfälle,
Konflikt- und Prozessprüfungen, Tastatur-/Skalierungstests sowie echte
WoW-/KI-/Update-Prüfungen nicht vollständig ausgeführt. Kein Release.

### Weitere praktische Nachprüfung (01.01.2027, nach PR #118)

PR #118 gemergt (Main-Commit `c4d02b0fda1996ba26d5a6ab51c79985e7f47002`);
6/6 PR- und 6/6 Main-Workflows erfolgreich. Die folgenden Einzelbefunde
stammen aus der Windows-Quellcode-Ansicht mit den künstlichen
Testinstallationen A/B, nicht aus einem installierten Release. Der Tester
reichte im Anschluss an die Nachprüfung am 01.01.2027 folgende Angaben nach:

- Lokaler Checkout: `git rev-parse HEAD` =
  `c4d02b0fda1996ba26d5a6ab51c79985e7f47002` (Merge-Stand von PR #118).
  `git status --short` ohne Ausgabe (keine lokalen Änderungen bei der Kontrolle).
- Betriebssystem: Windows 10 Pro, Version 22H2, Build 19045.7943
  (`CurrentBuild` 19045, `UBR` 7943), nachträglich durch die lokale
  PowerShell-Abfrage der Windows-Versionsinformationen bestätigt.
- Testanzeige: 1920 × 1080 Pixel, Windows-Anzeigeskalierung 100 %,
  Querformat; durch Anzeigeeinstellungen belegt.
- Anwendung: RPTextStudio 2.6.2 · Quellcode, kein installiertes Release.

Die Angaben wurden nachträglich bestätigt; weitere Auflösungen und
Skalierungsstufen sind damit nicht praktisch abgenommen.

| Fall | Praktisches Ergebnis |
| --- | --- |
| UI-02e | Bestanden: vor der Auswahl und ohne gestarteten Lauf neutraler Status „Kein Lauf gestartet“. Singular-/Plural-Korrektur durch CI abgedeckt, nicht erneut manuell geprüft. |
| UI-02f | Bestanden: vier geänderte Alpha-Pools in der Wiederherstellungsvorschau, lesbarer Vorher-/Nachher-Vergleich (z. B. „Alpha stimmt zu“ → „Frueher stimmt zu“), technischer Lua-Diff weiterhin erreichbar. Ohne Checkbox keine Speicherfreigabe. |
| U03 / UI-03, Zieltrennung | Bestanden für den Installations- und Charakterwechsel: Test-A, Konto-A/Realm-A = Alpha; Test-A, Konto-B/Realm-B = Beta; Test-B, Konto-A/Realm-A = Gamma; Test-B, Konto-B/Realm-B = Delta. Jeweils eigener AGREE/Ziel-Text bei gleichem Charakternamen. Entfernen/Umbenennen einer Figur noch nicht praktisch geprüft. |
| U03, bestätigtes Schreiben | Bestanden: Test-A/Beta, AGREE/Ziel (deDE) von „Beta grüßt %s“ zu „Beta-Test grüßt %s“ geändert. Vorschau zeigt richtige Zieldatei und Pool; Speichererfolg mit eindeutiger Sicherung (313 Bytes); geänderter Text danach sichtbar. |
| U07, Wiederherstellung | Bestanden: gerade erzeugte Beta-Sicherung ausgewählt; 0 neue, 1 ersetzter, 0 entfernte Pools. Nach Bestätigung Erfolg, zweite Sicherung (327 Bytes) vorhanden, ursprünglicher Beta-Text wieder sichtbar. |
| U07, Sammlungsexport und Import ohne Änderungen | Bestanden: lokalisierte Beta-Pools als JSON exportiert; laut Exportdialog ohne Altbestand/Charakteridentität. Alpha-Import „nur fehlende Pools“ meldet 0 neue, ersetzte oder entfernte Pools, 4 vorhandene übersprungen; keine Dateiänderung. |
| U07, fehlenden Pool importieren | Bestanden: französischer Beta-Pool AGREE/Ziel („Beta salue %s“) erstellt, exportiert, in Alpha importiert. Vergleich: 1 neu, 0 ersetzt, 0 entfernt, 4 übersprungen; Hinweis auf neu hinzugekommenen Platzhalter. Danach neuer FR-Pool sichtbar, deutscher Alpha-Zieltext unverändert; 5 lokalisierte Pools und 1 Alt-Pool angezeigt. |
| U03, externer Dateikonflikt | Bestanden für die Ablehnung: bei bereits offener Alpha-Änderungsvorschau die künstliche Lua-Datei extern um einen Testkommentar ergänzt. Speicherversuch meldet „Datei wurde seit der Vorschau geändert. Bitte neu einlesen.“ Die Oberfläche zeigt weiterhin „Alpha grüßt %s“. Erneutes Einlesen und unabhängiger Dateibytevergleich nach dem Konflikt sind nicht protokolliert. |

Damit sind die gezielten lokalen Schreib-, Sicherungs-, Wiederherstellungs-,
Import- und Konfliktfälle nachvollziehbar geprüft. Keine Aussage über die
Dateibytes aller anderen Figuren nach jedem Schreibvorgang. Kein echter
KI-Versand, keine produktiven Charakterdaten und kein Release in dieser Runde.

Weiter offen: praktische Prüfung der laufenden WoW-Prozesssperre, weiterer
Schreibfälle (u. a. Priorität und Löschen), explizit ersetzender Import und
Charakterpaket, Restfälle UI-03, Umschalten der Expertenansicht mit Entwurf,
kompakte Fenster, Anzeigeskalierung, Tastatur-/Sprachdialogprüfung, echte
KI-/WoW-/Update-/Installer-Abnahme. Die vollständige Freigabe bleibt offen.

### A02g – Weitere praktische Befunde (01.01.2027)

Fortsetzung mit demselben künstlichen Testbestand in RPTextStudio 2.6.2 ·
Quellcode. Der Tester hat die Angaben im Anschluss an die Testfälle am
01.01.2027 erneut nachgereicht und den unveränderten Quellstand während der
Tests ausdrücklich bestätigt:

- Lokaler Checkout: `git rev-parse HEAD` =
  `90593817f9d4a6c95f1af13a319e2920d35a3556` (Merge-Stand von PR #120).
  `git status --short` ohne Ausgabe.
- Windows 10 Pro, Version 22H2, Build 19045.7943, wie in A02f.
- Bildschirmauflösung 1920 × 1080, Anzeigeskalierung 100 %; die
  Fenstergröße wurde zwischen den Beobachtungen variiert.

Damit sind die einzelnen Prozesssperren- und Paketfälle mit ihrer
Testumgebung dokumentiert; die neue UI-02g-Korrektur ist nicht Bestandteil
dieses getesteten Commits und separat nachzuprüfen.

| Fall | Praktische Beobachtung |
| --- | --- |
| U03, Prozesssperre bei laufendem WoW | Auf Test-A/Alpha die Änderungsvorschau für AGREE/Ziel geöffnet und im kontrollierten Negativtest trotz laufendem Client bestätigt. Die Anwendung meldet „WoW läuft noch. Bitte alle WoW-Clients vollständig beenden.“ und erkennt `Wow.exe` sowie `WowVoiceProxy.exe`. Nach erneutem Einlesen zeigt der deutsche Pool weiterhin „Alpha grüßt %s“. Kein unabhängiger Dateibytevergleich und keine Bestätigung der Anzahl der Sicherungen nach dem Versuch. |
| U07, Paketexport | Aus Test-A/Alpha exportiertes Paket enthält Profil Arko Testbart, eine Bezugsperson, fünf lokalisierte persönliche Pools (DE/EN/FR), Priorität 40 % und Ausgabesprache deDE. Dialoghinweis: keine Konto-/Pfadbindungen, API-Einstellungen, aktiven KI-Kontaktauswahlen oder sprachunabhängiger Altbestand. |
| U07, Paketimport ohne Änderungen | Zunächst versehentlich dieselbe Installation und derselbe Charakter wie beim Export ausgewählt; Textimport „nur fehlende Pools hinzufügen“ meldet korrekt „Keine Änderung nötig“. Die richtige Installation war erst nach Schließen des Paketdialogs in der Hauptansicht eindeutig sichtbar. |
| U07, Paketimport auf zweite Installation | Test-B/Gamma (Konto-A/Realm-A), Textimport „nur fehlende Pools hinzufügen“: Vorschau zeigt richtige Zieldatei, 1 neuer FR-Pool, 0 ersetzt, 0 entfernt, 4 vorhandene übersprungen; „Beta salue %s“. Nach Bestätigung laut Tester deutscher Gamma-Text erhalten und französischer Pool vorhanden. |
| U07, Profil und Kontakte | Alle fünf Komponenten als „Geprüft“ angezeigt. In Test-B/Gamma sind lokal Profilfelder (Zwerg, Jäger, Hintergrundgeschichte, Persönlichkeit) und Fiora Testfreundin sichtbar, ohne aktive KI-Kontaktauswahl. Der RP-Name bleibt Pruefzwerg (Voreinstellung „RP-Name des Zielcharakters beibehalten“). Tatsächlich abweichende Priorität/Ausgabesprache ändern und expliziter RP-Namenswechsel nicht praktisch nachgewiesen. |
| UI-02g | Verbesserungsbedarf: Charakterpaket- und lokale Profil-/Kontaktprüfdialoge müssen identische Charakter-/Realm-/Kontonamen über mehrere Installationen eindeutig unterscheidbar machen. Ergänzt: vollständiger lokaler Installationspfad direkt unter der Identität, als Klartext mit Zeilenumbruch. Die SavedVariables-Vorschau enthält bereits den vollständigen Zielpfad. Neuer GUI-Regressionstest prüft zwei Installationen bei identischer restlicher Identität, Export-/Importanzeige, lokale Bestätigung und Pfadausschluss im portablen Paket. Praktische Nachprüfung der Ergänzung steht aus. |

Kein echter KI-Versand, keine Schreiboperation in einem produktiven
WoW-Verzeichnis aus RPTextStudio und kein Release. Weitere Schreib-/Transferfälle
(u. a. Löschen, Prioritäts-/Sprachwechsel, ersetzender Poolimport), UI-01, UI-02
und übrige UI-03-Fälle sowie gesonderte WoW-/KI-/Installer-Abnahme bleiben offen.

### A02h – Dialognachprüfung und Ansichtswechsel (01.01.2027)

Vor dem Start der Quellcode-Anwendung bestätigte der Tester den lokalen
Merge-Stand von PR #121 (`5deadb9c721343fbca7f7a2ad672e7b55fcb2fed`)
per `git pull --ff-only` und `git rev-parse HEAD`. Die nachfolgenden
Beobachtungen betreffen denselben künstlichen Testbestand. Alle sechs
Main-Workflows dieses Commits waren erfolgreich. Der unmittelbar
vorherige Lauf (A02g) nutzte Windows 10 Pro 22H2, Build 19045.7943,
1920 × 1080 bei 100 %; ein erneuter Nachweis von OS-/Anzeigeparametern und
`git status --short` für A02h ist noch nicht protokolliert.

| Fall | Praktische Beobachtung |
| --- | --- |
| UI-02g | Charakterpaket-Importdialog zeigt sichtbar Test-B neben Charakter, Realm und Konto; die separate lokale Profil-/Kontaktprüfung ist nicht erneut praktisch gesichtet. |
| UI-01, Entwurf | Tester bestätigt den erfolgreichen Wechsel zur Anwenderansicht und zurück; Screenshot der Expertenansicht zeigt „JAWOLL, %s!“ einschließlich Vorschau, Stern im Titel und einen geänderten Pool. Kein Speichern beauftragt; unabhängiger Dateibytevergleich nicht protokolliert. |
| UI-01, Präferenz | Tester bestätigt die Wiederherstellung der zuletzt gewählten Ansicht nach Neustarts. Beim Lauf mit ungespeichertem Entwurf traten wiederholt Qt-Warnungen auf; zwei weitere Starts ohne Warnung laut Konsolenausgabe. |
| UI-02h | `QWidget::setWindowModified: The window title does not contain a '[*]' placeholder`. Ursache: manuelles Anhängen des Sterns statt Qt-Platzhalter. Korrektur: Titel einmal mit `[*]` setzen, Änderungsstatus weiter durch `setWindowModified` steuern. Neuer GUI-Regressionstest prüft Titel, Änderungsstatus und Abwesenheit dieser Warnung bei Pool-/Zuordnungsänderungen und beiden Ansichten. Praktische Nachprüfung der Korrektur offen. |

Keine Änderung der Schreib-/Freigabepfade oder Startpräferenz. Kein KI-Versand
und kein Release. Die positiven UI-01-Funktionsbefunde ersetzen nicht die
vollständige Querschnittsabnahme; übrige Fälle bleiben offen.

### A02i – Sicherheits- und Transfernachprüfung (01.–02.01.2027)

Die nachfolgende Runde fand mit RPTextStudio 2.6.2 · Quellcode im
gleichen künstlichen Testbestand statt. Der Tester hat die Umgebung am
Ende der Runde ausdrücklich bestätigt:

- Lokaler Checkout vor dem Start und nach der Runde:
  `d4cbcc822e891d02b3302955e2bbffb6de52375a` (Merge-Stand von PR #122).
  `git pull --ff-only` meldete am Ende „Already up to date“;
  `git status --short` ohne Ausgabe. Unveränderter Quellstand während
  der Runde bestätigt.
- Windows 10 Pro, Version 22H2, Build 19045.7943.
- Bildschirmauflösung 1920 × 1080, Anzeigeskalierung 100 %; sowohl
  maximiertes als auch verkleinertes Anwendungsfenster verwendet.
- PR #122: 6/6 PR- und 6/6 Main-Workflows erfolgreich, einschließlich
  GUI-Regression im Windows-Workflow.

| Fall | Praktischer Befund |
| --- | --- |
| UI-02h, Warnungsnachprüfung | Nach Aktualisierung auf PR #122 und der Testanweisung (Entwurf, Ansichtswechsel und Verwerfen) enthält die zurückgemeldete PowerShell-Ausgabe nach Programmende keine frühere `setWindowModified`-Warnung. Eine erneute separate Aufnahme des sichtbaren Sternchens oder der einzelnen Umschaltschritte am korrigierten Stand liegt nicht vor; Titel und Qt-Änderungszustand sind per CI geprüft. |
| U03, Priorität ändern | Test-B/Gamma: Vorschau zeigt richtige Datei und ausschließlich `personalTextChance` 40 → 75. Speicherbestätigung mit neuer Sicherung; danach 75 % und weiterhin fünf lokalisierte persönliche Pools sowie ein Alt-Pool sichtbar. |
| U07, Priorität importieren | Denselben Gamma-Zielcharakter mit dem ursprünglichen Alpha-Paket (40 %) für die Komponente Textpriorität geprüft. Danach sind 40 % und unverändert fünf lokalisierte Pools sowie ein Alt-Pool sichtbar. |
| U07, Ausgabesprache importieren | Testkopie des Pakets mit `output_language` frFR statt deDE. Nur Komponente Ausgabesprache, Vorschau deDE → frFR, richtige Zieldatei, Speichern zunächst ohne Bestätigung gesperrt. Lua-Diff zeigt unveränderte Priorität und Texte. Nach erneutem Einlesen des **lokalen** Bestands (nicht nur der importierten JSON-Datei): frFR, 40 %, fünf lokalisierte Pools, Profil Pruefzwerg und eine Bezugsperson. |
| U07, ersetzender Sprachimport | Alpha-Paket auf Gamma, Modus „Gleichnamige Pools ersetzen“, Sprache deDE. Vorschau: 0 neu, 3 ersetzt (AGREE/Gruppe, AGREE/Ziel, THANK/Gruppe), 0 entfernt. Nach Übernahme bestätigt der Tester alle drei Kontrolltexte: DE AGREE/Ziel „Alpha grüßt %s“, EN AGREE/Gruppe „Gamma agrees“, FR AGREE/Ziel „Beta salue %s“. Weiterhin fünf lokalisierte Pools, ein Alt-Pool und 40 %. Der nachfolgende Lösch-Diff zeigt auch die übrigen ersetzten DE-Texte und unveränderte Ausgabesprache frFR. |
| U03, Altbestand schützen | Sprachunabhängigen Alt-Pool ausgewählt: Inhalt „Altbestand“ lesbar, Bearbeiten und Löschen deaktiviert, Kennzeichnung „nur lesbar“. |
| U03, gezielt löschen | Auf Gamma den deutschen AGREE/Ziel-Pool (statt des ursprünglich vorgesehenen FR-Pools) mit „Alpha grüßt %s“ ausgewählt. Vorschau 1 → 0 Texte mit Platzhalterhinweis; Lua-Diff zeigt gezielte Entfernung und unveränderte restliche Inhalte/Einstellungen. Danach vier lokalisierte Pools, der Alt-Pool und 40 % vorhanden; FR-Pool weiterhin gelistet. |
| U07, gelöschten Pool wiederherstellen | Neueste der acht Gamma-Sicherungen (390 Bytes) ausgewählt und geprüft. Vorschau: 1 neu, 0 ersetzt, 0 entfernt; DE AGREE/Ziel „Alpha grüßt %s“. Nach Bestätigung neun Sicherungen, darunter eine neue mit 365 Bytes; wieder fünf lokalisierte Pools plus ein Alt-Pool und 40 % sichtbar. |
| UI-03, umbenannter Charakter | Nur im Testbestand den Ordner Gamma (Test-B, Konto-A/Realm-A) vorübergehend umbenannt. „Neu einlesen“ zeigt den umbenannten Charakter als neue Auswahlmöglichkeit und Delta als anderen Charakter, wählt aber keinen automatisch. Texttabelle und Vorschau leer, Priorität ohne Wert, AddOn-Auswahl sowie Anlegen/Bearbeiten/Löschen/Prioritätsänderung deaktiviert. |
| UI-03, Gegenprobe | Delta (Test-B, Konto-B/Realm-B) ausdrücklich ausgewählt: eigener DE AGREE/Ziel-Text „Delta grüßt %s“, vier lokalisierte Pools, ein Alt-Pool, 40 %. Sicherungsseite meldet keine RPTextStudio-Sicherungen für Delta; die neun Gamma-Sicherungen sind nicht sichtbar und Wiederherstellen ist deaktiviert. |

Damit sind die aufgeführten gezielten Schreib-, Transfer-, Rücksicherungs-
und Zieltrennungsfälle einschließlich Umbenennung praktisch positiv
nachvollzogen. Kein vollständiger Dateibytevergleich sämtlicher Figuren
oder Sicherungsinhalte, keine Simulation einer tatsächlichen Löschung
des Charakterordners und kein erneuter Nachweis einer zuvor aktiv
ausgewählten Sicherung beim Verschwinden der Figur. Kein produktiver
Schreibvorgang, kein echter KI-Aufruf und kein Release.

Weitere praktische Abnahme bleibt offen: lokale Profil-/Kontakt-Prüfdialoge
mit vollständigem Installationspfad, expliziter RP-Namenswechsel, zusätzliche
Ziel-/Schreibvarianten, kompakte Fenster (insbesondere 1024 × 768), weitere
Windows-Skalierungsstufen, Tastatur/Fokus sowie vollständige Dialog- und
Sprachprüfung. Echte KI-/WoW-/Update-/Installer-Prüfungen separat freigeben.

### A02j – lokale Paketkomponenten, kompaktes Fenster und Tastatur (02.01.2027)

Ergänzende manuelle Prüfungen mit RPTextStudio 2.6.2 · Quellcode und dem
künstlichen Testbestand. Nachgereichte Bestätigung (PR #124, 02.01.2027):
lokaler Checkout `715f223b114420f5ddc1d25213cd8fa34e5c3547` (Merge PR #123),
`git pull --ff-only` aktuell, `git status --short` ohne Ausgabe.
1920 × 1080 bei 100 % Windows-Anzeigeskalierung ausdrücklich bestätigt;
die OS-Buildnummer wurde in dieser Runde nicht erneut separat abgefragt.
Die folgenden Befunde beziehen sich auf die gezeigten bzw. bestätigten
einzelnen Bedienwege.

| Fall | Praktischer Befund |
| --- | --- |
| UI-02g / U07, Profilübernahme | Test-B/Gamma im Originalpaket mit Profil Arko Testbart. Standardmäßig ist „RP-Name des Zielcharakters beibehalten“ aktiviert. Haken ausdrücklich entfernt; lokaler Prüfdialog zeigt Zielcharakter, Realm, Konto, vollständigen Installationspfad und Vorher-/Nachher-Profil (Pruefzwerg → Arko Testbart), Hinweis auf separate JSON-Sicherung. Nach Bestätigung unter Meine Charaktere RP-Name Arko Testbart, unveränderte technische Identität Pruefzwerg, Profilfelder und bisherige Bezugsperson sichtbar. Die Profil-Sicherungsdatei wurde nicht separat geöffnet. |
| UI-02g / U07, Kontaktübernahme | Synthetische Paketkopie mit umbenannter Bezugsperson Fiora Zusatztest. Prüfdialog zeigt Test-B/Gamma mit vollständigem Installationspfad, nur den neuen Kontakt und Hinweis auf Erhalt bestehender Kontakte und KI-Auswahl. Nach Bestätigung zwei Bezugspersonen (Fiora Testfreundin und Fiora Zusatztest) mit Beziehungstext, RP-Name Arko Testbart und keine aktive KI-Auswahl sichtbar. |
| UI-02c, Fenstergröße | Meine Charaktere bei ca. 1502 × 901 Pixeln; Meine RP-Texte bei ca. 1339 × 823 und 592 × 500 Pixeln (Bildabmessungen einschließlich Rahmen). Bei kleinstem Fenster Navigation und Inhalt scrollbar, Hinweise umgebrochen, keine sichtbaren Überlagerungen; unteres Vorschaufeld und Bestandszählung durch Scrollen erreichbar. Kein vollständiger Durchlauf aller Seiten/Dialoge bei 1024 × 768 oder abweichender Windows-Skalierung, keine neue Bildschirmauflösung erzwungen. |
| UI-02i, Tastatur | Tester bestätigt Tab, Shift+Tab, Leertaste auf fokussierter Schaltfläche, Esc und F1. Enter auf Schaltflächen im Hauptfenster zunächst ohne Aktion (Leertaste funktioniert). Enter in Dialogen wurde nicht separat bestätigt. |

Experimentelle Komfortkorrektur UI-02i (PR #124, in A02k zurückgenommen):
Enter (einschließlich Ziffernblock) für
fokussierte sichtbare und aktivierte QPushButtons im Anwender-Hauptfenster,
einschließlich eingebetteter Arbeitsbereiche. Auslösen beim Loslassen nach
passendem Tastendruck, ohne Wiederholungen oder Aktivierung nach Fokusverlust.
Dialoge, Eingabefelder, Expertenansicht und bestehende Schutz-/Freigabewege
bleiben unverändert. GUI-Regressionen für Navigation, Fokusverlust,
deaktivierte Schaltflächen, gehaltene Taste, Leertaste, Texteingabe,
Expertenmodus und natives Dialogverhalten ergänzt. Erneute praktische
Windows-Nachprüfung der Korrektur offen. Kein produktiver Schreibvorgang,
kein echter KI-Aufruf und kein Release.

Restabnahme: weitere kleinere Fenster/Arbeitsbereiche, Windows-DPI-Stufen,
vollständige Sprach-/Dialog- und Fokusfolgeprüfung, weitere Ziel-/
Schreibvarianten (tatsächliches Entfernen und zuvor ausgewählte Sicherung),
sowie gesondert freizugebende Zusatzprüfungen.

### A02k – native Tastaturbedienung statt zusätzlichem Enter-Filter (02.01.2027)

PR #124 gemergt; 6/6 PR- und 6/6 Main-Workflows erfolgreich, einschließlich
Windows-GUI-Regression. Lokale Aktualisierung auf
`2bd963d99cc7f1bce53c062a95447db507013439` mit sauberem Arbeitsbaum und
Programmstart vom Tester bestätigt. Praktische Rückmeldung:
„Enter Funktioniert nicht immer Space allerdings schon“. Keine separate
Bestätigung aller vier angeforderten Nachtestschritte, insbesondere für
Ziffernblock, Wiederholung, Textzeilenumbruch bzw. einzelne Dialoge.
Die genaue Ursache der uneinheitlichen Enter-Nutzung bleibt ungeklärt.

Entscheidung: Die zusätzliche Hauptfenster-Enter-Aktivierung ist keine
Freigabeanforderung. Den anwendungsweiten Ereignisfilter einschließlich
Tastenzustand zurücknehmen; `main.py` entspricht wieder dem Stand nach
PR #123. Qt-Standardbedienung mit Tab/Shift+Tab und Leertaste für
fokussierte Schaltflächen, nativen Enter-Aktionen im Dialog/Texteditor,
Esc und F1 dokumentieren. Beibehaltene GUI-Regressionen für Leertaste,
mehrzeilige Texteingabe, Dialogbestätigung und Expertenansicht.
Kein zusätzlicher globaler Tastaturfilter, keine Änderung der
Speicher-/Backup-/Prozesssicherungen oder Standardansicht.

Beim Erstellen von PR #125 waren der Nachtest des Rücknahmestands und eine
kurze DPI-/Sprachdialog-Stichprobe noch offen; echte KI-/WoW-/Update-/Installer-
Prüfungen gesondert freigeben. Kein Release in diesem Schritt.

Nachgereichte praktische Bestätigung des Rücknahmestands (02.01.2027):
PR #125 gemergt, 6/6 PR- und 6/6 Main-Workflows erfolgreich. Tester
bestätigt lokalen Checkout `7fdb1d613b28d084ea748eb625373334f14c1874`,
sauberen Arbeitsbaum und erfolgreichen Programmstart. Alle drei ausdrücklich
angeforderten Stichproben positiv: Leertaste für Navigation, Enter als
Zeilenumbruch im mehrzeiligen RP-Texteditor mit anschließendem Abbruch,
Erreichbarkeit der wichtigen Bedienelemente in „Meine RP-Texte“ und im
Charakterpaket-Dialog bei vorübergehend 150 % Windows-Anzeigeskalierung.
Keine neue vollständige Dialog-/DPI-Matrix, kein praktischer Nachweis
des Enter-Standards in Bestätigungsdialogen (GUI-Regression vorhanden).
Die Wiederherstellung der vorherigen Skalierung wurde nicht separat bestätigt.

### A03a – Standardansicht und Einstellungsübernahme

Nach der vereinbarten Produktentscheidung gilt für den lokalen
Ansichtswert `ui/view_mode` folgende Startregel:

| Ausgangslage | Startansicht | Automatische Änderung der Einstellung |
| --- | --- | --- |
| Kein gespeicherter Wert | Anwender-Startseite | Keine |
| Gespeichert: user | Anwender-Startseite | Keine |
| Gespeichert: expert | Experteneditor | Keine |
| Vorhandener ungültiger Wert | Experteneditor (bisheriger Fallback) | Keine |
| Vorhandener Projektordner als Startargument | Experteneditor für diese Sitzung | Keine |

Ein vorhandenes Altprofil ohne Ansichtswert ist hinsichtlich dieser
Präferenz nicht von einem neuen Profil unterscheidbar; es erhält ebenfalls
die Anwender-Startseite. Kein Versuch einer Installationsalter-Erkennung
oder automatischen Migration anderer Einstellungen, keine Anpassung des
Installers. Erst ein ausdrücklicher Ansichtswechsel schreibt die Vorliebe.

Regressionen prüfen die Startregel, unveränderte Einstellungen, Quellaktionen,
die gespeicherte Perspektive bei erneutem Öffnen und den expliziten
Projektstart. Das manuelle Erststart-/Upgrade-Szenario soll ein isoliertes
Testprofil verwenden, keine Löschung realer Benutzereinstellungen.
Windows-CI und praktische Nachprüfung dieser Änderung stehen offen.

### B2. Zusatzprüfungen (nur bei gezielter Freigabe und passenden Testdaten)

- [ ] Echte Metadatenabfrage für App/AddOn/Modell; keine realen persönlichen
      RP-Texte an Anbieter senden. Bei optionaler KI-Generierung nur künstliche
      Texte, nach ausdrücklicher Daten-/Kostenfreigabe. Ollama nur falls vorhanden.
- [ ] Reale Spielausgabe in WoW Forever (bzw. anderen tatsächlich unterstützten
      Clients) separat mit Testfigur vergleichen; kein Äquivalenzversprechen
      für den Simulator.
- [ ] Manuelle Offlineprüfung der Unterstützungslinks im abgemeldeten Browser
      auf gewünschte öffentliche Angaben und Bestellbarkeit, ohne Kauf oder Spende.
- [ ] Letzte offene Punkte der [2.6.2-Upgrade-Abnahme](../releases/2.6.2-checklist.md#d-gesonderte-spätere-freigabe)
      und [Installer-/Signierungsanleitung](../../UPDATE-SIGNING.md) für
      den späteren Release übernehmen. Kein Installerstart oder Release jetzt.

## C. Auswertung und nächste Schritte

| Feld | Ergebnis |
| --- | --- |
| Test-Commit / Build / Datum | A02b: `f73bdd01682fae120a163ddf3694930e73d8f617`; A02f: `c4d02b0fda1996ba26d5a6ab51c79985e7f47002`, RPTextStudio 2.6.2 · Quellcode, Windows 10 Pro 22H2 (Build 19045.7943), 1920 × 1080, 100 %; A02g: `90593817f9d4a6c95f1af13a319e2920d35a3556`, identische OS-/Anzeigeparameter; A02h: `5deadb9c721343fbca7f7a2ad672e7b55fcb2fed`, damals nicht erneut separat bestätigte Umgebungsparameter; A02i: `d4cbcc822e891d02b3302955e2bbffb6de52375a`, OS-/Anzeigeparameter wie A02g ausdrücklich bestätigt; A02j: `715f223b114420f5ddc1d25213cd8fa34e5c3547`, 1920 × 1080 bei 100 %, A02k: `2bd963d99cc7f1bce53c062a95447db507013439`, Umgebung nicht erneut separat bestätigt, Rücknahmestand `7fdb1d613b28d084ea748eb625373334f14c1874` mit zusätzlicher 150-%-Stichprobe; 01.–02.01.2027 |
| Technische CI des Abnahme-Commits | A02b: 6/6 Workflows erfolgreich, Windows-GUI-Abnahmetest bestanden; A02h (Basis PR #121): 6/6 Main-Workflows erfolgreich; A02i (Basis PR #122): 6/6 PR- und 6/6 Main-Workflows erfolgreich; A02k (Basis PR #124 und Rücknahme PR #125): jeweils 6/6 PR- und 6/6 Main-Workflows erfolgreich |
| Bildstrecke 18 PNGs und Manifest | A02b: 18/18 vollständig, richtige Größe und lesbare Schrift; 42/42 protokollierte Aktionswege erreichbar |
| Visuelle Abnahme / Abweichungen | UI-02a/UI-02b bestätigt; UI-02c technisch bestätigt, gezielte kompakte Fenster praktisch gesichtet, vertikale Scrollwege bleiben; UI-02d korrigiert, vollständige Sprachprüfung offen; UI-02e (Leerlauf) und UI-02f praktisch bestätigt, Singular/Plural per CI; UI-02g: Installationspfad im Paketdialog sowie in beiden lokalen Prüfdialogen bestätigt; UI-02h: frühere Qt-Warnung im Nachtest nicht mehr aufgetreten, Titelzustand per CI geprüft; UI-02i: Tastaturgrundbedienung bestätigt, zusätzliche Enter-Aktivierung nicht durchgängig bestätigt; Rücknahme des Filters, native Bedienung als Soll |
| Praktische Windows-Abnahme | lokaler Kurztest U01–U08 und gezielte Nachprüfung nach PR #118 (beide Testinstallationen, Schreiben, Wiederherstellen, Sammlungsexport/-import, Konflikt-Ablehnung); A02g: praktische Prozesssperren- und Paketfälle; A02h: Entwurfserhalt und Ansichtsvorliebe bestätigt; A02i: Prioritäts-/Sprachtransfer, sprachselektiver Ersatz, Altbestandsschutz, Löschen/Rücksicherung und Zieltrennung nach Charakterumbenennung bei bestätigter Umgebung; A02j: explizite RP-Namensübernahme, ergänzender Kontaktimport, lokale Zielpfade, kompakte Fenster und Tastaturgrundbedienung; A02k: Enter-Komforterweiterung nicht durchgängig und zurückgenommen, anschließend Leertaste, RP-Texteditor-Zeilenumbruch mit Abbruch und gezielte 150-%-Stichprobe positiv; siehe Einzelbefunde und verbleibende Restabnahme, keine vollständige Abnahme |
| Echte WoW-/KI-/Upgrade-Prüfungen | offen bzw. separat zu entscheiden |
| Freigabeentscheidung | noch nicht erteilt |

Melde einen Fehler mit Bereich/ID, reproduzierbaren Schritten, Erwartung,
tatsächlichem Verhalten, Auflösung/Skalierung sowie ggf. **bereinigtem**
Screenshot. Datenverlust, falsche Zielidentität, ungewollte Anfrage/Übermittlung,
blockierte Kernaufgaben und nicht erreichbare Bestätigungs-/Abbruchaktionen
haben Vorrang vor optischen Verbesserungen.

Offene Querschnittsthemen (Aktionssuche, Designsystem, Barrierearmut,
geführter Einstieg und weitere Statusanzeigen) stehen weiterhin im
[Entwicklungsfahrplan](../entwicklungsfahrplan.md). Nach Sichtung der Bilder
und praktischen Tests entscheiden Maintainer und Tester über Korrekturen,
Releasenumfang und Versionsnummer. **Keine Veröffentlichung allein aufgrund
einer grünen CI.**
