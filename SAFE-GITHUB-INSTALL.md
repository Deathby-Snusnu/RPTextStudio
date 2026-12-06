# Sicherer GitHub-Download und AddOn-Installation

## Ablauf

1. **AddOns → Anwender: Installierte AddOns prüfen…** öffnen und WoW-Installation auswählen.
2. **Interface-Profil…**: Interface-Nummer aus dem tatsächlich gestarteten Client hinterlegen.
3. AddOn in der Tabelle markieren, GitHub-Kanal wählen und **AddOn herunterladen und prüfen…** anklicken. Alternativ führt **Ausgewähltes AddOn aktualisieren…** von einem installierten AddOn zur gleichen geschützten Vorschau.
4. Den Download bestätigen. Entwicklungsstand ist vorausgewählt; Stable setzt ein veröffentlichtes Release voraus. Das Paket wird automatisch in einem temporären
   Ordner **außerhalb von WoW** vorbereitet und geprüft.
5. **Geprüftes Paket installieren…** klicken beziehungsweise die geführte
   Update-Vorschau verwenden. Bei abweichenden vorhandenen Dateien
   gegebenenfalls einzelne Ersetzungen bewusst auswählen; standardmäßig ist
   keine Datei markiert.
6. Anzahl neuer, geschützter und zur Ersetzung freigegebener Dateien,
   TOC-Anpassung und Kompatibilitätshinweis kontrollieren. Erst mit
   **Installieren** ausdrücklich bestätigen. Der alte AddOn-Ordner wird vor
   dem Austausch unter `Interface/AddOns/.addon-backups/<Kennung>/` gesichert.

## Konsistenter Bestandsschutz (1.1.0)

- Neue Dateien werden ergänzt, Originaldateien mit unverändertem SHA-256 aus der letzten erfolgreichen Installation nach abschließender Bestätigung aktualisiert.
- Ohne Referenz oder bei abweichenden lokalen Bytes bleiben vorhandene Dateien geschützt. Erforderliche Dateien müssen explizit zur Ersetzung freigegeben werden; andernfalls wird das gesamte AddOn-Update ohne Änderung abgebrochen. Bei XML-Ladelisten gilt vorsorglich der gesamte Paketbestand als erforderlich.
- Eigene Textänderungen werden nicht automatisch zusammengeführt. Vor der Ersetzung manuell sichern/zusammenführen. Nicht erforderliche lokale Dateien bleiben erhalten, SavedVariables unter WTF werden nicht angefasst.
- Neue TOC und erforderliche Programmdateien werden gemeinsam installiert. Die Referenzdatei wird mit dem AddOn gesichert und beim Rollback wiederhergestellt.
- Die lokale Integritätsanzeige erkennt fehlende TOC-Dateien und Abweichungen zur gespeicherten Originalreferenz. Reparatur ist auch bei gleicher TOC-Version über die reguläre Update-Auswahl möglich.
- Vorschau und Hashes werden unmittelbar vor dem Tausch erneut validiert. Ein vollständiges Backup ermöglicht Rollback.

## Windows-Abnahme

Im RPTextStudio-Quellverzeichnis:

```powershell
python -m unittest discover -s tests -p "test_safe_github_install.py" -v
```

Zusätzlich auf einem separaten Testclient installieren, lokalisierte Texte
bewusst verändern, neue GitHub-Dateien ergänzen, TOC-Interface kontrollieren
und Sicherung/Restore prüfen. Die automatischen Tests ersetzen keine
Windows-Abnahme oder einen Ingame-Test.

## Gezielt freigegebene Updates

Der Anwenderdialog bietet bei abweichenden bereits vorhandenen Dateien eine zusätzliche
Dateiauswahl. **Standard: alle Kontrollkästchen aus.** Nur bewusst markierte Dateien
werden durch die verifizierte Version aus dem GitHub-Staging ersetzt. Die UI zeigt
anschließend die Anzahl der freigegebenen Ersetzungen. Die unveränderte, erneut
geprüfte Dateiauswahl wird vor dem Tausch in ein vollständiges AddOn-Backup unter
`Interface/AddOns/.addon-backups/` gesichert. Bei Installationsfehlern erfolgt
bestmöglich ein Rollback. Unmarkierte Dateien bleiben unverändert.

### Manueller Windows-Test auf einer Kopie (empfohlen)

1. WoW schließen. **Gesamten** `Interface/AddOns/PaladinRP`-Ordner extern sichern.
2. Den aktuellen RP-Text-Studio-Quellstand oder eine nachweislich daraus
   gebaute EXE starten. Eine ältere EXE kann einen anderen Stand enthalten.
3. AddOns → Anwender-Verwaltung; korrekten WoW-Client und das zuvor gespeicherte
   Interface-Profil kontrollieren. PaladinRP wählen, Kanal **Entwicklungsstand**.
4. **AddOn herunterladen und prüfen…**, anschließend **Geprüftes Paket installieren…**.
5. Abweichende Dateien erscheinen einzeln und
   **ungewählt**. Zum Test nur bekannte unveränderte Originaldateien markieren;
   insbesondere eigene Textlisten nicht ohne vorherige Kontrolle ersetzen.
6. Im zweiten Bestätigungsdialog die Dateianzahl kontrollieren, Installation
   bewusst freigeben und danach die ausgewählten Dateien prüfen. Die
   angepasste `## Interface:`-Nummer beweist keine Funktionskompatibilität
   zum WoW-Client.
7. Bei Bedarf die vollständige Sicherung unter `.addon-backups/<Kennung>/PaladinRP`
   zurückspielen (WoW geschlossen). Das Backup vor der Installation nicht löschen.

Für Regressionstests: `python -m unittest discover -s tests -p "test_safe_github_install.py" -v`.
Ein TOC-only-Update (neue Version/Ladeeinträge bei bereits identischen Lua-Dateien)
führt nun ebenfalls zur Installationsvorschau und wird mit Backup angewendet.
Nach dem Einspielen WoW vollständig neu starten und die geladenen AddOns prüfen.
Es erfolgt **keine automatische Drei-Wege-Zusammenführung** lokaler Texte.
