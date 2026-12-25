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
freiwillig. Ein API-Key wird nur im Speicher gehalten; das OpenAI-Konto muss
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
Die Engine verschickt keine vorhandenen RP-Textzeilen, nur Pool-Identitäten
und die aus ihnen abgeleiteten optionalen Platzhalter.

Der Export nutzt das vorhandene Sammlungsformat und ist ausschließlich ein
Entwurf; die normale Importvorschau und WoW-Prozessprüfung bleiben Pflicht.
Schließen während einer laufenden Anfrage ist bis zum Ende gesperrt.
Keine automatische Wiederholung, keine direkte Übernahme, keine Versionsanhebung.
Die Tests verwenden simulierte Antworten und lokale Quellfixtures;
ein echter API-Aufruf und die Windows-/WoW-Nutzerabnahme stehen aus.

## Phase 3: Generator und selektive Übernahme (geplant)

- [ ] Auswahl von AddOns, Sprachen, Fähigkeiten, Ambient, MusicRP, RPChatMod
  und Variantenanzahl. Vorschau des Umfangs vor einer Anfrage.
- [ ] Abbrechbare, nicht blockierende Anfragen in überschaubaren Batches;
  Fehler und unvollständige Antworten verständlich anzeigen. Keine
  ungeprüfte Übernahme und keine automatische Wiederholung.
- [ ] Vorschläge einzeln oder poolweise bearbeiten, akzeptieren oder ablehnen;
  vorhandene persönliche Texte standardmäßig erhalten. Erweitern/Ersetzen
  nur als bewusst ausgewählter und geprüfter Änderungsmodus.
- [ ] Bestehenden JSON-Transfer und dessen abgesicherte Schreibmechanismen
  verwenden: Vorschau, WoW-Prozessprüfung, Sicherung und atomarer Austausch.
  Persönliche Textpriorität und andere Einstellungen nicht verändern.

## Phase 4: Mehrsprachigkeit, Beziehungen und Anbieter (geplant)

- [ ] deDE, enUS, frFR; konsistente Charakterstimme pro Sprache, ohne
  automatisches Überschreiben bereits gepflegter Übersetzungen.
- [ ] Freiwillige, gezielt ausgewählte weitere Lore-Profile zur Darstellung
  von Charakterbeziehungen (keine automatische Profilsammlung im Prompt).
- [ ] Weitere Cloud-/lokale Provider als optionale Adapter mit gleicher
  Validierungs- und Vorschau-Oberfläche.
- [ ] Dokumentation, Regressionstests, Windows-Installer und Nutzerabnahme.

**Versionsziel 2.6.0:** Erst nach funktionsfähiger, überprüfbarer Generierung
und sicherer Übernahme wird die Release-Version zentral angehoben.
Bis dahin bleiben die bisherigen Release-/Installer-Abläufe unverändert.
