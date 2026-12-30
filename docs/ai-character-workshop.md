# AI Character Workshop – Entwicklungsplan für RPTextStudio 2.6.0

Ziel ist eine freiwillige, wiederverwendbare Charakterwerkstatt für persönliche
RP-Texte. KI ist eine zusätzliche kreative Unterstützung; manuelles Bearbeiten,
Importieren und Exportieren der vorhandenen Textsammlungen bleiben möglich.

## Phase 1: Lokaler Charakterprofil-Manager

- [x] Freie Grunddaten (RP-Name, Volk, Klasse, Geschlecht/Anrede, Spezialisierung,
  Berufe, Begleiter) und ausführliche Lore (Persönlichkeit, Beziehungen,
  Sprachstil, Musikvorlieben, unerwünschte Inhalte).
- [x] Sechs unabhängig gespeicherte Werte von 0 bis 100 für Humor, Dialekt,
  Pathos/Epik, Lore-Bezug, Ironie und Emote-Anteil der Klassen-AddOns.
- [x] Zuordnung anhand der lokalen Installation, des Accounts, Realms und
  Ingame-Charakterordners; AddOn-unabhängig, keine Ableitung einer Klasse aus
  einem installierten AddOn und keine Namen im Programmcode.
- [x] Versioniertes, eigenständiges JSON-Profil. Der Import ist ein Entwurf,
  der Export enthält keine automatische lokale Bindung, und Speichern und
  Löschen werden ausdrücklich ausgelöst; keine WoW-Datei wird geändert.
- [x] Validierung, Größenlimits, Verweigerung unbekannter Schemafelder,
  atomarer Austausch und Prüfung auf veraltete Bearbeitungsstände.
- [x] Dialog im Anwender-Modus unter Persönliche RP-Texte, dokumentierte
  Backend- und Offscreen-Qt-Tests.

### Datenvertrag

Das portable Format `rptextstudio-character-profile`, Schema 1, enthält
`profile` mit frei editierbaren Textfeldern und `style` mit den sechs
ganzzahligen Werten. Feldnamen und Grenzen sind in
`character_profiles.py` definiert. Das Format ist bewusst von Schema 1 der
persönlichen *Textsammlung* getrennt; die Formatkennung disambiguiert beide.
Beim Export werden keine automatischen lokalen Identifikatoren (Account,
Realm, Installationspfad, Hash der Zuordnung) und keine Zugangsdaten ergänzt.
Benutzertexte dürfen RP-Namen enthalten und sind beim Teilen zu prüfen.

Der lokale Dateiname des Profils basiert auf einem Hash des normalisierten
lokalen Charakterbezugs. Dieser ist nur zur Dateizuordnung gedacht, **nicht**
als anonymisierter externer Identifikator. Die Profilanlage erfolgt nur auf
explizites Speichern. Beschädigte oder fremde Formate werden nicht automatisch
zurückgesetzt, geänderte Snapshots blockieren Speichern und Löschen.
Bei einer verschobenen Installation oder umbenannten Figur das Profil
portabel exportieren bzw. auf den ausdrücklich gewählten neuen Bezug
importieren. Es existiert keine Migration der SavedVariables.

## Phase 2: KI-Generierungsengine (implementiert)

- [x] Aus der vorhandenen AddOn-Quelle und SpellRegistry einen konservativen
  lokalen Generierungsplan aus Sprache, Bereich, Schlüssel und Kontext erzeugen.
  Unbekannte Zauber und Zielkontexte werden nicht geraten.
- [x] Die ausgewählten Profilfelder und Stilwerte als Daten übergeben, niemals
  lokale Pfade, Account-/Realm-Zuordnungen oder SavedVariables versenden.
  Vor dem ersten Request anzeigen, welche Daten übermittelt werden.
- [x] Anbieterneutrale Schnittstelle; zunächst die bestehende OpenAI-Anbindung
  sinnvoll wiederverwenden. Modell konfigurierbar, Schlüssel nicht in Profilen
  bzw. Logs. Keine automatische oder wiederholte kostenpflichtige Anfrage.
