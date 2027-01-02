# RPTextStudio – Entwicklungsfahrplan und Ideensammlung

**Stand:** 30. Dezember 2026  
**Ausgangsversion:** 2.6.2 (veröffentlicht am 29. Dezember 2026)  
**Planungsstatus:** S01–S13 gemergt, 2.6.2 mit signiertem Installer-Manifest veröffentlicht; C01a–C05 gemergt (CI erfolgreich); C06 im nachfolgenden Entwicklungsstand.  
Vollständiger Upgrade-Praxistest und übrige Abnahme offen; weitere C-/UX-/Kreativpakete in Planung.

## 1. Vision und Leitmotiv

> RPTextStudio soll für Einsteiger einfach, für erfahrene Anwender mächtig und für alle intuitiv bedienbar sein.

Die bisherige Funktionstiefe bleibt erhalten. Der nächste Schwerpunkt ist die Zugänglichkeit: User Experience (UX), User Interface (UI), verständliche Arbeitsabläufe und Datensicherheit. RPTextStudio soll sich vom umfangreichen AddOn-Texteditor zu einer umfassenden, charakterzentrierten Rollenspiel-Werkstatt entwickeln.

### Leitprinzipien

- Aufgaben und Charaktere stehen im Vordergrund, nicht Lua-Dateien und interne Textschlüssel.
- Progressive Disclosure: komplexe Einstellungen erst zeigen, wenn sie benötigt werden.
- Einfache Auffindbarkeit, konsistente Begriffe, wenige Klicks, verständliche Rückmeldungen.
- Kein Funktionsverlust im bisherigen Expertenmodus.
- Eine Anwendung, gemeinsame Programmlogik und Datenformate, zwei wählbare Oberflächen.
- Keine automatische kostenpflichtige KI-Anfrage, Veröffentlichung oder Änderung an WoW-Dateien ohne explizite Freigabe.
- Kostenlos nutzbar; Unterstützung des Projekts bleibt freiwillig.

## 2. Ausgangslage

- 2.6.1 enthält lokale Charakterprofile, persönliche Textsammlungen, KI-Generierung und -Überarbeitung, Übersetzungen, maximal vier aktive Bezugspersonen pro Anfrage sowie OpenAI-/Ollama-Anbindung und Windows-Credential-Manager-Unterstützung.
- Der praktische OpenAI-Test mit Grimnir Fassbart war nach Wechsel von gpt-5-mini auf gpt-6.1-terra erfolgreich: vier Einzeltexte und eine Sammlung mit 510 validierten Vorschlägen in elf Anfragen wurden erzeugt; die Sammlung wurde exportiert.
- Ein zwischenzeitlich geänderter SavedVariables-Stand blockierte die direkte Übernahme wie vorgesehen. Der sichere Wiederimport ist möglich; innerhalb der Werkstatt fehlt eine komfortable Aktualisierungsfunktion.
- Die dauerhaft gespeicherte API-Key-Verwendung nach einem vollständigen Programmneustart ist noch nicht ausdrücklich als praktisch abgenommen bestätigt.
- Noch offene Erweiterungen sind vorgemerkt; implementierte Schritte werden ausdrücklich als unveröffentlicht bzw. abnahmebedürftig gekennzeichnet.

## 3. Roadmap auf einen Blick

