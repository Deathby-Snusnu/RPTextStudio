# RPTextStudio – Windows-Kurztest mit künstlichen Charakteren

**Ziel:** Die Anwenderbereiche im echten Windows-Fenster bedienen, ohne
einen neuen Installer oder produktive WoW-Daten zu benötigen.
Dieser Kurztest ist ein erster praktischer Durchlauf, kein vollständiger
[Abnahmeplan](ux-arbeitsbereiche.md#b-praktische-windows-abnahme) und kein
Releaseentscheid.

## 1. Getrennte Umgebung

- Eine Windows-Test-VM (empfohlen, ohne eingebundene Produktivlaufwerke)
  oder einen getrennten Windows-Testbenutzer ohne Zugriff auf die produktiven
  WoW-Verzeichnisse und ohne persönliche Zugangsdaten benutzen.
- In VS Code einen **separaten** Checkout des zu prüfenden, gemergten
  Entwicklungsstands öffnen. Das veröffentlichte RPTextStudio 2.6.2
  nicht überschreiben oder mit dem gleichnamigen CI-Setup aktualisieren.
- Python 3.12 verwenden. In PowerShell im Projektverzeichnis:

```powershell
git rev-parse HEAD
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe dev_ux_fixture.py
```

Der letzte Befehl erzeugt in einem frischen, zufällig benannten
temporären Verzeichnis zwei Testclients und gibt deren Pfade aus.
Bei erneutem Aufruf entsteht ein neuer Bestand; kein bestehender
Testordner wird überschrieben. Das Skript startet weder WoW noch Studio
und liest keine produktiven Dateien oder Einstellungen.
Die leeren `Wow.exe`-Dateien dienen nur als Erkennungsmarker: **nicht starten**.

Nach der Abhängigkeitsinstallation kann der Test ohne Netzwerkverbindung
durchgeführt werden. Keine echten KI-Schlüssel eingeben, keine AddOns
herunterladen und keine Update-, Feedback- oder Zahlungsaktionen ausführen.

```powershell
.\.venv\Scripts\python.exe main.py
```

Das ist der reguläre Quellcode-Programmstart, keine Sandbox: Studio benutzt
die Einstellungen des angemeldeten Windows-Testbenutzers. Ein separater
Checkout allein isoliert diese Einstellungen oder die verfügbaren
WoW-Ordner nicht. Nur die beiden ausgegebenen Testclient-Pfade auswählen;
keine produktiven Ordner verwenden. Bei einem Fehler beim Setup nicht
weitere Installations- oder Schreibaktionen ausführen.

## 2. Testwerte

Beide Clients enthalten RPChatMod (0.7.9, Interface 16001), je drei lokale
Standardsprachpools für DE/EN/FR und vier lokalisierte persönliche Pools
pro Figur (drei DE, einer EN) plus einen schreibgeschützten Alt-Pool.
Die vier Figuren heißen absichtlich alle `Pruefzwerg`:

| Client | Account / Realm | Markierung in persönlichen Texten |
| --- | --- | --- |
| WoW-Test-A | Konto-A / Realm-A | Alpha |
| WoW-Test-A | Konto-B / Realm-B | Beta |
| WoW-Test-B | Konto-A / Realm-A | Gamma |
| WoW-Test-B | Konto-B / Realm-B | Delta |

Nur Alpha hat eine alte Textsicherung (`Frueher`).
Profile und Bezugspersonen sind im manuellen Testbestand zunächst leer;
sie werden im Test-UI angelegt. Die CI legt ihr Beispielprofil separat an.
Zum Neuanfang einfach das Entwicklerskript erneut ausführen und die neuen
Testclient-Pfade auswählen.

## 3. Erster Durchlauf

Zunächst bei üblicher Auflösung und 100 % Skalierung, danach mit
verkleinertem Fenster (soweit der Windows-Desktop es zulässt) und 125 %
oder 150 %. Alle neun Seiten einmal öffnen, mit Tab und Shift+Tab
wechseln, Scrollbereiche sowie Bestätigen/Abbrechen in Dialogen prüfen.
Bei sicherheitskritischen Fehlern sofort stoppen. Für den ersten
Durchlauf sind die folgenden Fälle vorgesehen:

| ID | Test | Erwartung |
| --- | --- | --- |
| U01 | Anwenderansicht → Meine AddOns → Pfad wählen, Test-A; danach zu den Charakteren. | RPChatMod 0.7.9 erkennbar, andere AddOns fehlen; keine Installation oder Onlineprüfung automatisch ausgelöst. |
| U02 | Alpha (Konto-A/Realm-A) wählen, Charakterprofil öffnen; z. B. Arko Testbart anlegen. Bezugsperson Fiora anlegen; Beta wählen und zurückwechseln. | Profil/Kontakt nur bei Alpha, andere Figur bleibt unverändert. |
| U03 | Alpha → Meine RP-Texte → RPChatMod → Deutsch, AGREE/Ziel; „Bearbeiten…“ öffnen, abbrechen. | Vorschau „Alpha grüßt %s“, bei Beta „Beta grüßt %s“; „Abbrechen“ statt „Cancel“, keine Speicherung beim Abbruch. |
| U04 | KI-Textwerkstatt → Entwurf/Überarbeitung in DE, fehlende Pools in FR vorbereiten; Hinweise prüfen, vor einer Anfrage abbrechen. | Ohne Schlüssel keine echte Anfrage, keine automatische Übernahme. |
| U05 | Übersetzungen DE → EN, AGREE/Gruppe und AGREE/Ziel ansehen. | Gruppe hat EN-Zielpool; Ziel fehlt, ist übersetzbar. Vorbereitung darf bestehende EN-Texte nicht ersetzen; abbrechen. |
| U06 | RP-Simulator → Deutsch, AGREE/Ziel, Persönlich, Zielname Testziel, Variante auswählen und Testausgabe erzeugen. | „Alpha grüßt Testziel“; rein lokale Vorschau, keine Dateiänderung. |
| U07 | Sichern und übertragen → Alpha: vorhandene Sicherung wählen, Prüf-/Wiederherstellungsdialog öffnen, abbrechen; auf Beta wechseln. | Sicherung bei Alpha, keine bei Beta; keine automatische Wiederherstellung. |
| U08 | Einstellungen und Hilfe → Handbuch, lokale Diagnose und KI-Einstellungen öffnen und abbrechen; Update-Status nur ansehen (der Button „Nach Updates suchen…“ löst eine ausdrückliche Anfrage aus). | Keine ungefragte Übermittlung oder Installation; keine privaten Schlüssel im Diagnosebericht. |
| UI-01 | Anwender-/Expertenansicht mehrfach wechseln. | Navigation funktioniert, bestehende Ansicht bleibt erhalten. Entwurfsproben nur mit künstlicher Datei, nie produktiven AddOns. |
| UI-02 | Fenster verkleinern, alle Seiten und wichtigen Dialoge öffnen; scrollen, Tab/Shift+Tab, Leertaste auf fokussierter Schaltfläche, Enter in Texteditor/Dialog, Esc und F1. | Schaltflächen, Einstellungen, Bestätigen/Abbrechen erreichbar; keine abgeschnittenen Inhalte ohne Scrollmöglichkeit. Simulator- und Wiederherstellungsaktionen liegen ggf. unterhalb des ersten Ausschnitts. |
| UI-03 | Test-B explizit auswählen; Konto-A/Realm-A wählen, AGREE/Ziel prüfen. | Gamma statt Alpha, keine stille Auswahl aus dem alten Client. |

Der Kurztest deckt nicht alle Schreib-/Sicherheitsfälle ab. Weitere
bestätigte Änderung, Import, Wiederherstellung, WoW-Prozessprüfung,
200-%-Skalierung, echte KI-/WoW-Prüfung sowie Installer/Upgrade sind
separat nach dem [vollständigen Abnahmeplan](ux-arbeitsbereiche.md)
zu prüfen. Nicht ausgeführte Fälle bleiben offen.

## 4. Rückmeldung

Folgendes Protokoll genügt für den ersten Durchlauf. Keine echten
Clientpfade, Zugangsdaten oder privaten Charakterdaten in Issues veröffentlichen.

```text
Git-Commit:
Windows-Version:
Auflösung und Skalierung:
U01 bis U08: (je bestanden / Fehler / nicht geprüft)
UI-01 bis UI-03: (je bestanden / Fehler / nicht geprüft)
Konkrete Auffälligkeiten (ID, Handlung, Erwartung, Ergebnis):
```

Wenn etwas nicht funktioniert, reicht zunächst ein bereinigter Screenshot
des Testbestands mit der betroffenen ID. Der nächste Schritt ist die
gemeinsame Entscheidung über Korrekturen und die noch offenen
Praxistests, erst danach A03 (Releaseumfang, Versionsnummer, Signierung).