- [x] Strukturierte, begrenzte Antworten strikt validieren: genaue erlaubte
  Pool-Identitäten, `%s`/`%p`/`%%` passend zur Runtime, Emotes nur in
  unterstützten Klassen-AddOns, Textlänge in UTF-8, leere Texte, Steuerzeichen,
  Duplikate und unbekannte Felder. Kein Ausführen vom Modell erzeugten Codes.
- [x] Unit-Tests mit stubbed Provider (keine echten API-Kosten).

### Erste Oberfläche und Grenzen

**KI-Textentwurf…** in Persönliche RP-Texte ermöglicht einen einzelnen Pool
(während die Engine bis zu acht pro Request unterstützt) und 1–8 Varianten.
Die ausgewählten Profilfelder und Stilwerte werden vor jedem Request gemeinsam
mit Anweisungen, Modell und Ausgabeschema angezeigt. Senden ist ausdrücklich
freiwillig. Seit 2.6.1 ist optional die benutzerlokale Windows-Anmeldeinformation
verfügbar; alternativ bleibt der Key nur im Speicher. Das OpenAI-Konto muss
getrennt vom ChatGPT-Abo für API-Nutzung eingerichtet sein. Der Adapter setzt
`store: false`; das ist keine Zusicherung über sonstige providerseitige
Aufbewahrung. Die Responses API wird mit `text.format` und striktem JSON-Schema
verwendet ([OpenAI-Dokumentation](https://developers.openai.com/api/docs/guides/structured-outputs)).
Ein abgelehnter, unvollständiger oder ungültiger Request erzeugt keinen Entwurf.

Quellenbelege stammen aus den bekannten Basisdateien im gewählten
installierten AddOn (keine Lua-Ausführung). Klassen-Zauber benötigen einen
passenden Registry-Schlüssel; unbekannte/nur manuelle Aktionsschlüssel,
Extensions, Rassen-/Klassenvarianten von RPChatMod und nichtliteral
aufgelöste Aliasse werden vorerst nicht angeboten. Paladin-GreaterBlessings
und der explizite Seal-of-Wisdom-Alias nutzen die vorhandene Konvention.
Ambient-Kategorien und MusicRP-Basispools folgen der
[geprüften Runtime-Baseline](personal-runtime-compatibility.md) und benötigen
lokale Literalquellen. Direkte MusicRP-Entwürfe sind bewusst zielunabhängig
(auch HexerRP); %p ist nur bei HexerRP und bei tatsächlichem Quellbeleg
möglich. `%%` bleibt ein zulässiges literales Prozentzeichen.
Es wird **keine Live-Zauber-/Client-Kompatibilität** garantiert.
Bei der Neuerzeugung verschickt die Engine keine vorhandenen RP-Textzeilen,
nur Pool-Identitäten und die aus ihnen abgeleiteten optionalen Platzhalter.
Der separate Überarbeitungsmodus (Phase 3a) übermittelt ausschließlich
explizit ausgewählte persönliche Originalzeilen.

Der Export nutzt das vorhandene Sammlungsformat und ist ausschließlich ein
Entwurf; die normale Importvorschau und WoW-Prozessprüfung bleiben Pflicht.
Seit Phase 4c sind auch Einzelanfragen abbrechbar; Schließen ist nach Beendigung des lokalen Workers möglich.
Keine automatische Wiederholung, keine direkte Übernahme neuer Entwürfe, keine Versionsanhebung.
Die Tests verwenden simulierte Antworten und lokale Quellfixtures;
ein echter API-Aufruf und die Windows-/WoW-Nutzerabnahme stehen aus.

## Phase 3a: KI-Überarbeitung vorhandener persönlicher Texte (implementiert)

- [x] Vorhandene lokalisierte persönliche Pools aus der exakt ausgewählten
  SavedVariables-Datei übernehmen, inklusive manuell gepflegter Schlüssel,
  die nicht in der SpellRegistry auftauchen. Keine neue Schlüsselzuordnung.
- [x] Vollständige Literalstruktur des ausgewählten Schlüssels und aktuellen
  Datei-Snapshot prüfen; sprachunabhängigen Altbestand und unvollständige
  Pools nicht zur Überarbeitung anbieten.
- [x] Bis zu acht Zeilen je ausdrücklicher Anfrage auswählen. Nur diese
  Originalzeilen, Überarbeitungsziel, optionaler Zusatzwunsch sowie bewusst
  ausgewählte Profildaten und Stilwerte übermitteln. Ohne Lore-Profil bleibt
  der Modus nutzbar. Auswahl und alle tatsächlich übertragenen Daten vor
  jedem Request zeigen, keine automatische Wiederholung.
- [x] Eigenes striktes Antwortschema aus Pool-Identität und indizierten
  Vorschlägen; dieselben Zeilenindizes, Platzhalteranzahlen und Emote-Typen
  pro Zeile erzwingen. Wiederholte Platzhalter im Original bleiben erhalten.
  Inhalt und Sprache sind durch den Nutzer zu prüfen.
- [x] Vergleich Original/Vorschlag, manuelle Nachbearbeitung mit erneuter
  Freigabe, mehrere explizit ausgelöste Anfragen für verschiedene Zeilen.
  Nur akzeptierte Änderungen in Originalreihenfolge und gleicher Anzahl
  übernehmen. Neue Duplikate auch gegenüber nicht gewählten Zeilen erkennen.
- [x] Übernahme über bestehenden Edit-Plan mit Datei-Diff, WoW-Prozessprüfung,
  eindeutiger Sicherung, Snapshot-Prüfung und atomarem Austausch. Andere
  persönliche Pools, sprachunabhängiger Bestand und Priorität bleiben erhalten.
- [x] Lokale Unit- und GUI-Tests mit stubbed Provider; kein echter API-Aufruf.
  Windows-/WoW-Abnahme steht weiterhin aus.

## Phase 3b: Generator für ganze Sammlungen und selektive Übernahme (implementiert)

- [x] Mehrfachauswahl von Sprachen und vorhandenen bzw. lokal belegten
  Fähigkeiten, Ambient, MusicRP und RPChatMod-Pools für ein ausgewähltes AddOn;
  Variantenanzahl und Modus. Vollständige Vorschau aller Anfragen.
- [x] Sequenzielle, abbrechbare Anfragen im Hintergrund: maximal 24 Anfragen
  und 512 Vorschläge je Lauf, bis zu acht Pools oder acht Originalzeilen je
  Anfrage. Fehler oder Abbruch stoppen weitere Anfragen und erhalten bereits
  validierte Vorschläge; keine automatische Wiederholung. Eine bereits
  gesendete API-Anfrage kann auch nach Abbruch berechnet werden.
- [x] Einzelne Vorschläge bearbeiten und freigeben; Sammelfreigabe bewusst
  auslösen. Vorhandene persönliche Pools standardmäßig erhalten; Erweitern,
  Ersetzen oder Überarbeiten als ausdrücklich ausgewählter Änderungsmodus.
- [x] JSON-Export vollständiger Zielpools und sichere Übernahme über vorhandenen
  Sammlungstransfer: Änderungsvorschau, WoW-Prozessprüfung, Sicherung und atomarer
  Austausch. Persönliche Textpriorität und andere Einstellungen unverändert.
  Ohne bestehende SavedVariables-Datei nur Export.
- [x] Lokale Backend-/Qt-Tests mit Testprovider, einschließlich Abbruch.
  Windows-/WoW-Abnahme und echter Provider stehen aus.
- [x] S05: SavedVariables im Sammlungsdialog neu einlesen, strikt auf
  denselben Charakter und dasselbe AddOn begrenzt. Unveränderte Vorschläge und
  Freigaben erhalten, Konflikte auf Ziel- bzw. Übersetzungsquellpool-Ebene
  sperren. Ergänzen/Ersetzen nach bestätigtem Vergleich erneut freigeben;
  andere Konflikte bleiben gesperrt. Entwürfe (inklusive manueller Änderungen)
  als Klartext kopieren; keine importierbare Sammlung aus veraltetem Snapshot,
  keine neuen KI-Anfragen durch den Abgleich. Normale Transfer-/Backup- und
  WoW-Prozessprüfung unverändert.
- [x] S06: Nach ausdrücklicher Anfragefreigabe wird ein lokaler Arbeitsstand
  automatisch gesichert; nach jeder erfolgreichen Teilantwort, Textbearbeitung,
  Freigabe und jedem Konfliktabgleich aktualisiert. Beim erneuten Öffnen der
  KI-Sammlung desselben Charakters/AddOns Wiederherstellen oder Verwerfen wählen.
  Es gibt einen Arbeitsstand je WoW-Installation, Account, Realm, Charakter und
  AddOn. Schließen und JSON-Export behalten ihn; erfolgreicher Transfer oder
  bestätigtes Verwerfen entfernt ihn. Bei fehlgeschlagener Sicherung Hinweis,
  bei konkurrierender Änderung kein Überschreiben.
  Die lokale Datei (Standard: App-Einstellungsordner/character_workspaces) ist
  unverschlüsseltes RP-Textmaterial, aber enthält keine API-Zugangsdaten,
  vollständigen Prompts oder vollständigen SavedVariables. Wiederherstellung
  prüft Format, Zielpoolbelege und erneut die aktuellen SavedVariables. Sind
  lokale Quellen nicht mehr kompatibel, bleibt die Sicherung erhalten, bis eine
  Wiederherstellung möglich ist oder sie ausdrücklich verworfen wird. Keine
  automatische Übernahme, keine API-Anfrage beim Wiederherstellen.
  Einzelpool-Dialoge sind nicht umfasst.
- [x] S07: In „Vorschläge prüfen“ auf „N fehlende Anfragen fortsetzen…“
  klicken. Der ursprüngliche Pool-/Zeilenplan bleibt unverändert; aktuelle
  KI-Anbietereinstellungen, Profilfelder, Überarbeitungsziel und Bezugspersonen
  prüfen oder neu auswählen (die frühere vollständige Anfrage wurde nicht
  gespeichert). „Fehlende Anfragen prüfen…“ zeigt ausschließlich den noch
  offenen Anfrageteil. Erst nach erneuter Zustimmung senden. Alle erfolgreich
  gesicherten Anfrageergebnisse, manuelle Änderungen und Freigaben bleiben
  erhalten. Vor Fortsetzung SavedVariables und lokale Zielpoolbelege prüfen;
  bei Konflikten in offenen Anfragen bleibt der Restlauf gesperrt, bestehende
  Entwürfe können weiter geprüft/exportiert werden. Unbekannte bzw. nicht
  erfolgreich gespeicherte Antworten können serverseitig bereits berechnet
  worden sein. Pro Arbeitsstand kann nur ein lokaler KI-Lauf gleichzeitig
  aktiv sein. Vor jeder Folgeanfrage wird die validierte Antwort gespeichert;
  bei Sicherungsfehler keine weiteren Anfragen. Ein erfolgreicher Teilimport
  beendet den Lauf nach Warnung. Keine automatische Wiederholung; auch S06-
  Arbeitsstände sind kompatibel.
- [ ] Optionaler späterer Ausbau: AddOn-übergreifende Planung. Derzeit bewusst
  ein AddOn je Lauf, damit die Übernahme eine atomare Einzeldateioperation
  bleibt; separate Läufe für Klassen-AddOn und RPChatMod sind möglich.

## Phase 4a: Mehrsprachige Charakterstimme (implementiert)

- [x] deDE, enUS, frFR; Quellsprache und fehlende Zielpools explizit auswählen.
  Vorhandene Übersetzungen nicht anbieten; gleiche Schlüssel/Kontexte,
  lokal belegte Ziele und kompatible Platzhalter voraussetzen.
- [x] Individuelle Quelltexte als verbindliche Vorlage, optionaler ausgewählter
  Profilkontext ohne neue Stilvorgaben; natürliche sprachliche Anpassung
  anstelle einer bloßen Neugenerierung. Bedeutung und Stimme in jeder
  Sprache vom Nutzer prüfen; maschinell nicht garantiert.
- [x] Index, Anzahl, Zielidentität, Platzhalter und Emote-Typ unverändert;
  vollständige Freigabe je Zielpool, bei Fehler/Abbruch keine unvollständigen
  Pools exportieren oder speichern. Nur fehlende Zielpools importieren,
  Originale und vorhandene Übersetzungen unverändert.
- [x] Lokale Backend-/Qt-Regressionstests; echter Provider und
  Windows-/WoW-Praxistest weiterhin offen.

## Phase 4b: Charakterübergreifende Beziehungen (implementiert)

- [x] Freiwillige, gezielt ausgewählte weitere Lore-Profile in KI-Textentwurf,
  KI-Überarbeitung und KI-Sammlung inklusive Übersetzung. Lokales ausgewähltes
  Profil oder ausdrücklich geöffnete portable Datei; keine automatische
  Profilsammlung beim Öffnen der Werkstatt.
- [x] Bis zu vier Kontakte mit eindeutigem RP-Namen, gerichteter
  Beziehungsbeschreibung und einzeln freigegebenen Zusatzfeldern (24 KiB
  Gesamtkontext). Eigenständige Vorschau und Entfernen/Abbrechen.
  Mit S08/S09 optionaler dauerhafter lokaler Bestand separat zur aktiven Auswahl.
- [x] Sprachliche Berücksichtigung optionaler Beziehungen, ohne Kontakt
  als anwesend oder Ziel anzunehmen; Originalbedeutung in Revision/
  Übersetzung erhalten. Bestehende Validierungs- und Transferregeln
  weiterhin verbindlich. Semantische Qualität muss der Nutzer prüfen.
- [x] Backend-/Qt-Regressionstests mit Testprofilen und Testprovider;
  Windows-/WoW-Praxistest weiterhin offen.
- [x] S08/S09: separater, versionierter Beziehungsbestand je exaktem lokalen
  Hauptcharakter (WoW-Installation/Account/Realm/Charakter, AddOn-unabhängig).
  Bis zu 256 gerichtete Kontakte aus lokalen oder portablen Profilen; Name,
  Beziehungsbeschreibung und nur ausgewählte RP-Feldwerte als lokale Kopie.
  Auswahl der höchstens vier aktiven Kontakte bleibt getrennt, nie automatisch
  aktiviert. Letzte bestätigte Auswahl manuell laden, suchen, bearbeiten,
  entfernen (nur aktive Auswahl) oder löschen (lokaler Bestand). Änderungen
  erst mit „Auswahl übernehmen“ atomar speichern; Abbrechen lässt Datei und
  aktive Auswahl unverändert. Beschädigten/konkurrierend geänderten Bestand
  nicht überschreiben. Bei veränderten/fehlenden lokalen Profilen vor Nutzung
  der Kopie warnen; Aktualisieren nur auf ausdrückliche Aktion. Portable Kopien
  ohne Dateipfad, aktualisieren durch erneute Dateiauswahl. Nur gewählte
  Kontextdaten gehen nach separater Anfragefreigabe zur KI; lokale Referenzen,
  IDs und nicht aktivierte Kontakte niemals. Lokaler Bestand unverschlüsselt
  im App-Einstellungsordner (character_relationships). Keine automatische
  Änderung der Charakterprofile, SavedVariables oder KI-Arbeitsstände.
- [x] S10: optionaler Beziehungsvorschlag im Kontakteditor, gerichteter
  Kontext aus Hauptprofil und Kontaktprofil; Auswahl der Modellfelder für
  diese Anfrage unabhängig von gespeicherten Freigaben, beide RP-Namen
  sichtbar, bisheriger Text nur optional. DE/EN/FR; gemeinsame
  OpenAI-/Ollama-Konfiguration, Vorschau, Zustimmung, ein Request mit Abbruch
  und strikter JSON-/Längenprüfung (600 Zeichen, 48 KiB Eingabekontext).
  Fehlende Beziehung nur als mögliche Dynamik vorschlagen, keine erfundenen
  biografischen Tatsachen. Semantische Qualität muss der Nutzer prüfen.
  Bearbeitbarer Entwurf, ausdrückliche Übernahme in den Beziehungseditor,
  weiterhin normales Vormerken und „Auswahl übernehmen“ erforderlich.
  Keine Änderung der Profile, SavedVariables, gespeicherten Freigaben oder
  aktiven Auswahl durch die KI-Anfrage. Bei gespeicherten Kontakten sind nur
  die vorhandenen Kopiefelder verfügbar, bis das Profil ausdrücklich
  aktualisiert wird.


## Phase 4c: Anbieterwahl (implementiert)

- [x] OpenAI (Standard) und Ollama (lokaler Dienst) in allen drei
  Charakterwerkstatt-Dialogen, gleicher Schema-/Validierungsvertrag und
  explizite Anbieter-, Ziel-, Modell- und Datenvorschau.
- [x] Ollama nur numeric loopback (`127.0.0.1`) mit konfigurierbarem Port
  und Zeitlimit, ohne Schlüssel, Proxy oder Redirect. Installiertes Modell
  und deaktivierte Cloud ausdrücklich bestätigen; Serververhalten kann
  nicht verifiziert werden. Keine Modellinstallation, automatische
  Weiterleitung, Wiederholung oder Cloud-Fallback.
- [x] Abbruch auch für Einzelanfragen; Abbruch stoppt lokale Verarbeitung,
  nicht garantiert die Modellberechnung auf dem Server.
- [x] Backend-/Qt-Regressionstests mit simulierten Antworten und echtem
  HTTP-Loopback-Testserver. Dokumentation und Windows-CI ergänzt.
  Weitere Cloud-Adapter sind nicht Teil des 2.6.0-Umfangs.

## Komfort-Erweiterung 2.6.1: Zentrale KI-Einstellungen

- Gemeinsam genutzte, explizite Sitzungs-/Windows-Credential-Manager-Vorgabe
  für alle fünf KI-Einstiege; nur benutzerlokal, kein Profil-/Projektbezug.
- Getrennte, versionierte nicht geheime Anbieter-/Modellvorgaben;
  keine persistierte Ollama-Cloud-Bestätigung.
- Entfernen, Ersetzen und bewusster Metadaten-Zugriffstest ohne RP-Daten.
  Reale Windows-Speicherung und echter Modellzugriff vor Freigabe prüfen.
- Der folgende Abschnitt dokumentiert die Abnahme von 2.6.0 historisch.
  Bei 2.6.1 die Speicher-/Lösch- und Upgrade-Prüfungen zusätzlich durchführen.

## Release-Abnahme

Feature-Umfang der Version 2.6.0 abgeschlossen. Keine weiteren Funktionen vor
dem Release. Die Versionsanhebung allein veröffentlicht nichts.

- [x] Feature-Merge #78: alle sechs zugehörigen PR- und Main-Workflows
  erfolgreich, einschließlich [Windows-Installer-Build](https://github.com/Deathby-Snusnu/RPTextStudio/actions/runs/51958072714)
  und persönlicher Runtime-Kompatibilität. Diese Builds tragen noch 2.5.1.
- [x] Zentrale Quellversion 2.6.0 und Release-Dokumentation vorbereitet.
- [ ] Release-PR mergen; CI des neuen Main-Commits erfolgreich abschließen.
- [ ] Geprüften 2.6.0-Release-Entwurf mit Setup, Build-Identität und SHA-256
  über den [bestehenden Installer-Workflow](../WINDOWS-INSTALLER.md#manueller-release-entwurf-über-github-actions)
  erstellen. Keine automatische Veröffentlichung.
- [ ] Windows-Installation und Upgrade einschließlich Erhalt der Einstellungen,
  [Versions-/Commit-/Hash-Prüfung](../WINDOWS-INSTALLER.md) und Deinstallation
  entsprechend der dokumentierten manuellen Abnahme.
- [ ] Mit einem Testcharakter und lokal kompatiblen AddOns folgende Abläufe
  prüfen; reale Modellqualität und WoW-Client-Verhalten sind nicht durch die
  automatisierten Tests belegt.
  1. Profil speichern, erneut öffnen und portabel exportieren/importieren;
     einen zweiten Charakter wählen und unabhängige Profile überprüfen.
  2. Einen kleinen Einzelpool je Anbieter mit echten Zugangsdaten bzw. lokalem
     Modell erzeugen. Vorschau, Abbruch, Antwortprüfung und Export überprüfen.
     Keine produktiven oder vertraulichen Daten für den Test verwenden.
  3. Bestehende persönliche Texte überarbeiten; nur eine ausgewählte Zeile
     freigeben. Sammlungswerkstatt mit wenigen Testpools, fehlender Übersetzung
     und optionaler Bezugsperson erproben.
  4. WoW schließen, Diff prüfen, freigegebene Beispiele mit Sicherung speichern
     und neu einlesen. Nicht gewählte Zeilen, Pools, andere Charaktere und
     Einstellungen müssen unverändert bleiben. Bei laufendem WoW darf nicht
     gespeichert werden.
  5. Mit dem Testcharakter in WoW die passenden RP-Aktionen auslösen und
     persönliche Texte, Platzhalter und Emote-Ausgabe prüfen.
- [ ] Release-Notizen und alle Assets kontrollieren; Release bewusst
  veröffentlichen, wenn Paket- und Praxisabnahme bestanden sind.

Die automatisierten Provider-Tests nutzen Testantworten und lokale HTTP-
Testserver. Für echtes OpenAI werden ein eigener API-Key und API-Guthaben
benötigt; bei Ollama ein installiertes geeignetes Modell und ein lokaler Dienst
mit deaktivierter Cloud. RPTextStudio kann die interne Weiterleitung des
Dienstes nicht selbst verifizieren.


## KI-Kostenübersicht (C06, unveröffentlicht)

Unter **KI-Einstellungen → KI-Kosten / Preise …** lassen sich für die gerade
eingetragene OpenAI-Modellkennung eigene Preise hinterlegen (USD je Million
Eingabe-, Ausgabe- und optional Cache-Eingabetokens). Der Dialog ändert keine
Modell- oder API-Key-Vorgabe. Andere Modelle behalten ihre Preise; bei
abweichender Kennung gelten Preise nicht automatisch. Preise bitte selbst aus
der aktuellen Anbieterpreisliste übernehmen. Keine automatische Preisabfrage.
Die Datei `ai_cost_settings.json` neben den lokalen KI-Vorgaben enthält nur
Preise und Warnschwellen; keine Schlüssel, Profile, Prompts oder Verlauf.

Vor Freigabe: Anzahl Anfragen, grob geschätzte Eingabetokens (UTF-8-Länge der
tatsächlichen JSON-Nutzlast geteilt durch drei, einschließlich Schema und
Anweisungen; kein Modelltokenizer), Summe der Ausgabelimits und bei bekanntem
Preis eine Schätzung bei Ausschöpfung dieser Limits ohne Cache-Rabatt. Die
Eingabeschätzung kann zu hoch oder zu niedrig ausfallen. Warnungen gelten ab
standardmäßig zehn Anfragen, 100.000 geschätzten Tokens einschließlich
Ausgabelimits oder 0,50 USD geschätzten Kosten; alle drei Werte sind lokal
änderbar. Mehrere Cloud-Anfragen ohne Modellpreis warnen unabhängig davon.
Bei Sammlungen und Übersetzungen muss der Warnhinweis zusätzlich bestätigt
werden. Warnungen sind **keine Kostenobergrenze**.

Nach dem Versand: tatsächlich vom Anbieter gemeldete Eingabe- und
Ausgabetokens; bei OpenAI zählen Reasoning-Tokens bereits zur Ausgabe. Bei
gemeldetem Cache-Anteil und hinterlegtem Cache-Preis wird der Rabatt
berücksichtigt, sonst der normale Eingabepreis. Kosten sind lediglich nach
den eingetragenen Preisen berechnet, nicht die tatsächliche Rechnung. Bei
Timeout, Abbruch, fehlenden oder ungültigen Nutzungsdaten kann der Gesamtbetrag
unbekannt sein. Auch unvollständige/abgelehnte Antworten können Kosten
verursachen. Vorherige Läufe einschließlich wiederaufgenommener Checkpoints
sind nicht enthalten; der neue Versuch zeigt nur seinen eigenen Verbrauch.
Ollama meldet Prompt- und Ausgabetokens, soweit vorhanden; lokale Hardware-
und Stromkosten sind nicht eingerechnet. Keine zusätzlichen API-Aufrufe,
automatischen Wiederholungen oder Abfrage des Kontostands.

Die Übersicht gilt auch im normalen OpenAI-Sprachvergleich, Arbeitsassistenten
und beim synthetischen Generierungstest (keine RP-Daten). Einzelübersetzungen
haben 3000 Ausgabetokens je Sprach-Anfrage; ein erreichtes Limit kann die
Anfrage fehlschlagen lassen, ohne automatisch erneut zu senden.
Anbieterreferenzen: [OpenAI Responses API](https://platform.openai.com/docs/api-reference/responses/object),
[Ollama Chat API](https://docs.ollama.com/api/chat).


## Persönliche Textqualität (C07, unveröffentlicht)

Im Charakter-Arbeitsbereich den gewünschten Charakter und das AddOn auswählen,
dann **Textqualität…**. Der lokale Bericht prüft deDE/enUS/frFR des gewählten
AddOns, nicht die Standardquellen oder die effektive Laufzeitauswahl.
- Technik: bestehender persönlicher Textvertrag (Platzhalter, Kontext, Emote,
  Format, Länge); Hinweise mit Original-Zeilennummern.
- Dubletten im selben Pool und Wiederverwendung über Pools derselben Sprache
  (Unicode-NFC und Leerraum; Großschreibung, Zeichen, Sterne bleiben relevant).
  Wiederverwendung kann gewollt sein. Befundgruppen können sich überschneiden.
- Fehlende **persönliche** Sprachvarianten derselben Schlüssel-/Kontext-Identität
  nur bei vollständig lesbarem Bestand. Kein Übersetzungsnachweis, keine Aussage
  über sprachunabhängigen Altbestand oder Standard-Fallback.

Sprache und Pool filtern, Originalzeilen ansehen; **Neu einlesen** erneuert die
Momentaufnahme. Bei Teilbestand können die Nummern nur sichtbare Einträge
bezeichnen; es werden keine fehlenden Sprachvarianten behauptet.
Alle Schritte sind zunächst offline und schreibgeschützt. Für den gewählten,
vollständig lesbaren Pool **Ausgewählten Pool mit KI prüfen…** öffnen und 1–8
Zeilen markieren. Optional Stilregler und einzeln ausgewählte Profilfelder sowie
bis zu vier gespeicherte Bezugspersonen auswählen (nur RP-Namen und
Beziehungsbeschreibungen, keine IDs, weiteren Profilfelder oder letzte Auswahl).
Ohne Auswahl werden keine Profile oder Kontakte an das Modell übermittelt.
Die vollständige Anfrage, Ziel, Ausgabelimit und C06-Kostenschätzung vor dem
Senden prüfen; Abbruch und Nutzungsauskunft wie in den anderen KI-Dialogen.
Die Antwort enthält unverbindliche Beobachtungen zu Wiederholungen, Lore,
Sprachstil und Kontakteinbindung mit tatsächlichen Zeilennummern der Stichprobe.
Eine fehlende Beobachtung garantiert keinen fehlerfreien Text. Kein automatischer
KI-Aufruf, keine automatische Wiederholung, keine Übernahme oder Speicherung;
Änderungen sind separat in den bestehenden Bearbeitungs-/Überarbeitungsdialogen
mit den üblichen Prüfungen und Sicherungen vorzunehmen.