| Ziel | Schwerpunkt | Status |
| --- | --- | --- |
| 2.6.1 | Bestehende KI-Charakterwerkstatt und Praxistests | Veröffentlicht |
| 2.6.2 | Stabilität, App-Updates, Feedback und unmittelbare Komfortverbesserungen | S01–S13 gemergt; [v2.6.2 veröffentlicht](https://github.com/Deathby-Snusnu/RPTextStudio/releases/tag/v2.6.2), signiertes Manifest vorhanden; vollständiger Upgrade-Praxistest offen |
| 2.7.x | Charakterzentrierte Verwaltung, Textinventur, Wiederverwendung und Qualitätswerkzeuge | C01a–C05 gemergt; C06 im Quellstand, weitere Schritte in Planung |
| 3.0 | Intuitive Anwenderoberfläche, Expertenmodus und einheitliches Designsystem | Strategisches Ziel |
| Spätere 3.x-Versionen | Kreative Charakterentwicklung, Tagebuch und weitere Ideen | Offen |

Die Versionsnummern sind vorläufig. Wenn insbesondere 2.6.2 zu umfangreich wird, können unabhängige Pakete auf weitere 2.6.x-Releases verteilt werden. Priorität und Abhängigkeiten sind wichtiger als eine Zielversionsnummer.

## 4. 2.6.2 – Stabilität, Servicefunktionen und Bedienkomfort

### 4.1 Früh umsetzen: App-Updates und OpenAI-Kompatibilität

| ID | Vorhaben | Priorität |
| --- | --- | --- |
| S01 | RPTextStudio-eigene Updateprüfung (zusätzlich zu AddOn-Updates) | Hoch – PR #82 gemergt, CI bestanden; praktische Windows-Abnahme offen |
| S02 | Geprüften Windows-Installer herunterladen und kontrolliert starten | Hoch – S02a/S02b gemergt, Prüfschlüssel hinterlegt (Windows-PR-CI erfolgreich, Praxisabnahme offen) |
| S03 | Aktuelles OpenAI-Standardmodell, dynamische Modellauswahl und Erkennung nicht verfügbarer Modelle | Hoch – S03a Modellliste gemergt (PR #86); Standardmodell-Entscheidung/Abnahme offen |
| S04 | Konkrete, sichere API-Fehlermeldungen statt pauschaler HTTP-Fehler | Hoch – PR #87 gemergt, Windows-PR-CI bestanden; Live-Abnahme offen |

### S01/S02 – App-Updater

- [x] Optionale automatische Prüfung beim Programmstart, manuell über Hilfe → Nach Updates suchen (S01, seit 2.6.2 veröffentlicht).
- [x] Nur veröffentlichte stabile GitHub-Releases prüfen; Drafts und Pre-Releases ausschließen (S01).
- [x] Installierte und letzte stabile Version, Release Notes und Downloadgröße des passenden Installers anzeigen; Browser-Verweis (S01).
- [ ] Windows-/GUI-Abnahme der S01-Updateprüfung.
- [x] S02a: Download-Backend mit unabhängiger Ed25519-Signatur eines Manifests, fester Vertrauenswurzel, frischer Release-/Commit-Abfrage und SHA-256-Verifikation (seit 2.6.2 veröffentlicht; ohne provisionierten Prüfschlüssel grundsätzlich gesperrt).
- [x] Produktions-Prüfschlüssel durch Maintainer lokal erzeugen und nur öffentlichen Schlüssel im Quellcode hinterlegen.
- [ ] Künftige CI-Release-Pakete separat mit dem lokal verwahrten privaten Schlüssel signieren. Siehe [UPDATE-SIGNING.md](../UPDATE-SIGNING.md).
- [x] S02b: Download in der App anbieten; Herkunftsprüfung, erneute Hash-/Signaturprüfung unter Windows-Dateisperren unmittelbar vor dem interaktiven Installer-Start (seit 2.6.2 veröffentlicht). Ein Hash aus derselben Release-Quelle genügt nicht.
- [x] Vor Installer-Start ausdrückliche Zustimmung, Sperre bei ungespeicherten Arbeitsständen und offenen Bearbeitungsdialogen, kontrolliertes UI-Ende; keine erzwungene Schließung anderer Programme (S02b).
- [x] Native Windows-PR-CI (PR #85).
- [x] Erster veröffentlichter Release v2.6.2 mit signiertem Manifest und Installer (29.12.2026).
- [ ] Praktische Abnahme des vollständigen S02b-Updatewegs von 2.6.2 auf einen neueren signierten Release.
- [ ] Einstellungen, Charakterprofile, Beziehungen, persönliche Texte und Entwürfe beim Upgrade bewahren; API-Key nicht exportieren oder in Logs aufnehmen.
- [x] Fehler der Updateprüfung, kein Netz und Versionskonflikte verständlich behandeln; API-Caching und Rate-Limits berücksichtigen (S01).
- [x] Unvollständigen oder manipulierten Download im Backend ablehnen; Abbruch-/Bereinigungs- und Revalidierungstests (S02a).

### S03/S04 – KI-Modellverwaltung

- [x] S03a: Mit dem verwendeten Key verfügbare Modellkennungen explizit abrufen; bekannte allgemeine Textmodell-Kandidaten anbieten. Metadaten garantieren keine Responses-/Schema-Unterstützung.
- [ ] Aktuelle Modellvorgabe nach Nutzerentscheidung übernehmen; bisherige Einstellungen nicht automatisch ändern.
- [x] S03a: Manuelle Modellkennung erhalten; fehlende Kennung in der vollständigen Liste anzeigen.
- [x] S04: Fehlende oder nicht freigegebene Modelle sowie nicht unterstützte Modellparameter differenziert behandeln; keine stillen Modellwechsel.
- [x] Modelle nur nach Nutzerentscheidung wechseln; keine automatische Änderung von Preis, Anbieter oder Datenübermittlung.
- [x] S04: Fehler nach Ursache differenzieren (Authentifizierung, Modellzugriff, Guthaben/Quota, Netzwerk, Rate-Limit, ungültige Antwort).
- [x] S04: Nur bekannte Fehlercodes aus größenbegrenzten Antworten auswerten; keinerlei Rohfehlermeldungen, API-Key, vertrauliche Anfragedaten oder private Pfade anzeigen.
- [x] S04: Modellzugriff (Metadaten) und tatsächliche Textgenerierung (separate bestätigte synthetische Testanfrage) getrennt prüfen.
- [ ] Windows-/GUI- und praktische Live-Abnahme des Generierungstests mit eigenem Key.

### 4.2 Sichere KI-Arbeitsstände und SavedVariables

| ID | Vorhaben | Priorität |
| --- | --- | --- |
| S05 | SavedVariables direkt in der KI-Sammlungswerkstatt neu einlesen und Entwürfe sicher abgleichen | Hoch – implementiert, Windows-/WoW-Abnahme offen |
| S06 | Lokale, wiederherstellbare KI-Arbeitsstände inkl. Freigaben | Hoch – implementiert für KI-Sammlung, Windows-/WoW-Abnahme offen |
| S07 | Unterbrochene Sammlungen fortsetzen und nur fehlende Anfragen erneut ausführen | Hoch – implementiert, Windows-/WoW-Abnahme offen |

- [x] S06: Bestätigten Sammlungsplan (nur lokale Pool-/Zeilenidentitäten, keine KI-Payload), validierte Teilantworten, manuelle Bearbeitungen, Freigaben und betroffenen ursprünglichen sowie letzten geprüften Poolstand automatisch lokal sichern. Wiederherstellung beim erneuten Öffnen der KI-Sammlung anbieten; kein neuer KI-Aufruf. Windows-/WoW-Abnahme offen.
- [x] S05: Im Sammlungsdialog aktuellen Stand einlesen, Zielpool- und Übersetzungsquellpool-Konflikte erkennen; betroffene Freigaben zurücksetzen. Ergänzen/Ersetzen nach bestätigtem Vergleich erneut freigeben; übrige Konflikte gesperrt. Alle Entwürfe bleiben im Dialog und können als Klartext kopiert werden. Windows-/WoW-Abnahme offen.
- [x] S05: Keine unbemerkte Überschreibung neuer persönlicher Texte. WoW-Prozessprüfung, Sicherung, Snapshot-Prüfung und atomarer Austausch bleiben Pflicht. Kein importierbarer Export aus veraltetem Snapshot.
- [x] S07: Fehlende Anfragen ausdrücklich neu vorbereiten und freigeben. Nur den nicht erfolgreich gesicherten Rest des ursprünglichen Pool-/Zeilenplans mit den aktuell ausgewählten Profil-/KI-Daten erneut anfragen; keine gespeicherten Vollprompts. Fortschritt, Entwürfe, Bearbeitungen und Freigaben bleiben über mehrere Versuche erhalten. Geänderte offene Ziel-/Quellpools sperren die Fortsetzung; bereits gesendete, aber nicht erfolgreich gespeicherte Anfragen können Kosten verursacht haben. Exklusive lokale Laufsperre; nach jeder validierten Antwort sichern, vor der nächsten Anfrage auf Sicherung warten; bei Speicherausfall stoppen. Windows-/WoW-Abnahme offen.
- [x] S06: Genau ein lokaler Arbeitsstand je WoW-Installation/Account/Realm/Charakter/AddOn; Sprachen und Kontext in jeder Poolidentität. Strikte Prüfung, atomare Speicherung und Schutz vor parallelem Überschreiben; bei geänderten SavedVariables Freigaben betroffener Pools zurücksetzen.

### 4.3 Dauerhafte Bezugspersonenverwaltung

| ID | Vorhaben | Priorität |
| --- | --- | --- |
| S08 | Dauerhafte lokale Beziehungen pro Charakter, einschließlich Text und Feldauswahl | Hoch – implementiert, Windows-/WoW-Abnahme offen |
| S09 | Größerer Beziehungsbestand und wiederverwendbare Auswahl | Hoch – gemeinsam mit S08 implementiert, Windows-/WoW-Abnahme offen |
| S10 | Vorschläge für Beziehungstexte aus bestehender Lore | Mittel – gemergt, Windows-CI erfolgreich, Praxistest offen |

- [x] Mehr als vier Beziehungen dauerhaft hinterlegen (technisches Limit 256 Kontakte pro Hauptcharakter); pro KI-Anfrage weiterhin maximal vier aktive Kontakte und das bestehende Kontextgrößenlimit.
- [x] Hauptcharakter und Bezugsperson eindeutig zuordnen. Gerichtete Beziehung: Grimnir → Biergar kann sich von Biergar → Grimnir unterscheiden.
- [x] Beziehungsbeschreibung, optional markierte RP-Feldwerte und zuletzt bestätigte aktive Auswahl dauerhaft lokal speichern; jederzeit bearbeiten, suchen und löschen. Letzte Auswahl ausdrücklich laden; neue Werkstatt startet leer.
- [x] Auch externe RP-Kontakte bzw. Charaktere anderer Spieler über portable Profile unterstützen; nicht an feste Namen oder einen bestimmten Clan binden.
- [x] Fehlende, geänderte oder nicht mehr verfügbare Profile verständlich behandeln; keine stillschweigende Übermittlung aus der gespeicherten Liste. Bewusste Nutzung der gespeicherten Kopie oder explizites Aktualisieren aus Profil. Speicherung atomar und gegen parallele Änderungen geschützt.
- [x] Beziehungstexte aus Lore optional als Vorschlag anbieten (OpenAI/Ollama, DE/EN/FR), beide Profile und vorhandenen Beziehungstext getrennt freigeben, Vorschlag prüfen und bearbeiten. Keine automatische Übernahme, Aktivierung oder Speicherung; bei nicht belegter Beziehung nur eine mögliche Dynamik vorschlagen.

### 4.4 Feedback, Fehlerberichte und freiwillige Unterstützung

| ID | Vorhaben | Priorität |
| --- | --- | --- |
| S11 | Geführtes Feedback direkt aus RPTextStudio als GitHub-Issue-Entwurf | Hoch – gemergt, Windows-CI erfolgreich, Browser-Praxistest offen |
| S12 | Menüpunkt „Projekt unterstützen“ | Mittel – gemergt, Windows-CI erfolgreich; Amazon-Wunschliste und PayPal.Me hinterlegt; weitere Links nach Freigabe |
| S13 | Zentraler Status- und Diagnosebereich | Hoch – PR #95 gemergt, alle sechs PR-CI-Prüfungen erfolgreich; Praxistest offen |

#### Feedback

- [x] Hilfe → Fehler melden / Verbesserung vorschlagen bzw. Feedback geben.
- [x] Kategorien: Fehlermeldung, Funktionswunsch, UX/UI, allgemeines Feedback.
- [x] Titel, Beschreibung, bei Fehlern Schritte zur Reproduktion, erwartetes und tatsächliches Verhalten.
- [x] Optionale technische Informationen (Version, Buildkennung, Betriebssystem); Vorschau vor Übermittlung. Bereinigte Diagnose separat unter Hilfe → Status und Diagnose… (S13).
- [x] GitHub-Issue-Vorlagen nutzen und vorausgefüllten Entwurf im Standardbrowser öffnen; der Benutzer prüft und veröffentlicht selbst. Kein zusätzlicher GitHub-Key in RPTextStudio erforderlich.
- [x] Kopier-/Markdown-Exportmöglichkeit als Alternative; passende Vorlagen auch im Repository. Bei langen URLs und optional jederzeit Vorlage ohne Nutzerdaten öffnen.
- [x] Keine automatisch erfassten Zugangsdaten, Account-/Realm-Daten, private Pfade oder Charaktertexte; Warnung vor öffentlichen Issues/URL-Verlauf und Erkennung typischer Zugangsdaten. Nutzer muss alle selbst eingegebenen Angaben prüfen. Jede Änderung entzieht die Übermittlungsfreigabe.

#### Zentraler Status- und Diagnosebereich

- [x] Verständliche Übersicht über WoW-Installation und Prozessstatus,
  AddOn-Stand, App-Updates und KI-Anbieter/Modellzugriff.
- [x] Explizite Tests und bereinigte kopierbare Diagnose; keine ungefragten
  kostenpflichtigen KI-Anfragen oder Übermittlung vertraulicher Daten.
- [x] Nur lokale Momentaufnahme beim Öffnen, manuelle Ordnerwahl ohne Speicherung.
- [x] App-Release und einzelnes Katalog-AddOn auf Anfrage prüfen; keine Installation.
- [x] OpenAI-Modellmetadaten bzw. lokale Ollama-Modellliste abfragen; kein Generierungstest.
- [ ] Windows-Praxistest (mit laufendem/beendetem WoW, tatsächlichen KI-Anbietern und Kopieren).

### Projekt unterstützen

- [x] Dezenter freiwilliger Menüpunkt in Hilfe, optionaler Link im GitHub-README.
- [x] Amazon-Wunschliste und PayPal.Me ohne festen Betrag; zentrale Liste für freigegebene zusätzliche Dienste. Weitere Anbieter-URLs folgen auf Wunsch des Entwicklers.
- [x] Keine bestimmten Beträge vorgeben, keine ungefragten Pop-ups, Werbung, Tracking durch RPTextStudio, Paywall oder exklusiven Funktionen.
- [x] Fehlerberichte, Verbesserungsvorschläge und Dankeschön ebenfalls als wertvolle Unterstützung anerkennen.
- [ ] Vor Merge/Release: Betreiber prüft die freigegebene Wunschliste in einem abgemeldeten Browser auf gewünschte Sichtbarkeit, Bestellbarkeit und persönliche Angaben/Lieferadresse sowie die PayPal.Me-Zielseite auf gewünschte öffentliche Profilangaben. Kein Referenzparameter oder Betragsvorgabe; weitere URLs nur nach ausdrücklicher Freigabe.

**Textvorschlag:** „RPTextStudio entsteht mit Freude am Rollenspiel. Wenn dir das Projekt gefällt und du mir eine kleine Freude machen möchtest, kannst du es freiwillig unterstützen. Natürlich bleibt RPTextStudio unabhängig davon kostenlos.“

## 5. 2.7.x – Charakterzentrierte Verwaltung

| ID | Vorhaben | Priorität |
| --- | --- | --- |
| C01 | Persönliche Charaktertexte im Hauptfenster | Hoch – C01a: eingebetteter Arbeitsbereich, CI erfolgreich, Praxisabnahme offen; weitere Navigation/UX schrittweise |
| C02 | Vergleich und Übernahme allgemeiner/persönlicher Texte | Hoch – gemergt (PR #98), CI erfolgreich, Praxisabnahme offen |
| C03 | Charakterbezogene Textinventur und fehlende Pools | Hoch – gemergt (PR #99), CI erfolgreich, Praxisabnahme offen |
| C04 | Wiederverwendbare Stilvorlagen und Profilbibliothek | Mittel – gemergt (PR #100), CI erfolgreich, Praxisabnahme offen |
| C05 | Vollständige Charakterpakete | Mittel – gemergt (PR #101), CI erfolgreich, Praxisabnahme offen |
| C06 | Token- und KI-Kostenübersicht | Mittel – gemergt (PR #102), CI erfolgreich, Praxisabnahme offen |
| C07 | Technische und KI-gestützte Textqualitätsprüfung | Mittel – gemergt (PR #103), CI erfolgreich, Praxisabnahme offen |

- [x] C01a (unveröffentlicht): eigener Reiter „Persönliche RP-Texte“ mit ausdrücklich gewählter WoW-Installation, Account/Realm/Charakter, AddOn, Sprach-/Bereichsfilter, Pool, Kontext und persönlicher Priorität. Gemeinsame Oberfläche mit bisherigem Dialog; vereinfachte Vorschau der ersten Variante mit tatsächlichem Charakternamen. Keine Änderungen ohne den bestehenden Prüf-/Sicherungsweg. Quelltext-Aktionen im Reiter gesperrt; Quelltext-Entwürfe bleiben erhalten. CI erfolgreich (PR #97), Praxisabnahme offen.
- [x] C02 (unveröffentlicht): Vergleichsfenster direkt aus dem Charakter-Arbeitsbereich und bisherigen Dialog. Sprache, Bereich, Schlüssel und Kontext; installierte literale Standardvarianten neben den gespeicherten lokalisierten persönlichen Varianten, auch ohne eigenen Pool. Gezielte Auswahl einzelner Standardzeilen zum Ergänzen (exakte Duplikate übersprungen; bestehende Zeilen nie ersetzt). Vorher-/Nachher-Prüfung, WoW-Prozessprüfung, Sicherung und atomare Einzeldateiänderung; Quell- und Ziel-Snapshot erneut prüfen. Keine KI-Anfrage. Nur bestehende, eindeutig erkannte Standardquellen nach dem konservativen Generierungskatalog; AMBIENT_DEFAULT ist eine gekennzeichnete Zusammenfassung. Rassen-/Erweiterungsquellen, dynamische Aliasse und sprachunabhängiger Altbestand nicht als Laufzeit-Fallback auflösen. Ohne SavedVariables-Datei nur lesen. CI erfolgreich (PR #98), Praxisabnahme offen.
- [x] C01a: KI-Textentwurf, Überarbeitung, Sammlung und Profil direkt aus dem neuen Reiter erreichbar. Beziehungen/Übersetzungen bleiben in den bestehenden Dialogen; weiter vereinfachte Navigation folgt.
- [x] C03 (unveröffentlicht): „Textinventur…“ je ausgewähltem Charakter über die lokal belegten unterstützten AddOns, RPChatMod, Klassenaktionen, Ambient, MusicRP, Sprache und Kontext. Filter nach AddOn, Sprache, Bereich, Bestand und Schlüssel/Kontext/Text; direkte Navigation zu Vergleich, manuellem Editor und KI-Entwurf mit exakter Poolidentität. Fehlende bestätigte Pools nur in vorhandenen, vollständig auswertbaren SavedVariables anlegen; erneute Quell-/Zielprüfung und vorhandene Freigabe-/Sicherungswege nutzen.
- [x] C03: bestätigte Standardvarianten, vorhandene persönliche Varianten, fehlende eigene Pools, fehlende Datei, unklarer/teilweiser Bestand und sprachunabhängiger Altbestand getrennt anzeigen. Keine Prozentabdeckung oder behauptete Laufzeit-Fallback-Garantie; unbekannte Standardquellen bleiben unbekannt. Keine KI-Anfrage oder Schreiboperation beim Einlesen. CI erfolgreich (PR #99), Praxisabnahme offen.
- [x] Deutsch, Englisch und Französisch gemeinsam verwalten; vorhandene Übersetzungen erhalten (U05, persönliche Sprachpool-Übersicht und bestehender Übersetzungsmodus; Praxisabnahme offen).
- [x] C04 (unveröffentlicht): lokale, charakterübergreifende Vorlagenbibliothek im Profil-Editor. Fünf integrierte unveränderliche Stil-Ausgangspunkte (ausgewogen, rustikal, episch, sarkastisch, naturverbunden); sechs vorhandene Regler frei nachjustierbar. Eigene benannte Stile aus dem Entwurf speichern und optional das Sprachstil-Feld einschließen, einzeln als JSON importieren/exportieren. Nur Regler plus ausdrücklich gewählter Sprachstil ändern sich im Entwurf.
- [x] C04: benannte vollständige RP-Profilkopien lokal speichern, prüfen, importieren/exportieren (bestehendes portables Profilformat), gezielt anwenden/löschen. Name des Zielentwurfs standardmäßig beibehalten, übrige Profilfelder nur nach Bestätigung ersetzen. Maximal 128 eigene Vorlagen, keine automatische Übernahme von Bezugspersonen-Adressbüchern, WoW-/Accountdaten, persönlichen Texten oder Zugangsdaten. Bibliothek separat mit Konfliktprüfung atomar speichern; Charakterentwurf erst bei ausdrücklichem „Speichern“ übernehmen. Keine KI-Anfrage. CI erfolgreich (PR #100), Praxisabnahme offen.
- [x] C05 (unveröffentlicht): portables Charakterpaket im gemeinsamen Charakter-Arbeitsbereich. Ausgewählte Bestandteile einer lokalen Momentaufnahme exportieren: Profil, portable Bezugspersonen, persönliche lokalisierte Textpools je AddOn, nachweisbare Textpriorität sowie explizite unterstützte RP-Ausgabesprache (deDE/enUS/frFR). Sprachunabhängiger Altbestand, unlesbare Inhalte, fremde SavedVariables-Einstellungen, lokale Account-/Pfadbindungen, Kontakt-IDs/Verknüpfungen/letzte KI-Auswahl und Zugangsdaten nicht exportieren. Fehler/ausgelassene Komponenten ausweisen.
- [x] C05: Paket auf ausdrücklich gewählten Zielcharakter anwenden. Einzelne Bestandteile auswählen und vor jedem Speichern prüfen, kein dateiübergreifendes Alles-oder-nichts-Versprechen. Texte je AddOn/optional Sprache (nur fehlende oder passende Pools ausdrücklich ersetzen), Priorität und Ausgabesprache mit bestehender Prozess-, Konflikt- und Sicherungsprüfung; keine neuen SavedVariables erzeugen. Profil nach Vorschau übernehmen (RP-Name standardmäßig behalten, bestehendes Profil sichern); Bezugspersonen nur fehlende RP-Namen ergänzen, bestehende Kontakte und aktive Auswahl nicht ändern. Alle Operationen offline. CI erfolgreich (PR #101), Praxisabnahme offen.
- [ ] Spätere Charakterpaket-Erweiterungen: Tagebuch, weitere nachgewiesene Einstellungen und gegebenenfalls komfortabler Wiederherstellungsassistent für mehrere Dateien; keine automatische KI-Übernahme.
- [x] C06 (unveröffentlicht): Vor KI-Freigabe Anzahl Anfragen, grobe Eingabetokenschätzung aus der tatsächlichen Nutzlast, Summe der Ausgabelimits und modellbezogene USD-Schätzung bei hinterlegten Preisen zeigen. Lokale Preisliste je exakter OpenAI-Modellkennung, optional bestätigter Cache-Preis, einstellbare Warnschwellen für Tokens, Anfragen und USD. Mehrere Cloud-Anfragen ohne Preisangaben warnen; Warnung bei Sammlung/Übersetzung ausdrücklich bestätigen. Keine Preis- oder Kontostandsabfrage, kein verlässliches Kostenlimit.
- [x] C06: Nach dem Lauf tatsächlich gemeldete Ein-/Ausgabetokens, bekannte Cache-Eingabetokens und aus den hinterlegten Preisen errechneten Betrag zeigen; bei fehlender Nutzung keine Kostenfreiheit behaupten. Auch unvollständige/ungültige Antworten zählen, sofern Nutzungsdaten vorliegen. Gilt für Charakterwerkstatt (einschließlich Sammlungen/Übersetzung/Fortsetzung), Sprachvergleich, Arbeitsassistent und Generierungstest; Ollama lokal ohne direkte OpenAI-Gebühr, keine lokalen Strom-/Hardwarekosten. Nur aktueller Lauf, keine historische Rechnung, keine versteckten Wiederholungen. CI erfolgreich (PR #102), Praxisabnahme offen.
- [x] C07 (unveröffentlicht): „Textqualität…“ für den gewählten Charakter und das gewählte AddOn, alle drei lokalisierten persönlichen Sprachbestände. Technische Vertragsprüfung, genaue Dubletten und Wiederverwendung (NFC/Leerraum), fehlende persönliche Sprachvarianten derselben Schlüssel/Kontext-Identität nur bei vollständig lesbarer Datei; keine Aussage über Standardübersetzungen oder Laufzeit. Altbestand und unklare Daten kennzeichnen. Originale bleiben unverändert.
- [x] C07: optionale KI-Stichprobe von 1–8 ausdrücklich markierten Zeilen eines vollständig lesbaren Pools, mit optional freigegebenen Profilfeldern/Stilreglern und bis zu vier gespeicherten Kontaktbeziehungen (nur Namen/Beschreibungen). Wiederholungen, Lore, Stil und Kontakteinbindung als unverbindliche, validierte Hinweise mit konkreten Originalzeilennummern. Vorschau, Kostenfreigabe, Nutzungsanzeige, Abbruch, keine Wiederholung oder Speicherung. Keine automatische Überarbeitung; bestehende Editierwege bleiben getrennt. CI erfolgreich (PR #103), Praxisabnahme offen.

Allgemeine AddOn-Quelldateien und charaktergebundene SavedVariables bleiben technisch getrennt. Bestehende Editor-, Import-, Export- und Backup-Funktionen dienen als Grundlage.

## 6. 3.0 – UX/UI und Zugänglichkeit

### 6.1 Zwei wählbare Oberflächen

| Anwenderansicht | Expertenansicht |
| --- | --- |
| Charaktere und Aufgaben im Mittelpunkt | Vollständige bestehende technische Arbeitsweise |
| AddOns entdecken, installieren, aktualisieren | Dateien, Textschlüssel, Aliasse und Projektstruktur |
| Persönliche Texte manuell pflegen | Alle Lese-, Bearbeitungs- und Prüffunktionen |
| KI-Texte erstellen, verbessern und übersetzen | Detaillierte Konfiguration und Entwicklung |
| Geführte Schritte und kontextbezogene Hilfe | Direkter Zugriff ohne erzwungene Assistenten |

- [x] UX-Grundlage (unveröffentlicht): jederzeit zwischen Anwender- und Expertenansicht per Werkzeugleiste oder Menü „Ansicht“ wechseln; ausdrücklich gewählte Ansicht in lokalen Qt-Benutzereinstellungen merken. Ursprünglicher Startstandard war die Expertenansicht (durch A03a unten geändert); expliziter Projektstart per Kommandozeile nutzt den Expertenmodus nur für die Sitzung.
- [x] Vereinbarte Produktentscheidung (01.01.2027), umgesetzt in A03a: Anwenderansicht als Standard bei fehlendem gespeichertem Ansichtswert (neue und bisher unkonfigurierte Benutzerprofile); gültige gespeicherte Ansichten, bisheriger Experten-Fallback für ungültige Werte und temporärer Projektstart per Kommandozeile bleiben erhalten. Keine automatische Migration oder Installeränderung. Erststart-/Upgrade-Nachtest offen.
- [x] Gemeinsame Hauptfenster-Navigation: aufgabenorientierte Startseite, seitliche Anwendernavigation und dieselben bestehenden Charakter-/AddOn-/KI-Workflows. Experteneditor bleibt dieselbe Instanz, inklusive ungespeicherter Pooländerungen und Übersetzungszuordnungen; Quelltextaktionen und Shortcuts in der Anwenderansicht gesperrt. Kein automatischer Projekt-/WoW-/KI-Schreibzugriff durch Ansichtswechsel. CI erfolgreich (PR #104), Praxisabnahme offen.
- [ ] Für Einsteiger möglichst keine Lua-Dateinamen, internen Schlüssel oder SavedVariables-Begriffe voraussetzen.
- [ ] Optionaler geführter Einstieg: WoW-Installation erkennen, Charaktere ermitteln, geeignete AddOns auswählen und bei Bedarf KI-Anbieter einrichten.

### 6.2 Aufgabenzentrierte Startseite und Navigation

| ID | Arbeitsbereich |
| --- | --- |
| U01 | Meine AddOns – Installation, Updates, Status (implementiert, Abnahme offen) |
| U02 | Meine Charaktere – Profil, Beziehungen, Lore (implementiert, Abnahme offen) |
| U03 | Meine RP-Texte – persönliche Pools, Priorität, manuelle Bearbeitung (implementiert, Abnahme offen) |
| U04 | KI-Textwerkstatt – erstellen, überarbeiten, ergänzen, Sammlungen (implementiert, Abnahme offen) |
| U05 | Übersetzungen – DE/EN/FR (implementiert, CI grün, Praxisabnahme offen) |
| U06 | RP-Simulator – kontrollierte Vorschau (gemergt, Windows-CI in U07 grün, Praxisabnahme offen) |
| U07 | Sichern und übertragen – Paketexport, Wiederherstellung (gemergt, CI grün, Praxisabnahme offen) |
| U08 | Einstellungen, Hilfe, Feedback und Unterstützung (gemergt, CI grün, Praxisabnahme offen) |

- [x] Erste seitliche Anwendernavigation und Startseite: Meine AddOns, Charaktere & RP-Texte, WoW-Installation, KI-Einstellungen und Hilfe. U01–U08 werden schrittweise vertieft, keine doppelten Editoren.
- [x] U01: Integrierter AddOn-Arbeitsbereich, lokale Übersicht und Statusfilter, explizite WoW-Zielauswahl, lokaler/Online-Abgleich und Übergang in denselben Charakter-Arbeitsbereich. Bestehende geprüfte Vorgänge gemeinsam mit Expertendialog; Navigation und Schließen während laufender Vorgänge gesperrt. Alle sieben CI-Workflows erfolgreich (PR #105), praktische Abnahme offen.
- [x] U02: Eigener Charakter-Arbeitsbereich mit gemeinsamer Client-/Charakterauswahl und getrenntem RP-Textbereich. Lokale Profil-, Lore-, Stil- und Kontaktübersicht unabhängig vom AddOn-Bestand; vorhandene Editoren und sichere lokale Speicherpfade wiederverwenden. Kontaktverwaltung ohne aktive KI-Auswahl; keine automatische Ersatzwahl bei verschwundenem Charakter, keine Übermittlung. Alle sieben CI-Workflows erfolgreich (PR #106), praktische Abnahme offen.
- [x] U03: Manuelle persönliche Textpflege im gemeinsamen Editor mit expliziter Charakterauswahl und lokal belegten/unklaren AddOns, optional vollständiger unterstützter Liste. Verständliche Sprach-/Bereichs-/Kontextfilter, Originalschlüssel zugänglich und lesbare Schlüsselform durchsuchbar, eigene/Alt-Poolzahlen und Vorschau, Priorität sowie direkte manuelle Werkzeuge. Vorhandene Prüfvorschau, Schreibschutz, WoW-Prozessprüfung und Backup unverändert; weitere Werkzeuge weiterhin erreichbar. Alle sechs CI-Workflows des finalen Commits erfolgreich (PR #107), praktische Abnahme offen.
- [x] U04: Eigene KI-Textwerkstatt mit gemeinsamer Client-/Charakter-/AddOn-Auswahl, lokaler Profil-/Datei-/Arbeitsstandsanzeige und Aufgaben-Einstiegen für Einzelentwurf, fehlende Pools, neue Varianten, Überarbeitung (vier Ziele) und Sammlungsarbeitsstand. Sprache und Aufgabe als Voreinstellungen in den vorhandenen Dialogen; explizite Poolwahl und Freigabe, keine KI-Anfrage, Speicherung oder Wiederherstellung beim Öffnen. Bestehende Sammlungs-, Wiederaufnahme-, Kosten-, Konflikt- und Speicherprüfungen erhalten. Alle sechs CI-Workflows des finalen Commits erfolgreich (PR #108), praktische Abnahme offen.
- [x] U05: Eigener Übersetzungsbereich mit gemeinsamer Client-/Charakter-/AddOn-Auswahl, persönlichen Sprachpool-Varianten je Schlüssel/Kontext für DE/EN/FR, Quell-/Zielvorschau, allen sechs Richtungen und Status-/Suchfiltern. Vollständigen Bestand und belegte Ziele mit bestehender Sammlungsprüfung sowie fehlende/inkompatible/unklare Ziele unterscheiden; vorhandene Zielpools und Altbestand erhalten. Richtung im vorhandenen Übersetzungsmodus voreinstellen, ohne automatische Poolmarkierung, KI-Anfrage, Speicherung oder Wiederherstellung. Geänderte Dateien erneut prüfen; Arbeitsstand, Nutzdaten-/Kostenfreigabe und sichere Übernahme unverändert. Alle sechs CI-Workflows des finalen Commits erfolgreich (PR #109), praktische Abnahme offen.
- [x] U06: RP-Simulator im gemeinsamen Charakter-Arbeitsbereich, lokale persönliche und literale Standardpools pro Sprache/Schlüssel/Kontext, Ziel-/Dämon-Testnamen, Einzelvariante oder Zufallsprobe, Testpriorität und nachvollziehbare Quellenauswahl; keine Schreib-/KI-/Lua-Aktionen, erneute Quellenprüfung vor Ausgabe. Keine tatsächlichen Cooldowns, Auslöser oder komplexen Runtime-Rückfälle. PR #110 gemergt; sechs Workflows am ersten Commit, fünf am finalen Commit erfolgreich. Windows-Workflow im finalen Stand fehlerhaft eingerückt; Korrektur in U07: alle sechs Workflows des finalen PR #111 erfolgreich, inklusive U06-Tests im Windows-Workflow. Praxisabnahme offen.
- [x] U07: Eigener Bereich Sichern und übertragen mit gemeinsamer Zielauswahl. Vorhandenes C05-Charakterpaket getrennt von AddOn-Textsammlung und lokalen Sicherungen zugänglich; explizite Component-/Pool-Prüfung, keine neuen SavedVariables. Sicherungsübersicht pro Charakter/AddOn, Zeit/Größe/Dateiname, keine Vorauswahl, erneute Listenkontrolle vor Wiederherstellung; bestehender Änderungsplan und Schreibschutz unverändert, auch bei fehlender/unlesbarer Zieldatei. Alle sechs CI-Workflows des finalen Commits erfolgreich (PR #111); praktische Abnahme offen.
- [x] U08: Zentraler Bereich Einstellungen und Hilfe (ohne erforderliche WoW-Auswahl), lokale Version/Build, zuletzt gewählter Charakter-Client, KI-Anbietervorgabe ohne Zugangsdaten/Modellkennung oder Zugriffstest, vorhandener App-Update-/Startprüfungsstatus. Direkte Einstiege in etablierte WoW-/KI-/Update-/Hilfe-/Diagnose-/Feedback-/Unterstützungsdialoge und expliziter Ansichtswechsel; keine automatische Anfrage, kein automatisches Issue oder Öffnen externer Links, keine neuen Präferenz-/Schreibpfade. Alle sechs CI-Workflows des finalen Commits erfolgreich (PR #112); praktische Abnahme offen. U01–U08 als Aufgabenbereiche gemergt; Querschnittsthemen und Release-Abnahme bleiben offen.
- [x] A01: Bereichsübergreifender GUI-Regressionstest mit synthetischen Clients/Charakteren, eindeutiger Zielauswahl, vertraulichen Daten ausgeschlossen, keine realen Onlineaktionen und unveränderte Testdateien/Entwürfe. Windows-CI erzeugt eine getrennte Bildstrecke mit Größen- und Commit-Manifest. [UX-Abnahmeplan](abnahme/ux-arbeitsbereiche.md) dokumentiert technische und praktische Prüfungen. PR #113 gemergt, 7/7 Workflows des finalen Commits erfolgreich; Bildstrecke vollständig, visuelle Abnahme offen.
- [ ] A02: Bildstrecke sichten, Layout-/Navigationsmängel priorisieren und beheben; echte Windows-Bedienung (einschließlich Skalierung/Tastatur) gemeinsam abnehmen.
  - [x] A02a: 18 A01-Vorschauen gesichtet: 1944 statt 1024/1320 Widget-Breite, nur Kästchen statt Buchstaben. Scrollbare Arbeitsbereiche und Navigation, kompaktere Zeilen, native Windows-Qt-Bildstrecke, Pflichtprüfung von Glyphen und tatsächlicher Fenstergröße implementiert; PR #114 gemergt, 7/7 Workflows erfolgreich; alle 18 PNGs mit Sollgröße und lesbarer Schrift bestätigt.
  - [x] A02b: Alle 18 neuen Windows-PNGs gesichtet; UI-02c (unnötige Tabellenhöhe, gekürzte Zellen, Aktionen unterhalb des Ausschnitts) identifiziert. Aktivseitenabhängiges Layout, kompakte Tabellen, oben platzierte Textpool-/Übersetzungsaktionen und Prüfung realer Scrollwege implementiert.
  - [x] A02c (technisch): PR #115 gemergt, 6/6 Workflows erfolgreich, neue 18/18 Bilder gesichtet; 42/42 protokollierte Aktionen vollständig erreichbar (32/42 initial sichtbar). Wiederverwendbarer synthetischer Testbestand und [Windows-Kurztest](abnahme/ux-kurztest.md) für die praktische Übergabe.
  - [ ] A02c (Praxis): Reale Windows-Bedienung (einschließlich Skalierung/Tastatur, sicherem Testbestand und Dialogen) dokumentieren. Kein Release vor Freigabe.
  - [x] A02d / UI-02d (technisch): PR #117 gemergt, 6/6 PR- und Main-Workflows erfolgreich. Deutsche Qt-Standardtexte und KI-Dialogtitel zentral vereinheitlicht, Sprachdatei in EXE; deutsche Abbruchbeschriftung in weiteren Dialogen praktisch sichtbar. Vollständige Sprach-/Dialog-Praxisprüfung offen.
  - [x] A02e / UI-02e–UI-02f: Erster lokaler Kurztest durch U01–U08 (siehe [Einzelbefunde](abnahme/ux-arbeitsbereiche.md)). Neutrale Fortschrittsanzeige vor Start, konsistente Singular-/Pluraltexte und lesbarer Textvergleich für geänderte Transfer-Pools mit zusätzlichem technischem Diff umgesetzt. PR #118 gemergt, 6/6 PR- und 6/6 Main-Workflows erfolgreich; Leerlauf und Textvergleich praktisch nachgeprüft, Singular/Plural per CI.
  - [x] A02f (gezielte Praxisfälle): Beide Testinstallationen mit insgesamt vier gleichnamigen Figuren getrennt angezeigt. Bestätigtes Schreiben, neue Sicherung, Wiederherstellung, Sammlungsexport, konfliktfreier Import nur fehlender Pools (einschließlich unverändertem Bestand) und Ablehnung einer veralteten Speichervorschau praktisch nachvollzogen. [Einzelbefunde und Einschränkungen](abnahme/ux-arbeitsbereiche.md) dokumentiert; keine App-Änderung und kein Release.
  - [x] A02g / UI-02g: Gezielte praktische Fälle der Prozesssperre und komponentenweisen Charakterpaket-Übertragung zwischen Installationen bei bestätigter Testumgebung nach PR #120 dokumentiert. Eindeutigen Installationspfad im Paketdialog und den lokalen Profil-/Kontaktprüfdialogen ergänzt; PR #121 gemergt, 6/6 Main-Workflows erfolgreich; Paketdialog praktisch nachgeprüft, beide lokalen Prüfdialoge zusätzlich im Rahmen von A02j gesichtet.
  - [x] A02h / UI-01, UI-02h: Installationspfad im Paketdialog, Entwurfserhalt beim Wechsel und gemerkte Ansicht nach Neustart praktisch bestätigt (siehe Einzelbefunde). Nativen Qt-Änderungsmarker korrigiert, Regressionstest ergänzt; PR #122 gemergt, 6/6 PR- und 6/6 Main-Workflows erfolgreich; bisherige Qt-Warnung im Nachtest nicht erneut aufgetreten.
  - [x] A02i (gezielte Sicherheits-/Transferfälle): Bei bestätigtem Quellstand nach PR #122 und dokumentierter Windows-/Anzeigeumgebung Priorität ändern und importieren, abweichende Ausgabesprache importieren, gezielt DE-Pools ersetzen, Altbestand schützen, Pool löschen und wiederherstellen sowie Charakterumbenennung ohne automatische Ersatzwahl einschließlich separater Delta-Text-/Sicherungsanzeige praktisch nachvollzogen. [Einzelbefunde und Einschränkungen](abnahme/ux-arbeitsbereiche.md) dokumentiert; keine App-Änderung und kein Release.
  - [x] A02j / UI-02i: Beide lokalen Profil-/Kontakt-Prüfdialoge mit Zielpfad, explizite RP-Namensübernahme und ergänzender Kontaktimport praktisch bestätigt. Kompakte Fenster in Meine Charaktere/Meine RP-Texte und Tastaturgrundbedienung gesichtet. PR #124 gemergt, 6/6 PR- und 6/6 Main-Workflows erfolgreich. Enter-Komforterweiterung praktisch nicht durchgängig bestätigt; Entscheidung in A02k. [Einzelbefunde](abnahme/ux-arbeitsbereiche.md).
  - [x] A02k: Native Qt-Tastaturbedienung als Soll, globalen Enter-Filter aus PR #124 entfernt; Standardtasten dokumentiert und GUI-Regressionen angepasst. PR #125 gemergt, 6/6 PR- und Main-Workflows erfolgreich; praktischer Nachtest der Leertaste, des RP-Texteditor-Zeilenumbruchs mit Abbruch und der zwei ausgewählten Ansichten bei 150 % positiv.
  - [ ] A02 (Restabnahme): weitere Ziel-/Schreibvarianten (u. a. vollständiges Entfernen einer Figur und alte Sicherungsauswahl), weitere kompakte Seiten/Dialoge, übrige DPI-Stufen/Seiten, vollständige Fokusfolge/Sprachdialogprüfung. Echte KI-/WoW-/Update-/Installer-Prüfungen separat freigeben. Keine vollständige Abnahme behauptet.
- [ ] A03a: Startstandard wie vereinbart auf Anwenderansicht bei fehlender Ansichtsvorliebe umstellen. Regressionen Erststart, gespeicherte Ansichten, ungültige Altwerte und Projektstart; Windows-CI und praktischer Nachtest offen.
- [ ] A03b: Releasenumfang/Versionsnummer gemeinsam festlegen, verbliebene Abnahmepunkte priorisieren und separaten Release-/Installer-/Signierungsprozess und Upgrade-Abnahme durchführen.
- [ ] Zentrale Aktionssuche (z. B. Strg+K); Suche nach lesbaren Fähigkeitsnamen und technischen Schlüsseln.
- [ ] Charakterzentrierte Navigation weiter vertiefen: U03 zeigt lokal belegte AddOns und unterstützte Textarten; Live-Ladestatus nicht bekannt, bestätigte lokalisierte Fähigkeitsnamen und weitergehende Aufgabenfilter offen.
- [x] Aufgabenbezogene KI-Presets (U04): fehlende Texte ergänzen, Varianten erzeugen, Charakterstimme, Stil, Kürze oder Abwechslung verbessern. Übersetzungsarbeitsbereich in U05 umgesetzt.
- [ ] Kontextbezogene Hilfestellung, geführte Arbeitsabläufe, konsistente Begriffe und Buttons; möglichst wenige Dialogverschachtelungen.
- [ ] Sichtbare Zustände: WoW läuft/beendet, SavedVariables geändert, Entwurf vorhanden, noch ungespeicherte Änderungen, Sicherung.
- [x] RP-Simulator (U06) mit ausgewähltem Charakternamen, RP-Schlüsseln, Textvarianten, Kontext, Ziel-/Dämonplatzhaltern, Sprache und kontrolliertem Prioritäts-Testmodell. Keine Garantie für reales Ingame-Verhalten.
- [ ] Tatsächliche Runtime-Auslöser, Cooldowns und weitere Rückfallregeln später separat verifizieren, bevor sie gegebenenfalls in einer erweiterten Simulation abgebildet werden.

### 6.3 Designsystem, Barrierearmut und technische Leitlinien

- [ ] Python und PySide6/Qt Widgets als Grundlage beibehalten, bestehende Komponenten wiederverwenden.
- [ ] Qt Quick/QML nur bei nachweislichem Nutzen anhand eines kleinen Prototyps evaluieren; kein weiterer GUI-Stack als Selbstzweck.
- [ ] Gemeinsame Programmlogik/Domänen- und Serviceschicht für beide Ansichten; UI-Zustände sauber von Daten und Schreiboperationen trennen.
- [ ] Einheitliche Typografie, Farben, Icons, Abstände, Dialoge, Benachrichtigungen, Karten, Status- und Fortschrittsanzeigen.
- [x] Gemeinsame Hauptfenster-Navigation über QStackedWidget und vorhandene Editor-/Charakterreiter; kein GUI-Stack-Wechsel.
- [ ] Hell-/Dunkelmodus, skalierbare Schrift, ausreichend kontrastreiche Zustände, verständliche Tooltips, Tastaturbedienung, Screenreader-taugliche Beschriftungen; Fenstergrößen und Ansichten merken.
- [ ] Benutzeraufgaben mit wenigen Schritten erledigen, ohne die sicherheitsrelevanten Prüfungen wegzulassen.

### Änderungshistorie und Wiederherstellung persönlicher Textsammlungen

- [ ] Lokale nachvollziehbare Historie für persönliche Texte und Sammlungen
  mit Datum, betroffenen Pools und verständlichem Vorher/Nachher-Vergleich.
- [ ] Gezielte Wiederherstellung bzw. Rückgängig-Funktion mit Vorschau,
  bestehender Konflikt-/WoW-Prozessprüfung und Sicherung vor jeder Übernahme.

## 7. Spätere kreative Erweiterungen

- [ ] Charaktertagebuch: wichtige Erlebnisse, Abenteuer, Begegnungen, Begleiterwechsel und persönliche Erinnerungen festhalten.
- [ ] Charakterentwicklung: ausgewählte Erlebnisse freiwillig in künftige Textgenerierung einfließen lassen; Lore nicht automatisch umschreiben.
- [ ] Soziales RP-Netzwerk: dauerhaft verwaltete Kontakte, Familienbeziehungen, Freundschaften und Rivalitäten; optional Übersicht der Verbindungen.
- [ ] Stilbibliothek und Charakterpakete weiterentwickeln, um kreativen Austausch zwischen Spielern zu erleichtern.
- [ ] Ausbau sprach- und AddOn-übergreifender Generierung, insbesondere manuelle/Erweiterungsschlüssel, sofern technische Kontexte eindeutig belegt sind. Derzeitige Pool- und Sicherheitsgrenzen nicht ungeprüft aufheben.

## 8. Qualitäts- und Sicherheitsanforderungen (für alle Phasen)

- [ ] UX als Akzeptanzkriterium für jedes Arbeitspaket: klare Bezeichnungen, auffindbare Aktionen, verständliche Fehler, wenige unnötige Schritte und brauchbare Zustände auch bei Abbruch.
- [ ] Regressionstests für bestehende Editorfunktionen und installierte AddOns; vollständiger Expertenmodus bleibt nutzbar.
- [ ] Unabhängigkeit lokaler Charaktere über Installation, Account, Realm und Charakter; keine hart codierten RP-Namen.
- [ ] Bestehende WoW-Prozessprüfung, SavedVariables-Snapshot-Prüfung, Sicherungen und atomare Schreibvorgänge erhalten.
- [ ] Sprachunabhängigen Altbestand und nicht gewählte Textpools schützen; nur explizit bestätigte Änderungen übernehmen.
- [ ] Credentials ausschließlich über den vorgesehenen sicheren Mechanismus; keine API-Keys in Exporten, Diagnose, Protokollen oder Issues.
- [ ] Provider- und Modellwahl sowie Daten- und Kostentransparenz; KI bleibt optional. Keine wiederholten oder kostenpflichtigen Anfragen ohne ausdrückliche Freigabe.
- [ ] Offline-/Fehlerzustände, Abbruch, Datenkonflikte, Neustart und Wiederherstellung testen.
- [ ] Windows-Installer und Upgrade praktisch prüfen; echte Windows-/WoW-/KI-Tests klar von simulierten Tests unterscheiden.
- [ ] Dokumentation, Changelog, Installer-Version, Tests und Release-Assets je Änderungspaket aktuell halten.

## 9. Empfohlene Umsetzungsreihenfolge

1. **Ideen weiter sammeln** und Entscheidungen zu Prioritäten, Umfang und Unterstützungslinks fortschreiben (laufend).
2. **P0: Basis und kurze Fehlerbehebung.** OpenAI-Modellwahl/Fehlerdiagnose, App-Updateprüfung und sicherer Installer-Start, Feedback und Unterstützung. Unabhängige kleinere PRs bzw. Releases bevorzugen.
3. **P1: Arbeitsstandsicherheit und Beziehungen.** Wiederherstellbare KI-Entwürfe, Abgleich geänderter SavedVariables, dauerhafte Kontakte und begrenzte aktive Auswahl.
4. **P2: Charakterzentrierte Verwaltung.** Gemeinsame Komponenten, integrierte persönliche Texte, Inventur, Vergleich, Übersetzungen und Im-/Export.
5. **P3: UX/UI-Prototyp.** Hauptaufgaben und Navigationsentwurf mit realistischen Beispielen testen; Nutzerfeedback einholen. Die Prototyp- und Designarbeit kann bei Bedarf vor P2 beginnen, damit das Zielbild die Umsetzung lenkt.
6. **P4: Schrittweise Oberflächenintegration.** Designsystem, Anwenderansicht, Expertenansicht und gemeinsam verwendete Backend-Funktionen; Bedienbarkeits- und Regressionstests.
7. **P5: Kreative und analytische Erweiterungen.** Tagebuch, Stilbibliothek, Qualitätsprüfung, Kostenübersicht und weitere Ideen nach Priorität.

Jedes Arbeitspaket erhält klare Akzeptanzkriterien, Tests, Dokumentation und einen eigenständigen Pull Request, soweit sinnvoll. Erst nach geprüften Merges und erfolgreicher praktischer Abnahme erfolgt der jeweilige Release.

## 10. Offene Entscheidungen

- 2.6.2 bündelt S01–S13 und wurde signiert veröffentlicht. Die verbleibende praktische Abnahme steht in der [Release-Checkliste](releases/2.6.2-checklist.md).
- Modell-Standardvorgabe: bestehende Vorgaben und lokale Einstellungen bleiben in 2.6.2 unverändert; eine andere Standardvorgabe wird nur nach gesonderter Nutzerentscheidung übernommen.
- Welche UX-Prototypen zuerst getestet werden und ob Qt Quick/QML einen Mehrwert bietet.
- Freigegebene Unterstützungslinks: Amazon-Wunschliste und PayPal.Me; weitere Anbieter nur nach ausdrücklicher Freigabe.
- Ed25519-Verfahren für unabhängige Installer-Herkunft gewählt (S02a). Öffentlicher Produktions-Prüfschlüssel hinterlegt; praktische S02b-Abnahme auf neueren Release, mögliche Windows-Authenticode-Signierung und praktische Upgrade-Wiederherstellung offen.
- Welche zusätzlichen Ideen aus dem weiteren Spielbetrieb aufgenommen werden.

**S01:** PR #82 gemergt, CI bestanden. **S02a:** PR #83 gemergt. **S02b:** PR #84 gemergt; signierter Download und kontrollierter Installer-Start seit v2.6.2 veröffentlicht. Der öffentliche Produktions-Prüfschlüssel ist hinterlegt. PR #85 gemergt; alle sechs PR-Prüfungen inklusive Windows-CI bestanden. Erster signierter Release v2.6.2 veröffentlicht; praktische Upgrade-Abnahme bleibt offen. Dieser Fahrplan bleibt eine fortlaufende Planungsgrundlage.

**S03–S13:** Implementierungen gemergt; PR #95 schließt die S-Ausbaustufe ab (alle sechs PR-CI-Prüfungen erfolgreich). S03a bietet die Modellliste und explizite Wahl; die Entscheidung über einen neuen Standard bleibt offen. Release-Notizen und archivierte Abnahmecheckliste für 2.6.2 liegen vor. Die späteren Phasen C01–C07 und UX/UI 3.0 sind nicht Teil des veröffentlichten Releases. C01a–C07 sind gemergt (PR #97/#98/#99/#100/#101/#102/#103, CI erfolgreich), praktische Abnahme/Release offen. UX/UI-Grundlage folgt im nachfolgenden Entwicklungsstand.
