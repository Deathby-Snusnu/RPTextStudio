# Handbuch

## Persönliche RP-Texte im Hauptfenster (C01a, unveröffentlicht)

Im Reiter **Persönliche RP-Texte** oder über **AddOns → Persönliche RP-Texte**
steht die bisherige Charakterverwaltung direkt zur Verfügung. Beim ersten
Aufruf eine WoW-Installation auswählen; die gespeicherten Installationen werden
im vorhandenen Erkennungsdialog angeboten. Danach Account, Realm, Charakter,
AddOn, Sprache und Textpool auswählen. Die Vorschau zeigt die erste Variante
mit dem tatsächlichen Charakternamen; Platzhalter werden nicht simuliert.
Änderungen an persönlichen Texten verwenden weiterhin die separate
Vorschau/Freigabe, Prozessprüfung und Sicherung. Der bisherige Dialog im
AddOn-Manager bleibt verfügbar. Im Reiter **Allgemeine AddOn-Texte** bleiben
alle Quelltextfunktionen und ungespeicherten Bearbeitungen erhalten;
Quelltext-Tastenkürzel sind im persönlichen Reiter deaktiviert.

## Standardtexte und persönliche RP-Texte vergleichen (C02, unveröffentlicht)

Im Reiter **Persönliche RP-Texte** (oder im bisherigen AddOn-Manager-Dialog)
den gewünschten Charakter und das AddOn auswählen. **Standardtexte vergleichen…**
öffnet eine Gegenüberstellung für Deutsch, Englisch oder Französisch, filterbar
nach Textbereich und Schlüssel/Text. Die Tabelle enthält bestätigte Standardpools
der gewählten installierten AddOns und auswertbare persönliche Pools, auch wenn
eine Seite fehlt. „–“ bedeutet keine bestätigte Standardquelle, „?“ unvollständig
auswertbarer persönlicher Bestand. Eine fehlende SavedVariables-Datei bleibt
schreibgeschützt.

Links stehen die installierten Standardvarianten, rechts die persönlichen
Varianten des gewählten Schlüssels und Kontexts. Eine oder mehrere Standardzeilen
auswählen (Strg/Umschalt für Mehrfachauswahl), dann **Ausgewählte Standardvarianten
ergänzen…**. Bereits exakt vorhandene Zeilen werden übersprungen; bestehende
persönliche Texte werden nicht ersetzt. In der Änderungsvorschau Zielcharakter,
Sprache, Kontext und Diff prüfen, alle WoW-Clients vollständig schließen und erst
dann ausdrücklich mit Sicherung speichern. Geänderte oder nicht eindeutige
Quellen und geänderte SavedVariables blockieren die Übernahme; **Neu einlesen**
aktualisiert den Vergleich. Danach können die neuen Varianten mit dem bestehenden
persönlichen Editor weiter angepasst werden.

Standardquellen sind die konservativ erkannten installierten literalen Pools,
nicht eventuell ungespeicherte Quelländerungen eines Editorprojekts. Generische
AMBIENT_DEFAULT-Quellen werden als Zusammenfassung angezeigt. Rassen- und
Erweiterungspools, dynamische Aliasse und der sprachunabhängige Altbestand werden
nicht als effektiver Runtime-Rückfall aufgelöst. Die Quelldateien bleiben
unverändert, es werden keine KI-Anfragen gestellt.

## Textinventur je Charakter (C03, unveröffentlicht)

Charakter auswählen und **Textinventur…** neben dem Charakterprofil öffnen.
Die Inventur berücksichtigt installierte unterstützte AddOns und persönliche
SavedVariables-Dateien dieses Charakters, auch wenn ein AddOn nicht mehr
installiert ist. Die Auswahl ist unabhängig vom aktuell gewählten AddOn im
Hauptfenster. Nach AddOn, Sprache, Bereich (RP-Texte, Ambient, MusicRP),
Bestand und Schlüssel/Kontext/Text filtern.

„Eigene fehlen“ bedeutet: bestätigte lokale Standardvarianten und keine
eigenen Varianten für genau diesen Sprach-/Schlüssel-/Kontext-Pool in einer
vollständig auswertbaren vorhandenen Datei. Fehlende Dateien, unbekannte
Quellen und teilweise/nicht auswertbare Bestände sind separate Zustände.
„≥“ bezeichnet nur tatsächlich auswertbare Texte eines Teilbestands; „–“
keine bestätigte Standardquelle. Sprachunabhängiger Altbestand bleibt separat.
Die Hinweise unterhalb der Tabelle nennen ausgelassene Quellen und Dateistatus.
Die Inventur ist eine Momentaufnahme, keine Aussage über effektive Laufzeit-
Fallbacks, geladene AddOns oder prozentuale Abdeckung.

Eine Zeile auswählen und **Standardtexte vergleichen…**, **Eigene Texte
bearbeiten…** (bei einer sicheren Lücke **Fehlenden persönlichen Pool
anlegen…**) oder **KI-Textentwurf für diesen Pool…** verwenden. Der Editor
verwendet exakt die Auswahl und prüft Quellen und SavedVariables erneut;
Speichern bleibt separat zu bestätigen, mit WoW-Prozessprüfung und Sicherung.
Bei fehlender Datei oder unklarem Bestand ist die direkte Bearbeitung gesperrt.
Der KI-Entwurf benötigt ein vorhandenes Charakterprofil und eine bestätigte
Standardquelle; er bleibt wie bisher ein separat exportierbarer Entwurf.
Beim Öffnen/Einlesen der Inventur werden keine KI-Anfragen gestellt und keine
Dateien geschrieben. **Neu einlesen** aktualisiert die lokale Momentaufnahme.

## Vorlagenbibliothek für Stil und Charakterprofile (C04, unveröffentlicht)

Im Charakter-Arbeitsbereich den gewünschten Charakter auswählen und
**Charakterprofil… → Vorlagenbibliothek…** öffnen. Die Bibliothek gilt für
alle Charaktere und ist vom gespeicherten Profil unabhängig.

- **Stilvorlage:** „Ausgewogen“, „Rustikal“, „Episch“, „Sarkastisch“ oder
  „Naturverbunden“ auswählen, Vorschau prüfen und in den Entwurf übernehmen.
  Nur die sechs Stilregler werden gesetzt. Das optionale Sprachstil-Feld
  wird nur ersetzt, wenn der entsprechende Haken aktiviert ist. Name,
  Lore, Beziehungen, Berufe und übrige Felder bleiben unverändert.
  Die eingebauten Stile sind Ausgangspunkte, keine garantierten KI-Ergebnisse.
- Im Register **Sprachstil** die Regler nach Wunsch ändern. Bibliothek erneut
  öffnen, **Stil aus Entwurf speichern…** wählen, einen Namen vergeben;
  optional das Sprachstil-Feld einschließen. Eigene Stile können nach
  ausdrücklicher Bestätigung unter demselben Namen ersetzt werden. Die
  integrierten Stile bleiben unverändert. „Naturverbunden“ enthält zum
  Beispiel eine optionale naturbezogene Sprachstil-Empfehlung.
- **Profil aus Entwurf speichern…** legt dagegen eine vollständige benannte
  RP-Profilkopie an, einschließlich Name, Lore und Beziehungen aus den
  Profilfeldern. Beim Anwenden eines Profils wird der Ziel-RP-Name
  standardmäßig beibehalten. Die übrigen Profilfelder werden nach separater
  Bestätigung ersetzt. Profilkopien sind Momentaufnahmen und werden nicht
  mit ihren ursprünglichen Charakteren synchronisiert.
- **JSON importieren…** liest eine einzelne Stil- oder bestehende
  Charakterprofildatei; Vorschau und Bibliotheksname vor dem Speichern
  prüfen. **Vorlage exportieren…** schreibt eine einzelne neue JSON-Datei:
  Stilvorlage im eigenen Format, Profilvorlage im bisherigen portablen
  Charakterprofilformat. Export überschreibt keine vorhandene Datei. Die
  Bibliotheksnamen von Profilkopien sind lokale Bezeichnungen; im
  Profil-JSON bleibt der RP-Name enthalten.
- Eigene Vorlagen (maximal 128) können gezielt gelöscht werden. Bei
  Änderungen der Bibliothek durch eine weitere App-Instanz ist **Neu
  einlesen** erforderlich. Bibliotheksoperationen speichern separat;
  Abbrechen des Charakterprofils verwirft dessen Entwurf, nicht ausdrücklich
  angelegte oder gelöschte Bibliotheksvorlagen.

**In Profilentwurf übernehmen** speichert nicht das Zielprofil. Prüfe danach
die Felder und ändere die Regler gegebenenfalls im Profil-Editor. Erst dort
mit **Speichern** bestätigen, damit der KI-Generator das aktualisierte Profil
in späteren ausdrücklich freigegebenen Anfragen nutzt.

Die Bibliothek läuft offline und speichert keine automatisch ermittelten
Account-/Realm-/Installationsbindungen, API-Einstellungen, persönlichen
RP-Textpools oder gespeicherten Bezugspersonen-Adressbücher. Bewusst
eingegebene Lore- und Beziehungsfelder verbleiben in der Profilkopie; vor
dem Export prüfen. Für ein umfassenderes Paket siehe C05.

## Charakterpakete (C05, unveröffentlicht)

Im Reiter **Persönliche RP-Texte** oder im bisherigen Charakterdialog zunächst
WoW-Installation und Quellcharakter auswählen, dann **Charakterpaket…** öffnen.

1. **Lokalen Bestand für Export einlesen** wählen. Die Übersicht enthält
   auswertbare Profil-, Beziehungs- und AddOn-Bestandteile dieses Charakters.
   Fehlende oder nicht sicher übertragbare Daten werden nicht ergänzt;
   Hinweise unterhalb der Vorschau nennen ausgelassene/unklare Komponenten.
2. Zeilen auswählen, um deren Inhalt zu prüfen. Gewünschte Komponenten per
   Haken markieren oder **Alle auswählen** verwenden. **Auswahl als Paket
   exportieren…** speichert eine neue JSON-Datei (kein Überschreiben).
   Es handelt sich um eine Momentaufnahme mehrerer Dateien, nicht um eine
   atomare Sicherung des gesamten WoW-Kontos.
3. Am Ziel den gewünschten Charakter explizit auswählen und erneut
   **Charakterpaket… → Paketdatei für Import öffnen…**. Quell-Dateiname,
   Zielcharakter, Account und Realm im Dialog kontrollieren. Wähle jeweils
   einen Bestandteil und **Ausgewählten Bestandteil prüfen & übernehmen…**.
   Öffnen allein ändert keine Datei. Weitere Bestandteile nacheinander
   übernehmen; ein Abbruch betrifft nur die aktuelle Prüfung, bereits
   bestätigte Übernahmen bleiben bestehen.

**Profil:** vollständiges RP-Profil einschließlich Stilreglern, mit
Vorher-/Nachher-Vorschau. Der RP-Name des Zielcharakters bleibt standardmäßig
erhalten. Bestehende Profilkopie wird vor Änderung als neue JSON-Datei im
lokalen Profilverzeichnis unter `package_backups` gesichert; sie kann über den
normalen Profilimport wieder eingelesen werden. Bei einem Konflikt mit einer
vorhandenen Bezugsperson wird eine Namensänderung blockiert.

**Bezugspersonen:** nur fehlende RP-Namen werden als neue ungebundene
Kontakte hinzugefügt. Gleiche RP-Namen und der Zielcharakter selbst werden
mit Hinweis ausgelassen. Vorhandene Kontakte, Verknüpfungen und die letzte
KI-Auswahl bleiben unverändert. Importierte Kontakte müssen für eine
spätere KI-Anfrage wieder ausdrücklich ausgewählt werden.

**Persönliche Texte:** je AddOn alle Paketsprachen oder nur Deutsch,
Englisch oder Französisch auswählen. Standardmodus „Nur fehlende Pools
hinzufügen“; gezieltes Ersetzen passender Pools nur nach Wahl und
Änderungsvorschau. Unbeteiligte Pools, Legacy-Daten und andere WoW-Einstellungen
bleiben unverändert.

**Priorität und RP-Ausgabesprache:** die gespeicherte persönliche
Textpriorität und ein bestätigter expliziter `outputLanguage`-Wert
(deDE/enUS/frFR) können einzeln übernommen werden. Keine Übernahme anderer
Sprach-/Chat-/Volkseinstellungen. Eine kompatible installierte AddOn-Version
und vorhandene lesbare SavedVariables sind Voraussetzung für diese
Einstellungsänderungen. Alle WoW-Text-/Einstellungsimporte erfordern die
bestehende Prozessprüfung, Ziel-Snapshot-Prüfung, Vorschau und Sicherung vor
atomarem Einzeldateiaustausch. Fehlende SavedVariables werden nicht neu
erzeugt. Die bisherige Sicherungswiederherstellung betrifft nur Textpools;
für Priorität/Sprache vor dem Import ein Zielpaket exportieren, wenn die
Werte später erneut eingelesen werden sollen.

Das Paket enthält keine automatisch ermittelten Account-/Realm-/Pfadbindungen,
API-Keys, aktiven KI-Kontaktauswahlen, Kontakt-IDs, Altbestände, allgemeinen
AddOn-Quelltexte oder sonstige SavedVariables. Bewusst eingegebene RP-Namen,
Lore, Beziehungsbeschreibungen und persönliche Texte vor dem Teilen prüfen.
Keine KI-Anfrage und keine automatische Mehrdateiübernahme; Tagebuch und
weitere Einstellungen sind spätere Erweiterungen.

## Status und Diagnose (ab 2.6.2)

Unter **Hilfe → Status und Diagnose…** werden lokal gespeicherte und übliche
WoW-Installationspfade geprüft (keine erweiterte Laufwerkssuche).
Bei Bedarf einen anderen Ordner auswählen; diese Auswahl wird nicht gespeichert.
Der Bericht zeigt Clienttyp, Erkennungssicherheit, die manuell hinterlegte
Interface-Vorgabe, mögliche WoW-Prozesse, Katalog-AddOns mit TOC-Version und
lokalem Integritätsstatus sowie den KI-Anbieter und Konfigurationsstatus.
Die Momentaufnahme ersetzt weder die erneute Schreibschutzprüfung noch eine
Kompatibilitäts- oder Integritätsgarantie.

**App-Update prüfen…**, **AddOn-Version prüfen…** (ein ausgewähltes AddOn,
stabiler Kanal) und **KI-Modellzugriff prüfen…** sind separate, bestätigte
Netzwerkabfragen. Sie installieren nichts. OpenAI prüft nur Modellmetadaten
mit API-Key und Modellkennung; Ollama fragt die Modellliste des konfigurierten
Loopback-Dienstes ab. Es werden keine Texte generiert; ein positives Ergebnis
belegt weder Generierungszugriff noch Guthaben. Aktualisieren oder Wechsel des
Clients verwirft AddOn-/KI-Prüfergebnisse. App-Prüfergebnisse bleiben sichtbar.

**Diagnose kopieren** übernimmt ausschließlich den angezeigten, bereinigten
Bericht in die Zwischenablage. Pfade, Account-/Charakternamen, Prozess-IDs,
Modellkennungen, Rohfehlermeldungen, Zugangsdaten und RP-Texte fehlen bewusst.
Vor dem Einfügen in öffentliche GitHub-Issues prüfen; keine automatische
Übermittlung.

## Projekt unterstützen (ab 2.6.2)

Unter **Hilfe → Projekt unterstützen…** stehen die freiwillige
Amazon-Wunschliste und PayPal.Me (ohne festen Betrag) des Entwicklers zur
Verfügung. RPTextStudio öffnet die jeweilige externe Webseite nur nach ausdrücklichem Klick im Standardbrowser.
Es gibt keine Zahlungen innerhalb der App, keine Erinnerungen, keine
Betragsvorgaben und keine Einschränkungen bei Nichtunterstützung.
Auch Feedback und ein einfaches Dankeschön helfen dem Projekt.

## Feedback geben (ab 2.6.2)

Unter **Hilfe → Feedback geben…** lässt sich ein Bugreport, ein
Funktionswunsch, UX/UI-Feedback oder allgemeines Feedback vorbereiten.

1. Kategorie, Titel und Beschreibung eingeben. Bei Fehlern zusätzlich
   Reproduktionsschritte, erwartetes und tatsächliches Verhalten ergänzen.
2. Optional App-Version, Buildkennung und Betriebssystem hinzufügen. Diese
   Angaben sind zunächst abgewählt; keine Protokolle, Pfade, Account-/Realm-Daten,
   Charaktertexte oder Zugangsdaten werden automatisch gesammelt.
3. Titel und Markdown-Text rechts in der Vorschau prüfen. Erkennbare typische
   Zugangsdaten verhindern die Freigabe, die Erkennung ist jedoch nicht
   vollständig. Keine sensiblen Angaben einfügen. GitHub-Issues können öffentlich
   sein, und vorausgefüllte Titel/Inhalte stehen in der Browser-URL bzw. im Verlauf.
4. **Vorschau geprüft; Übermittlung an GitHub freigeben** wählen und
   **GitHub-Entwurf öffnen…** anklicken. RPTextStudio veröffentlicht kein Issue
   und benötigt keinen GitHub-Key. Im Browser ggf. anmelden, den Entwurf
   nochmals prüfen und selbst veröffentlichen. Jede Bearbeitung setzt die
   Freigabe zurück.
5. Alternativ Titel und Inhalt separat kopieren oder als neue Markdown-Datei
   exportieren; **Vorlage ohne Texte öffnen** übermittelt nur die Vorlagenauswahl.
   Bei langen Entwürfen öffnet der Browser grundsätzlich die passende leere
   Vorlage, ohne den Text zu kürzen. Im Browser Titel und Inhalt manuell
   einfügen, auch falls GitHub die vorausgefüllten Felder nicht übernimmt.
6. **Bestehende Issues ansehen** erlaubt die Suche nach bereits gemeldeten
   Anliegen. Der Feedback-Dialog speichert nichts automatisch.

## App-Updates (ab 2.6.2)

Unter **Hilfe → Nach Updates suchen…** zeigt RPTextStudio die eigene
installierte Version, den letzten veröffentlichten stabilen GitHub-Release,
die Versionshinweise und, sofern vorhanden, die Größe des passenden
Windows-Installers. Dies ist unabhängig von den AddOn-Updates.

- Ein verfügbares App-Update erscheint als anklickbarer Hinweis in der
  Statusleiste und im Hilfe-Menü. Die Prüfung läuft im Hintergrund.
- In der gebauten Windows-App ist die Startprüfung standardmäßig aktiv;
  im Update-Dialog kann sie dauerhaft deaktiviert oder wieder aktiviert
  werden. Im Quellcodebetrieb ist nur die manuelle Prüfung verfügbar.
- Entwürfe, Vorabversionen und Downgrades werden nicht als Updates angeboten.
  Netzwerk- und GitHub-Fehler werden nicht als „aktuell“ gewertet.
  Die gemeinsame GitHub-API-Cache-Laufzeit beträgt bis zu 30 Minuten.
- **Release im Browser öffnen** öffnet die feste offizielle GitHub-Adresse
  nach ausdrücklichem Klick. Versionshinweise werden als Klartext dargestellt.
- In der gebauten Windows-App ist **Installer herunterladen und prüfen…**
  verfügbar, sobald ein öffentlicher Prüfschlüssel eingebettet ist und ein
  neuerer Release die benötigten Signaturdateien hat. Das reine Vorhandensein
  dieser Dateien ist noch kein Vertrauensnachweis. Der Download beginnt nur
  auf Klick; Fortschritt und Abbruch bleiben jederzeit sichtbar.
- Erst nach erfolgreicher kryptografischer Prüfung erscheint
  **Installer starten…**. Vor dem Beenden alle Änderungen ausdrücklich
  speichern sowie andere Bearbeitungs- und KI-Dialoge schließen (Entwürfe
  vorher sichern). Es gibt keinen Verwerfen-Pfad beim Update. Bestätigung
  erforderlich; zunächst endet die Anwendung, dann wird der Installer unter
  Windows-Dateisperren erneut geprüft und normal interaktiv gestartet.
- Das Setup schließt keine anderen Programme oder laufenden RPTextStudio-
  Instanzen automatisch. Es führt keine stille Installation oder einen
  erzwungenen Windows-Neustart aus. Bei Startfehler kehrt RPTextStudio zurück.
- Ohne gültigen eingebetteten öffentlichen Prüfschlüssel bleibt der Download
  gesperrt. Im Quellcode ist der Produktions-Prüfschlüssel bereits hinterlegt.
  Die Release-Seite lässt sich jederzeit im Browser öffnen. Das Upgrade von
  2.6.1 auf die erste App-Version mit eingebettetem Schlüssel (2.6.2) erfolgt
  noch manuell. Spätere neuere, korrekt signierte Releases können aus 2.6.2
  heraus geprüft und heruntergeladen werden.

Der Updateweg überträgt keine Charakterprofile, WoW-Dateien, Projekttexte oder
KI-Daten. Das bestehende Setup aktualisiert ausschließlich die App-Dateien;
die praktische Upgrade-Abnahme mit vorhandenen Einstellungen und Texten
steht noch aus. Temporäre Pakete werden bei Verwerfen oder Abbruch soweit
möglich entsorgt; nach Start bleiben sie für das Setup im Windows-Temp-Ordner.
Ein aus der Umgebung bezogener API-Key wird dem Setup nicht mitgegeben; falls
er nach der optionalen Startaktion des Setups fehlt, RPTextStudio normal über
das Startmenü neu öffnen. Gespeicherte Zugangsdaten bleiben unverändert.


## Zentrale KI-Einstellungen ab 2.6.1

1. Im Hauptfenster **Übersetzungen → KI-Einstellungen…** öffnen; dieselbe
   Funktion ist in **Persönliche RP-Texte…** und allen KI-Dialogen verfügbar.
   Sie gilt unabhängig von Charakter, AddOn, Installation und Projekt.
2. OpenAI API-Key einfügen. **Nur für diese Sitzung** übernimmt ihn für
   neu geöffnete KI-Dialoge bis zum Programmende. **Dauerhaft speichern…**
   speichert ihn erst nach Bestätigung in der Windows-Anmeldeinformationsverwaltung
   (generische Anmeldeinformation `RPTextStudio/OpenAI`, aktuelles Windows-Konto,
   rechnerlokal). Auch ein direkt im KI-Dialog eingegebener Key wird beim
   Öffnen der Einstellungen als Entwurf übernommen; nicht automatisch gespeichert.
3. **Vorgaben speichern** schreibt ausschließlich Anbieter, Modellnamen,
   Ollama-Port und Zeitlimit in `%LOCALAPPDATA%/RPTextStudio/ai_preferences.json`
   (ohne LOCALAPPDATA: `~/.rptextstudio/ai_preferences.json`). Ein Standard-Anbieter
   für die Charakterwerkstatt aktiviert keine Cloud-Anfrage und bestätigt
   niemals Ollamas deaktivierte Cloud. Sprachvergleich und Arbeitsassistent
   bleiben OpenAI-Übersetzungen; sie nutzen denselben OpenAI-Key und Modellwert.
4. **Verfügbare OpenAI-Modelle anzeigen…** lädt nach Bestätigung ausschließlich
   Modell-Metadaten mit dem aktuellen Key. Die Auswahl zeigt bekannte
   Textmodell-Kandidaten; sofern enthalten, wird `gpt-6-luna` für kostenbewusste
   Serien empfohlen. Die Liste garantiert weder Textgenerierung noch Guthaben
   oder JSON-Schema-Unterstützung mit diesem Key. Manuelle Kennungen bleiben
   möglich; Auswahl und „Vorgaben speichern“ sind getrennte Schritte.
5. **OpenAI-Zugriff testen…** fragt nach Bestätigung einmalig Modell-Metadaten
   über `GET https://api.openai.com/v1/models/{model}` ab. Kein RP-Text,
   Profil oder Prompt wird gesendet und keine Textgenerierung ausgelöst.
   Ein erfolgreicher Test belegt nicht automatisch Responses-API-Berechtigung,
   Guthaben oder Modellqualität. Ein eingeschränkter Key kann diesen
   Metadatenabruf verweigern.
6. **Testtext generieren…** ist ein separater, bewusst bestätigter Test der
   tatsächlichen Responses-API-Textgenerierung mit einem festen synthetischen
   Prompt und kleinem JSON-Schema (maximal 1024 Ausgabetokens, `store: false`).
   Diese eine Anfrage kann Kosten verursachen; sie enthält keine RP-Texte,
   Profile oder Charakterdaten und ändert weder Vorgaben noch Zugangsdaten.
   Ein Erfolg belegt die getestete Funktion zum Zeitpunkt der Anfrage, nicht
   die Qualität oder Verfügbarkeit späterer großer Sammlungsanfragen.
7. Schlüssel ändern: neuen Key eingeben und erneut ausdrücklich speichern.
   **Key entfernen…** löscht den RPTextStudio-Eintrag und die Sitzungsvorgabe.
   `OPENAI_API_KEY` bleibt unverändert und kann als Fallback wieder erscheinen.
   Das Löschen ist keine Sperrung des Keys bei OpenAI; für einen kompromittierten
   Key den Anbieterzugang separat widerrufen.
8. Vorrang für neue Dialoge: ausdrücklich gewählte Sitzungsvorgabe, danach
   der Windows-Eintrag, danach `OPENAI_API_KEY`. Änderungen im einzelnen
   Dialog sind nur vorübergehende Overrides, bis sie ausdrücklich zentral
   übernommen werden. Ein Sitzungsschlüssel löscht keinen vorher gespeicherten
   Windows-Eintrag.

Bei API-Fehlern nennt RPTextStudio die wahrscheinliche Ursache und mögliche
Abhilfe: beispielsweise Modellkennung bei HTTP 404, API-Guthaben oder
Projektlimits bei einem bekannten Quota-Fehler sowie weniger Anfragen bei einem
bestätigten Rate-Limit. Ohne eindeutigen Fehlercode bleibt die Diagnose bewusst
allgemeiner. Rohtexte von Fehlermeldungen, API-Keys und vertrauliche Anfragedaten
werden nicht angezeigt. Fehlgeschlagene Anfragen werden nicht automatisch wiederholt.

Kein Klartext-Fallback, wenn Windows den Anmeldedatenspeicher verweigert oder
nicht verfügbar ist: dann nur Sitzungs-/Umgebungsvariablen-Nutzung. Der
[Windows-Anmeldedatenspeicher](https://learn.microsoft.com/en-us/windows/win32/api/wincred/ns-wincred-credentialw)
ist an Benutzer und Rechner gebunden, nicht an einen isolierten Prozess;
andere Programme mit demselben Benutzerkonto können auf ihn zugreifen.
Während einer Anfrage muss der Key im Arbeitsspeicher vorliegen. RPTextStudio
schreibt ihn nicht in die eigenen Einstellungen, Charakterprofile,
Sammlungen, Projektdateien oder Logs. Die Zwischenablage bzw. deren Verlauf
wird vom Programm nicht verwaltet. Bei Deinstallation bleibt der separate
Windows-Eintrag absichtlich bestehen; bei Bedarf vorher **Key entfernen…**.
Alle bisherigen Vorschauen, manuellen Freigaben und WoW-Speicherprüfungen
bleiben bestehen.

## AI Character Workshop – Charakterprofile (Phase 1, ab 2.6.0)

1. Öffne **AddOn-Verwaltung → Persönliche RP-Texte…** und wähle den gewünschten
   WoW-Charakter (Installation, Account und Realm beachten).
2. Klicke **Charakterprofil…**. Der RP-Name ist vorbelegt; Volk, Klasse,
   Spezialisierung, Berufe und übrige Lore bleiben frei editierbar. Der Name
   darf vom Ingame-Namen abweichen; er ändert die Zuordnung nicht.
3. Ergänze auf **Lore & Beziehungen** die Geschichte, Persönlichkeit,
   Freunde, Familie, Rivalen, Sprachvorlieben und unerwünschte Themen.
4. Stelle unter **Sprachstil** Humor, Dialekt, Pathos/Epik, Lore-Bezug, Ironie
   und den gewünschten Anteil gesprochener Texte/Handlungen ein.
   Die Regler sind Präferenzen für die KI-Generierung,
   keine Ingame-Wahrscheinlichkeiten.
5. Mit **Speichern** übernimmst du alle Angaben. **Abbrechen** verwirft nach
   Rückfrage Änderungen. **Profil löschen…** entfernt nur das lokale Profil.

Das Profil wird in einem eigenen per-user-Verzeichnis gespeichert
(Windows: `%LOCALAPPDATA%/RPTextStudio/character_profiles`; ohne LOCALAPPDATA:
`~/.rptextstudio/character_profiles`). Es gilt für alle AddOns des gewählten
Charakters. WoW darf geöffnet bleiben: Das Profil verändert keine WoW-Datei.

**Profil exportieren…** schreibt eine neue JSON-Datei aus dem aktuellen Entwurf
(ohne lokale Account-/Realm-/Pfad-Zuordnung und ohne API-Schlüssel). Mit
**Profil importieren…** wird sie als Entwurf für den ausdrücklich ausgewählten
Zielcharakter geladen; erst **Speichern** übernimmt sie. Exporte enthalten
natürlich die eingegebene Lore einschließlich eventuell genannter RP-Namen.
Sie sind keine RP-Textsammlungen und verwenden einen eigenen Importdialog.
Bei einer verschobenen WoW-Installation oder einem neuen Account kann das
exportierte Profil gezielt importiert werden. Beschädigte Profildateien werden
nicht überschrieben; bei einer zwischenzeitlich geänderten Datei den Dialog neu
öffnen. Vor dem Löschen bei Bedarf exportieren.

## AI Character Workshop – KI-Textentwurf (Phase 2)

1. Speichere ein Charakterprofil. Wähle im Fenster **Persönliche RP-Texte…**
   den passenden Charakter und das gewünschte AddOn, dann **KI-Textentwurf…**.
2. Wähle deDE, enUS oder frFR und einen angebotenen Textpool. Klassen-Zauber
   werden nur angeboten, wenn lokale Basisliterale und SpellRegistry
   zusammenpassen. RPChatMod bietet belegte allgemeine gesprochene Aktionen;
   Ambient/MusicRP folgen den dokumentierten Basispfaden. Nichtliterale,
   mehrdeutige, nicht registrierte oder fehlende Quellen werden nicht geraten.
   Die Auswahl ist keine Aussage darüber, welche Zauber der Charakter erlernt hat.
3. Wähle 1–8 Varianten, ein Modell und die freigegebenen Profilfelder. Die
   sechs Stilwerte werden mitgeschickt, bei RPChatMod sind nur gesprochene
   Texte erlaubt. Ausführliche Lore, Beziehungen, Begleiter und Musik sind
   zunächst nicht markiert. Du kannst sie bewusst auswählen.
4. Wähle **KI-Anbieter**: OpenAI (Standard) oder lokal Ollama, siehe Phase 4c.
   Für OpenAI nutze den zentral hinterlegten oder direkt eingegebenen API-Key
   (alternativ `OPENAI_API_KEY`). Optional speichert die zentrale Verwaltung ihn
   geschützt unter Windows, nie in Profilen oder normalen Einstellungen. Das Modell ist auf `gpt-5-mini` vorbelegt und frei einstellbar;
   ein Modell mit Structured Outputs für die Responses API ist erforderlich.
   API-Nutzung wird separat von ChatGPT abgerechnet; Kosten sind möglich.
5. **Anfrage prüfen & erzeugen…** zeigt die Anweisungen, Daten, Modell und
   Grenzen. Erst **An OpenAI senden** bzw. **An Ollama senden** löst genau
   einen Request aus.
   Selbst eingegebene Angaben bitte vor der Übermittlung kontrollieren.
   Keine lokalen Pfade, Account-/Realm-IDs, Quelldialoge oder SavedVariables
   werden automatisch übermittelt; bei OpenAI wird `store: false` gesetzt.
6. Nach der Prüfung der Struktur, Identitäten, Platzhalter und Textlängen
   werden die Varianten als unveränderlicher Entwurf angezeigt. Inhaltliche
   Qualität, Sprache und tatsächlicher Einsatz bleiben menschlich zu prüfen.
   **Entwurf exportieren…** schreibt eine neue JSON-Textsammlung;
   anschließend kann sie über den bestehenden Sammlungsimport geprüft
   und importiert werden. Der KI-Dialog ändert keinerlei WoW-Dateien.
   Vor dem tatsächlichen Import alle WoW-Clients beenden.

Die Einzelpool-Oberfläche unterstützt absichtlich einen Pool je Anfrage.
Mehrfachauswahl, Bearbeitung und selektive Übernahme stehen zusätzlich in der
Sammlungswerkstatt zur Verfügung. Während eines Requests bleibt das Hauptfenster
im modalen Dialog; der Hintergrund-Thread blockiert die Qt-Ereignisschleife nicht.
**Anfrage abbrechen** (oder ein Schließversuch während der Anfrage) beendet
die lokale Verarbeitung; danach ist Schließen möglich. Fehler werden nicht
automatisch wiederholt. Ohne API-Key sind mit lokalem Ollama auch KI-Entwürfe
möglich; Charakterprofile und manuelle Editorfunktionen benötigen keine KI.

## AI Character Workshop – persönliche Texte überarbeiten (Phase 3a)

Bereits gepflegte persönliche Texte müssen nicht neu erzeugt werden. Der
Überarbeitungsmodus liest den ausdrücklich gewählten lokalen Textpool aus den
gespeicherten SavedVariables des Charakters. Er benötigt keine lokale
SpellRegistry oder Klasse im Profil, weil Schlüssel, Sprache und Kontext
bereits im persönlichen Pool vorliegen. Daraus folgt keine Garantie, dass
ein manueller Schlüssel in der Runtime erreichbar ist.

1. Wähle unter **Persönliche RP-Texte…** den Charakter, das AddOn und einen
   bestehenden lokalisierten Textpool. **KI-Überarbeitung…** öffnet die Zeilen.
   Sprachunabhängiger Altbestand bleibt schreibgeschützt. Unvollständige oder
   ungültige Tabellen bzw. Pools müssen zunächst manuell korrigiert werden.
2. Wähle **Charakterstimme vertiefen**, **Stil und Ausdruck verbessern**,
   **Weniger Wiederholungen, mehr Abwechslung** oder **Kürzer und natürlicher
   formulieren**. Optional einen Zusatzwunsch eingeben. Ein gespeichertes
   Lore-Profil kann einbezogen werden; die ausgewählten Profilfelder und
   Stilwerte gehen mit, ein Profil ist aber nicht erforderlich.
3. Markiere in **Senden** bis zu acht Originalzeilen. **Bis zu 8 offene
   Zeilen markieren** wählt die nächsten bisher nicht bearbeiteten Zeilen.
   **Anfrage prüfen & überarbeiten…** zeigt die vollständige Anfrage.
   Erst nach **An OpenAI senden** bzw. **An Ollama senden** werden die ausgewählten Originalzeilen,
   Zielsetzung und freigegebenen Profildaten übermittelt. Bei OpenAI sind Kosten möglich;
   ungewählte Zeilen, weitere Pools, Dateipfade oder Account-Daten werden
   nicht automatisch verschickt. Originaltexte können selbst sensible Angaben
   enthalten, deshalb bitte die Vorschau kontrollieren.
4. Vergleiche Original und Vorschlag nebeneinander. Doppelklick auf einen
   Vorschlag erlaubt eine manuelle Anpassung; nach Änderung erneut
   **Übernehmen** ankreuzen. Je Zeile bleiben Anzahl und Art ihrer
   Platzhalter sowie gesprochener Text/Emote erhalten. Die Engine erzwingt
   korrekte Indizes, Länge und Format; Bedeutung, Sprachqualität und Lore
   bitte selbst prüfen. Weitere Anfragen können bewusst ausgelöst werden;
   bisherige Vorschläge bleiben erhalten, bis sie ausdrücklich ersetzt werden.
5. **Freigegebene Änderungen prüfen…** zeigt den geprüften vollständigen
   Datei-Diff. Erst **Mit Sicherung speichern**, nachdem alle WoW-Clients
   beendet wurden, übernimmt ausschließlich freigegebene Zeilen.
   Zeilenreihenfolge und -anzahl, übrige Pools, Altbestand und persönliche
   Textpriorität bleiben erhalten. Die vorhandene Sicherungs- und
   Prozessprüfung wird unverändert verwendet. Bei zwischenzeitlich geänderter
   Datei wird abgebrochen; vorher neu einlesen. Beim Schließen werden
   ungespeicherte Vorschläge nach Rückfrage verworfen.

Die Funktion überarbeitet einen ausgewählten Pool je Dialog, in bewusst
gestarteten Gruppen von höchstens acht Zeilen. Für mehrere Pools gibt es die
folgende Sammlungswerkstatt.

## AI Character Workshop – KI-Sammlung (Phase 3b)

Unter **Persönliche RP-Texte… → KI-Sammlung…** gilt der aktuell ausgewählte
Charakter und genau ein AddOn. Für das Klassen-AddOn und RPChatMod können
separate Läufe gestartet werden; die abgesicherte Übernahme betrifft immer
nur eine SavedVariables-Datei. Sprachunabhängiger Altbestand bleibt
schreibgeschützt. Unvollständige oder ungültige lokalisierte persönliche
Pools müssen vor der Sammlungsbearbeitung korrigiert werden.

1. Wähle den Modus:
   - **Nur fehlende Pools erzeugen** (Standard mit Profil): vorhandene
     persönliche Pools werden nicht angeboten.
   - **Neue Varianten ergänzen**: bestehende Zeilen bleiben erhalten,
     neue freigegebene Varianten werden angehängt.
   - **Ausgewählte Pools durch neue Texte ersetzen**: alle alten Zeilen
     eines Pools mit freigegebenen neuen Varianten werden ersetzt.
     Andere Pools bleiben unverändert. Eine gesonderte Rückfrage warnt
     vor diesem Modus.
   - **Vorhandene Zeilen überarbeiten**: alle Originalzeilen markierter
     Pools werden in Gruppen gelesen; nur ausdrücklich freigegebene
     Änderungen ersetzen ihre jeweilige Originalzeile. Auch ohne
     Lore-Profil oder Registry-Eintrag nutzbar.
   - **Fehlende Übersetzungen erstellen** (Phase 4a): persönliche Quelltexte
     in noch fehlende Zielsprachen übertragen; siehe den folgenden Abschnitt.
2. Filtere nach Sprache, Bereich oder Schlüssel und markiere die gewünschten
   Pools. Die Filter ändern die vorhandene Auswahl nicht. Für neue Texte ist
   ein gespeichertes Charakterprofil erforderlich; wähle die zu übermittelnden
   Felder und die Variantenanzahl. Für Überarbeitung Ziel und optionalen
   Zusatzwunsch wählen. Die geplante Gesamtanzahl der Anfragen und Vorschläge
   wird angezeigt. Pro Lauf sind höchstens 24 Anfragen und 512 Vorschläge
   möglich; größere Sammlungen bitte auf mehrere Läufe verteilen.
3. **Anfrageplan prüfen…** zeigt jede vollständige geplante Anfrage.
   Erst nach ausdrücklicher Freigabe gehen die ausgewählten Daten an den
   gewählten Anbieter.
   Die Anfragen laufen nacheinander im Hintergrund (bis zu acht Pools
   zur Generierung oder acht Originalzeilen zur Überarbeitung pro Anfrage).
   Es gibt keine automatischen Wiederholungen. Bei Fehler oder **Abbrechen**
   bleiben vollständig geprüfte bisherige Vorschläge erhalten; unvollständige
   Antworten werden verworfen. Ein Abbruch stoppt die lokale Verarbeitung und
   weitere Anfragen, garantiert aber keine Stornierung bereits gesendeter
   Requests oder deren möglichen Cloud-Kosten.
4. Im Tab **Vorschläge prüfen** kannst du Originale und Vorschläge vergleichen,
   neue Texte bearbeiten und einzeln oder gesammelt freigeben. Änderungen an
   Vorschlägen setzen deren Freigabe zurück. Platzhalter, Kontext, Format,
   Duplikate und die vollständigen Zielpools werden erneut geprüft.
5. **Freigegebene Sammlung exportieren…** schreibt eine neue JSON-Datei mit
   ausschließlich betroffenen vollständigen Zielpools (einschließlich der
   erhaltenen Originalzeilen bei Ergänzung/Überarbeitung); dies ist auch
   ohne schon vorhandene SavedVariables-Datei möglich. Importiere diese
   Datei später mit dem bewusst passenden Importmodus.
   **Freigegebene Änderungen prüfen…** zeigt hingegen die tatsächliche
   Änderung am lokalen Bestand. Erst nach Bestätigung, WoW-Prozessprüfung,
   Snapshot-Prüfung und Sicherung werden die ausgewählten Pools atomar
   übernommen. Nicht gewählte Pools, Altbestand, persönliche Textpriorität
   und weitere Einstellungen bleiben unverändert. Existiert noch keine
   SavedVariables-Datei, steht nur der Export zur Verfügung.

### SavedVariables neu einlesen (S05)

Wenn WoW die Datei während der Vorschlagsprüfung geändert hat, wähle in
der KI-Sammlung **SavedVariables neu einlesen** (nur bei beendetem KI-Lauf).
Es werden ausschließlich die SavedVariables des aktuellen Charakters und
AddOns gelesen; keine neuen KI-Anfragen gestartet und keine Dateien geschrieben.

- Unveränderte Zielpools behalten ihre Vorschläge, manuellen Bearbeitungen
  und Freigaben. Änderungen an anderen Pools, Priorität oder sonstigen
  Einstellungen führen nicht unnötig zum Verlust der Freigaben.
- Geänderte Zielpools und bei Übersetzung auch geänderte Quellpools sind
  als **KONFLIKT** markiert; sämtliche Freigaben dieses Pools werden
  zurückgesetzt. Gesperrte Vorschläge bleiben sichtbar und bearbeitbar.
- Bei **Ergänzen** oder **Ersetzen** den betroffenen Pool markieren und
  **Konfliktpool prüfen…** wählen. Vergleiche den ursprünglichen und
  aktuell eingelesenen Poolstand. Erst nach ausdrücklicher Bestätigung
  darfst du neue Freigaben setzen; der spätere normale Änderungsvorschau-
  und Sicherungsablauf bleibt verpflichtend.
- Geänderte Originalpools beim Überarbeiten, neue vorhandene Zielpools
  im Modus „nur fehlende“ und geänderte Übersetzungsquellen oder -ziele
  bleiben gesperrt. **Konfliktentwürfe kopieren** bzw. **Alle Entwürfe
  als Text kopieren** sichert die sichtbaren (auch manuell bearbeiteten)
  Vorschläge in die Zwischenablage als Klartext, nicht als importierbare
  Sammlung. Bei Bedarf separat ablegen; die automatische Wiederherstellung
  von Arbeitsständen ist noch nicht implementiert.
- Importierbarer Export und tatsächliche Übernahme setzen einen aktuellen
  Snapshot voraus. Wenn die Datei erneut geändert wurde, erneut einlesen.
  Bei Lesefehlern bleiben der bisherige Stand und die Entwürfe erhalten.
  WoW muss vor dem tatsächlichen Speichern geschlossen sein.
- Speichern schließt weiterhin den Dialog; das Verwerfen nicht
  freigegebener Vorschläge muss ausdrücklich bestätigt werden. Konflikt-
  entwürfe daher vor dem Schließen kopieren, wenn sie noch benötigt werden.

Die Sammlungswerkstatt verwendet den ausgewählten OpenAI- oder Ollama-Adapter
und das lokale Charakterprofil. Der optionale zentrale API-Key wird nur über
die Windows-Anmeldeinformationsverwaltung dauerhaft gespeichert.
Die Einzelpool-Dialoge bleiben unabhängig davon verfügbar.

## AI Character Workshop – mehrsprachige Charakterstimme (Phase 4a)

Bestehende persönliche Texte können als sprachliche Vorlage für denselben
Charakter dienen. So kann etwa ein deutscher, charaktertypischer Ausspruch
in englischer und französischer Form verwendet werden, ohne den Charakter
für jede Sprache neu zu erfinden.

1. Wähle **Persönliche RP-Texte… → KI-Sammlung… → Fehlende Übersetzungen
   erstellen**. Wähle die **Quellsprache (Übersetzung)**: deDE, enUS oder frFR.
   Ein gespeichertes Charakterprofil ist nicht erforderlich.
2. Die Tabelle zeigt ausschließlich noch nicht vorhandene Zielpools zur
   Quellsprache, mit passendem RP-Schlüssel und Kontext sowie lokal belegter
   Zielquelle und kompatiblen Platzhaltern. Die letzte Spalte zählt die
   Quellzeilen. Filtere die Zielsprachen und markiere gewünschte Pools.
   Bereits persönlich gepflegte Übersetzungen, fehlende lokale Zielquellen
   oder inkompatible Platzhalter werden nicht angeboten. Manuelle Schlüssel
   ohne belegbaren Zielpool werden nicht automatisch übersetzt.
3. Optional Profilfelder als zusätzlichen Kontext markieren. Die
   Quellstimme hat Vorrang; Stilregler werden nicht übertragen, um die
   vorhandene Stimme und Emote-Verteilung nicht zu verändern. Jede
   Originalzeile eines ausgewählten Pools wird genau einmal je Zielsprache
   an die KI übermittelt (maximal acht Zeilen pro Request). Der vollständige
   Anfrageplan zeigt Quell- und Zielsprache, Originale und freigegebene
   Profildaten. Erst bewusstes Bestätigen startet die API-Anfragen.
4. Die KI soll Sinn, Humor, Namen, Charakterbeziehungen und Stil natürlich
   in der Zielsprache ausdrücken. Die Engine prüft Indizes, Schlüssel,
   Kontext, Zeilenanzahl, identische Platzhalteranzahlen, Emote-Typ und
   weitere RP-Textregeln. Inhalt, Bedeutung und tatsächliche Sprachqualität
   müssen wie bei allen KI-Vorschlägen vom Nutzer geprüft werden.
5. Im Tab **Vorschläge prüfen** stehen Original und bearbeitbarer Vorschlag
   nebeneinander; darunter der Quellpool. Nur vollständig freigegebene
   Zielpools können exportiert oder gespeichert werden. **Diesen Zielpool
   freigeben** markiert alle zugehörigen Zeilen, **Zielpool abwählen**
   entfernt deren Freigaben. Über Sammelfreigabe werden nur vollständig
   erhaltene Zielpools ausgewählt; bei Fehler/Abbruch bleiben vollständige,
   geprüfte Pools verfügbar. Teilfreigaben vervollständigen oder zurücknehmen.
6. **Freigegebene Sammlung exportieren…** erzeugt JSON mit den neuen
   Zielpools; beim späteren Import **Nur fehlende Pools hinzufügen** wählen.
   **Freigegebene Änderungen prüfen…** nutzt denselben sicheren
   Sammlungstransfer wie zuvor, im Modus „nur fehlende“. Quelltexte,
   vorhandene Zielpools, übrige Pools, Altbestand und Einstellungen bleiben
   unverändert. Bei geänderten SavedVariables ist weder ein importierbarer
   Export noch eine direkte Übernahme aus dem veralteten Stand möglich.
   **SavedVariables neu einlesen** erkennt geänderte Quell- und Zielpools;
   deren Freigaben werden zurückgesetzt und Konfliktentwürfe bleiben sichtbar.

Die bisherigen Erstellungs- und Überarbeitungsmodi bleiben unabhängig
verfügbar. Die Grenzen von 24 Anfragen und 512 Vorschlägen je Lauf sowie
ein AddOn je Lauf gelten auch hier.

## AI Character Workshop – Bezugspersonen (Phase 4b)

Charaktere können Familienmitglieder, Freunde, Rivalen, Lehrer oder andere
RP-Kontakte haben. In **KI-Textentwurf…**, **KI-Überarbeitung…** und
**KI-Sammlung…** lässt sich dafür freiwillig Kontext aus anderen Profilen
hinzufügen. Das freie Beziehungsfeld des eigenen Lore-Profils bleibt
unverändert und unabhängig davon nutzbar.

1. **Bezugspersonen… (0/4)** öffnen. Auf **Gespeicherte Bezugspersonen**
   lässt sich der lokale Bestand des Hauptcharakters durchsuchen. Neue
   Kontakte im zweiten Reiter anlegen: **Lokales Profil laden (neu)**
   liest das ausdrücklich ausgewählte gespeicherte Lore-Profil;
   alternativ **Profildatei öffnen (neu)…** für eine portable RP-Profildatei
   (JSON), beispielsweise von einem Mitspieler oder einer anderen Installation.
2. Die Beziehung aus der Perspektive des Hauptcharakters formulieren,
   z. B. „ältere Schwester; sie necken sich, vertrauen einander“. Mit
   dem RP-Namen und der Beziehung bilden optional markierte Felder
   (Volk, Klasse, Anrede, Spezialisierung, Berufe, Persönlichkeit, Lore,
   Sprachstil, Begleiter) den Kontext. Andere Felder und Stilregler
   dieser Person werden nicht übernommen.
3. Die lokale Vorschau prüfen. **Lokal vormerken (ohne aktivieren)**
   fügt den Kontakt zum lokalen Bestand hinzu; **Vormerken und aktivieren**
   nimmt ihn zusätzlich in die aktive Liste oben auf. Bis zu 256 Kontakte
   pro Hauptcharakter, maximal vier gleichzeitig aktiv, 600 Zeichen
   Beziehungsbeschreibung je Person und 24 KiB aktiver Gesamtkontext.
   Gleiche RP-Namen und der Hauptcharakter selbst werden ausgeschlossen.
4. Gespeicherte Personen suchen, **Bearbeiten…**, **Löschen…** oder
   **Zur aktiven Auswahl hinzufügen**. **Aus aktiver Auswahl entfernen**
   löscht nicht den gespeicherten Kontakt. Beim Bearbeiten bleiben Text
   und markierte Felder erhalten; **Gespeicherten Kontakt aus Profil
   aktualisieren…** lädt auf Wunsch die aktuellen Profilwerte (portables
   Profil erneut auswählen). Bei geänderten oder fehlenden lokalen
   Profilen muss die Nutzung der gespeicherten Kopie bestätigt werden.
   Geänderte aktive Kopien müssen erneut aktiviert werden.
5. Mit **Auswahl übernehmen** werden die vorgemerkten Änderungen und die
   bestätigte aktive Auswahl lokal gespeichert. **Abbrechen** verwirft
   beides. Die nächste neue KI-Werkstatt startet ohne aktive Kontakte;
   **Letzte Auswahl laden** stellt sie auf Wunsch wieder her. Eine bloße
   Bestandsbearbeitung ohne aktive Auswahl löscht die letzte Auswahl nicht.
6. Im KI-Dialog sind Anzahl und Namen der ausgewählten Kontakte sichtbar.
   Die vollständige Anfragevorschau enthält den genauen Kontext für jeden
   Request. Erst die normale ausdrückliche API-Freigabe übermittelt ihn.
   Installationspfad, Realm, Account, interne lokale Referenzen und IDs,
   nicht gewählte Felder sowie nicht aktivierte Kontakte werden nicht
   automatisch gesendet. Selbst eingegebene sensible Angaben bitte vor
   der Freigabe prüfen.
7. Die KI soll Beziehungen sparsam und nur in passendem Kontext einfließen
   lassen. Ein Kontakt ist nicht automatisch anwesend oder ein Zauberziel;
   Platzhalter bleiben geschützt. Bei Überarbeitung und Übersetzung dient
   der Kontext zum Verständnis vorhandener Aussagen, nicht zum Erfinden
   neuer Begegnungen oder Fakten. Inhaltliche Prüfung bleibt erforderlich.

**KI-Beziehungsvorschlag (optional):** Im Reiter „Kontakt anlegen / bearbeiten“
nach dem Laden eines Profils auf **KI-Beziehungsvorschlag…** klicken. Beide
RP-Namen werden angezeigt. Sprache (Deutsch/Englisch/Französisch) und Anbieter
auswählen, gewünschte Felder beider Profile einzeln anhaken und bei Bedarf den
bisherigen Beziehungstext als Vorgabe freigeben. Die Feldauswahl ist unabhängig
von der späteren Freigabe für RP-Textanfragen. Bei Bearbeitung eines gespeicherten
Kontakts stehen nur dessen kopierte Felder zur Verfügung; weitere Felder
lassen sich durch ausdrückliches Aktualisieren aus dem Profil verfügbar machen.

Mit **Anfrage prüfen & erzeugen…** den vollständigen Inhalt und das Ziel prüfen
und erst dann senden. OpenAI kann Kosten verursachen; für Ollama gelten die
bisherigen lokalen Betriebsanforderungen. Der maximal 600 Zeichen lange
Vorschlag ist bearbeitbar. Bitte prüfen, ob er zur Lore passt, insbesondere
wenn das Profil eine Beziehung nicht eindeutig belegt. **In Beziehungseditor
übernehmen** ersetzt lediglich den Text im offenen Editor; Schließen verwirft
den Vorschlag. Erst wie gewohnt lokal vormerken und **Auswahl übernehmen**,
um ihn dauerhaft zu speichern. Keine automatische Auswahl oder Speicherung,
keine Änderung der Profile oder Spieldateien.

Der Bestand wird separat und unverschlüsselt im lokalen App-Einstellungsordner
`character_relationships` gespeichert, eindeutig je WoW-Installation,
Account, Realm und Hauptcharakter, gemeinsam für alle AddOns. Es werden nur
die gewählten RP-Feldwerte kopiert, keine vollständigen Profile, API-Keys
oder portablen Quelldateipfade. Bei einem beschädigten Bestand sind temporäre
Auswahlen nach zusätzlicher Bestätigung möglich; die Datei bleibt unverändert.
In der Sammlungswerkstatt wird die aktive Auswahl beim Vorbereiten eines neuen
Laufs geleert, nicht der gespeicherte Bestand. Charakterprofile und persönliche
Textbestände bleiben unabhängig; nur ausdrücklich freigegebene Vorschläge für
den Hauptcharakter können wie bisher exportiert oder abgesichert gespeichert werden.

## AI Character Workshop – KI-Anbieter (Phase 4c)

In allen drei Charakterwerkstatt-Dialogen (**KI-Textentwurf**, **KI-Überarbeitung**,
**KI-Sammlung**, einschließlich fehlender Übersetzungen) steht die Wahl
**KI-Anbieter** bereit. OpenAI bleibt der Standard. Die ältere KI-Übersetzung
im Sprachvergleich ist davon getrennt und verwendet weiterhin OpenAI.

### OpenAI (Cloud)

Der bisherige Weg bleibt erhalten: API-Key eingeben oder `OPENAI_API_KEY`
verwenden, ein Modell mit Structured Outputs für die Responses API auswählen.
Der Key kann ausdrücklich zentral im Windows-Anmeldedatenspeicher gespeichert
werden und wird nicht in der Anfragevorschau angezeigt.
Cloud-Anfragen können Kosten verursachen; eine bereits gesendete Anfrage
kann trotz Abbruch berechnet werden. Kein automatischer Anbieterwechsel.

### Ollama (lokaler Dienst)

1. [Ollama](https://ollama.com/) separat installieren und ein geeignetes lokales
   Modell mit Unterstützung für strukturierte JSON-Ausgaben bereitstellen.
   RPTextStudio installiert oder lädt keine Modelle automatisch.
2. **Ollamas Cloud-Funktionen deaktivieren**, beispielsweise durch die
   Umgebungsvariable `OLLAMA_NO_CLOUD=1` für den Ollama-Prozess; danach Ollama
   vollständig neu starten. Alternativ laut offizieller
   [Ollama-FAQ](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)
   `disable_ollama_cloud` in der Server-Konfiguration einschalten. Das Ollama-Log
   sollte die deaktivierte Cloud bestätigen.
3. Im Werkstattdialog **Ollama (lokaler Dienst)** auswählen. Die exakte
   Modellkennung aus `ollama list` eintragen. Der Standardport ist 11434;
   bei abweichender lokaler Konfiguration den Port anpassen. Das Zeitlimit
   ist 10–600 Sekunden pro Anfrage (Standard 300). Lokalen Modellbetrieb und
   deaktivierte Cloud ausdrücklich bestätigen, sonst wird kein Request geplant.
4. Die normale Anfrageprüfung zeigt Zieladresse, Modell, Anweisungen und
   sämtliche übermittelten Daten. RPTextStudio verwendet den dokumentierten
   [Ollama-Chat-Endpunkt](https://docs.ollama.com/api/chat) mit
   [JSON-Schema](https://docs.ollama.com/capabilities/structured-outputs),
   ohne Streaming, API-Key, Proxy, Weiterleitung oder Remote-URL.
   Die Anfrage geht ausschließlich an `http://127.0.0.1:<Port>/api/chat`.
   **Wichtig:** Das ist eine Einschränkung von RPTextStudio, keine technische
   Garantie für das Verhalten eines lokalen Servers. Nur vertrauenswürdige
   lokale Modelle und einen korrekt konfigurierten Dienst verwenden.
5. Alte oder kleine Modelle können trotz strukturiertem Format unbrauchbare
   Vorschläge erzeugen. Antwort, Inhalt, Sprache und Lore prüfen; bei
   ungültiger, unvollständiger oder zeitlich überschrittener Anfrage
   wird nichts automatisch übernommen. Bei Ressourcenproblemen die
   Pool-/Variantenauswahl und den Profilkontext verkleinern. Es gibt keine
   automatische Wiederholung oder Cloud-Ausweichanfrage.

Zentral gespeicherte Vorgaben gelten für neu geöffnete Dialoge; individuelle
Dialogänderungen bleiben vorübergehend. Beide Anbieter
nutzen dieselben RP-Textregeln, Auswahlgrenzen und abgesicherten Export-/Speicherwege.
Die Abbruchfunktion beendet die lokale Verarbeitung, garantiert aber nicht das
Ende einer bereits begonnenen Modellberechnung auf dem Server. Bereits vollständig
validierte Vorschläge einer Sammlung bleiben wie bisher zur Prüfung erhalten.

## Persönliche Textpriorität ab 2.5.0

Wähle unter **AddOn-Verwaltung → Persönliche RP-Texte…** einen Charakter und ein
AddOn. Die Anzeige zeigt den gespeicherten oder effektiven Standardwert.
Mit **Priorität ändern…** stellst du einen ganzzahligen Wert von 0 bis 100 ein:
0 = nur Standard, 100 = persönliche Pools bevorzugen (Standardwert); dazwischen
gewichtete Auswahl mit Rückfall. Ausschließlich persönliche Schlüssel können bei 0
stumm bleiben. Die Priorität ist keine zusätzliche Auslösechance und keine
garantierte Gesamt-Ausgabequote. Ambient und MusicRP behalten ihre eigenen Gates.

Aktualisiere bei deaktiviertem Knopf zuerst das gewählte AddOn (die lokal
angezeigte Mindestversion). Der TOC-Abgleich prüft die installierte Versionsangabe,
nicht die tatsächliche Ausführung im Client. Vor dem Speichern alle WoW-Clients
schließen, genaue Änderung prüfen und die Sicherung bestätigen. Import/Export und
selektive Wiederherstellung der Textsammlung betreffen weiterhin nur Textpools,
nicht die Priorität. Im Spiel kann dieselbe Einstellung per Slash-Unterbefehl
personal chance [0-100] oder RPControlCenter geändert werden.

## Persönliches Ambient und MusicRP ab 2.4.0

Öffne **AddOn-Verwaltung → Persönliche RP-Texte…**, wähle den gewünschten Client,
Charakter und das Klassen-AddOn. Über **Bereich** kannst du RP-Texte, Ambient und
MusicRP getrennt ansehen. Mit **Textpool anlegen…** übernimmt der Dialog den
gewählten Bereich; auch ein Wechsel im Dialog ist möglich.

| Bereich | Auswahl |
| --- | --- |
| RP-Texte | Bestehende persönliche oder registrierte Zauberschlüssel; freie Eingabe möglich. |
| Ambient | `AMBIENT_DEFAULT`, bei Jäger, Paladin, Druide und Hexer zusätzlich die unterstützten Kategorien. |
| MusicRP | Zauberschlüssel aus der lokalen SpellRegistry oder individuelle Eingabe. Das Präfix `MUSIC_` wird automatisch ergänzt, z. B. FIREBALL → MUSIC_FIREBALL. |

- Wähle die Sprache (deDE, enUS, frFR) und gib pro Zeile einen eigenen RP-Text ein.
  Für Ambient ist `direkt` die einfachste Auswahl. Ambient und der MusicRP-Pfad
  außerhalb von HexerRP benötigen zielunabhängige Texte. Verwende dort kein
  `%s`. `%%` ergibt ein Prozentzeichen; `*Text*` ist ein Emote. HexerRP kann
  in geeigneten Pools den verfügbaren Dämon über `%p` und in MusicRP bei
  vorhandenem Ziel auch `%s` verwenden. Dämonisches Flüstern als Sternchen-Emote
  schreiben; explizite dämonische Kategorien haben keine allgemeine
  AMBIENT_DEFAULT-Übernahme.
- Speichern erfolgt ausschließlich über die bestehende Änderungsvorschau und
  Sicherung, nach vollständigem Beenden aller WoW-Clients. Bestehende individuelle
  Schlüssel bleiben sichtbar; die Bereichsfilter verändern keine Dateien.
- Für MusicRP werden nur lokale Registry-Einträge des gewählten AddOns vorgeschlagen
  sowie bereits vorhandene MusicRP-Schlüssel. Ohne passende Registry sind eigene
  manuelle Eingaben möglich; die erreichbaren Schlüssel hängen von der installierten
  AddOn-Version ab. Normaler persönlicher Zaubertext hat weiterhin Vorrang.
- Die neuen Klassenversionen sind Voraussetzung für die automatische Ambient-
  und MusicRP-Auswahl (siehe [geprüfte Runtime-Baseline](docs/personal-runtime-compatibility.md)).
  RPChatMod selbst hat keinen entsprechenden Klassenmotor.
  MusicRP-Aktivierung und -Wahrscheinlichkeit sowie Ambient-Einstellungen bleiben
  im bisherigen Ingame-Menü. Keine Änderung der Ausgabeauslöser.
- Import/Export und Wiederherstellung behalten das kompatible Schema 1 und die
  bisherige allgemeine Validierung; spezielle Zielplatzhalterregeln greifen bei
  der Einzelbearbeitung. Nicht passende Laufzeittexte fallen auf Standard zurück.
  Die Anzeige-Filter beeinflussen den Sammlungs-Export nicht.

## Persönliche RP-Sammlungen ab 2.3.0

- **Sammlung exportieren…** speichert alle lokalisierten Textpools des gewählten
  AddOns in einer neuen UTF-8-JSON-Datei (deDE, enUS, frFR), unabhängig von den
  Anzeige- und Suchfiltern. Der Export enthält keine Account-, Realm-, Charakter-
  oder Pfadmetadaten; die Texte selbst können natürlich persönliche Namen enthalten.
  Eine vorhandene Datei wird nicht überschrieben; bei Bedarf einen neuen Namen wählen.
- **Sammlung importieren…**: zuerst den Zielcharakter und das gleiche AddOn auswählen,
  dessen SavedVariables bereits existieren. JSON-Datei und Importmodus wählen.
  **Nur fehlende Pools hinzufügen** ist der Standard: identische Sprach-/Schlüssel-/
  Kontext-Koordinaten mit vorhandenen Texten werden übersprungen.
  **Passende vorhandene Pools ersetzen** ändert nur die in der Sammlung enthaltenen
  Koordinaten; nicht enthaltene Pools und andere Einstellungen bleiben erhalten.
- **Sicherung wiederherstellen…**: aus den datierten RPTextStudio-Sicherungen im
  gewählten Charakterordner auswählen. Nur `personalTextsByLocale` wird auf den
  geprüften Sicherungsstand gebracht; seitdem neu angelegte persönliche Sprachpools
  können entfernt werden. Andere aktuelle Einstellungen, `personalTexts` und weitere
  Charaktere bleiben unberührt. Für jede Wiederherstellung entsteht eine neue Sicherung
  des aktuellen Stands; die ausgewählte alte Sicherung bleibt erhalten.
- Import und Wiederherstellung zeigen die genaue Änderung einschließlich neuer,
  ersetzter, entfernter und übersprungener Pools. WoW vollständig beenden,
  Bestätigung aktivieren und mit Sicherung speichern. Bei geändertem Dateistand
  oder nicht prüfbarer Prozessliste wird abgebrochen.

Das portable Format gilt jeweils für **ein AddOn**. Sprachen, Textschlüssel,
Textkontexte und Zeilen werden validiert. Sprachunabhängiger Altbestand bleibt
schreibgeschützt und ist nicht Teil des JSON-Exports. Unbekannte oder nicht
eindeutig interpretierbare Datenformen werden nicht stillschweigend übergangen.
Grenzen: 1 MiB pro Datei, höchstens 1.500 Pools und 100 Einträge pro importiertem
Pool; die bisherigen Platzhalter- und Längenregeln gelten weiterhin.
Die eigentliche Änderung von SavedVariables wird derzeit nur unter Windows
unterstützt. Es erfolgt kein automatischer Chatversand.

## Persönliche RP-Texte bearbeiten ab 2.2.0

1. Im Anwender-Modus den richtigen WoW-Client, Charakter und das gewünschte AddOn
   auswählen. Sind noch keine SavedVariables vorhanden, zuerst mit aktiviertem
   AddOn einloggen und den Client beenden. Keine fremden Dateien anlegen.
2. **Textpool anlegen…** für einen neuen Sprachpool oder eine vorhandene Zeile
   auswählen und **Textpool bearbeiten…** bzw. **Textpool löschen…** verwenden.
   Sprache, Schlüssel und Kontext bestehender Pools bleiben fest. Die Sprache
   `sprachunabhängig` (Altbestand) ist weiterhin schreibgeschützt.
3. Pro Zeile einen RP-Text eingeben. `%s` ist der Zielname (nicht in
   Gruppentexten), `%%` ein Prozentzeichen, `%p` ist nur für HexerRP bestätigt.
   Emotes mit `*Text*` sind für Klassen-AddOns möglich, nicht in RPChatMod.
   Leere Zeilen, Slash-Befehle, Steuerzeichen, Formatcodes und überlange Texte
   werden abgelehnt. Texte mit Platzhaltern können zur Laufzeit länger werden.
   Die Registry ist eine optionale Schlüsselquelle, keine Zusage der Erlernbarkeit
   oder Abrufbarkeit; eigene Schlüssel müssen im Client geprüft werden.
4. Die Diff-Vorschau zeigt die genaue Änderung und warnt bei geänderten
   Platzhalteranzahlen. **Alle WoW-Clients vollständig beenden** (nicht nur
   /reload) und die Bestätigung aktivieren. Dann **Mit Sicherung speichern**.
5. Die Anwendung prüft die Prozessliste unter Windows, vergleicht den aktuellen
   Dateistand mit der Vorschau, legt eine einmalige Sicherung neben der
   Charakterdatei an und ersetzt nur die geprüfte Datei atomar. Bei unbekannter
   Prozessliste, fehlerhafter Datei oder zwischenzeitlichen Änderungen wird
   abgebrochen. WoW erst nach abgeschlossenem Speichern neu starten.

Die Sicherungsdatei `<AddOn>.lua.rptextstudio.<Zufall>.bak` enthält den vollständigen
vorherigen Stand genau dieser SavedVariables-Datei. Der Pfad wird nach dem Speichern
angezeigt. Ab 2.3.0 ist eine selektive Wiederherstellung persönlicher Sprachpools möglich;
vorhandene Backups niemals blind über neuere Spieldaten kopieren. Eine nach einem Absturz verbliebene
`.<AddOn>.lua.rptextstudio.lock` sperrt weitere Schreibzugriffe; erst nach Prüfung,
dass keine RPTextStudio-Instanz mehr schreibt, manuell entfernen.

Nur lokalisierte persönliche Pools werden geändert. Es wird keine Lua-Anweisung
ausgeführt. Die Bearbeitung ist auf Windows beschränkt; unbekannte Poolformen
bleiben unberührt. Account-weite Dateien und Dateien anderer Charaktere werden
nicht geändert. Import/Export und geführte Wiederherstellung folgen separat.

## Persönliche RP-Texte ab 2.1.0

1. RPTextStudio im Anwender-Modus öffnen und den gewünschten WoW-Client
   in der AddOn-Verwaltung auswählen.
2. **Persönliche RP-Texte…** öffnen und Account, Realm und Charakter über
   die Charakterauswahl eindeutig bestimmen.
3. Das gewünschte AddOn auswählen. Die Ansicht liest ausschließlich die
   entsprechende Datei im Charakterordner `WTF/Account/<Account>/<Realm>/<Charakter>/SavedVariables`.
   Account-weite Daten werden nicht herangezogen.
4. Über Sprache oder Textschlüssel filtern und eine Zeile auswählen.
   Die Vorschau zeigt die gespeicherten RP-Texte einschließlich Platzhaltern
   und Emote-Markierungen. Sie simuliert nicht die tatsächlich ausgewählte
   Laufzeitzeile oder die Standardpools.
5. Nach Logout, /reload oder Beenden von WoW erneut einlesen.

`sprachunabhängig` bezeichnet den bisherigen `personalTexts`-Bestand.
`deDE`, `enUS` und `frFR` stammen aus `personalTextsByLocale`.
Eine fehlende Datei ist normal, wenn das AddOn noch keine persönlichen
SavedVariables angelegt hat. Ist die Datei vorhanden, aber nicht auswertbar,
zeigt die Anwendung einen Hinweis statt einer vermeintlich leeren Sammlung.

Die Ansicht ist bewusst schreibgeschützt. Lua wird nicht ausgeführt.
Bearbeitung, Dateiimport/-export und Backups sind in dieser Ausbaustufe
noch nicht enthalten. Ein Praxistest mit einem echten WoW-Client steht aus.

## RPTextStudio 1.6.1: Magier-Zauberaudit

Ergebnis des Magier-Zauberaudits: `DETECT_MAGIC` und `FROST_BLAST` sind historisch/entfernt; `FELFIRE` und `PORTAL_DALARAN` haben keinen bestätigten Spieler-Lernweg. Diese vier Textschlüssel bleiben sicht- und als „Nur RP kopieren“ verwendbar, /cast-Erstellung und -Export sind gesperrt. `PORTAL`, `TELEPORT` und `CREATE_MANA_GEM` sind Sammelpools; bereits vorhandene manuelle Zuordnungen bleiben kompatibel, konkrete Orts-/Edelsteinzauber sind vorzuziehen. `ARCANE_WRATH` ist ein aktives Talent, `COMPREHEND_SCROLL` eine aktive Hilfsfähigkeit. Kuh-Verwandlung ist im Datensatz, der Lernweg aber noch nicht live bestätigt. Schwein und Schildkröte werden getrennt über die lokale Registry erkannt. Keine automatische Migration von gespeicherten Zuordnungen. CI-Fixtures: RPChatMod 0.7.3 (1.516 IDs) und MagierRP 0.2.1 (61 registrierte Familien mit DE/EN/FR-Basispools). Die Client-Zaubernamen und Ingame-Erlernbarkeit bleiben manuell zu prüfen.

Beispiel: Wähle MagierRP und `FROST_BLAST` ohne Registry-Filter. „Nur RP kopieren“ ergibt `/mrp frost_blast`. Für eine im Client erlernte Schildkröten-Verwandlung wähle `POLYMORPH_TURTLE` und den exakten Client-Zaubernamen.

## RPTextStudio 1.6.0: Zauber oder RP-Aktion?

Gemeinsame, klassenbezogene Schlüsselklassifizierung für Zauber-Manager und spätere Textinventur. Geprüfte Kategorien: registrierter Spielerzauber, aktives Talent, passiv, ausgelöster Effekt, Begleiterfähigkeit, Hilfsaktion, Kompatibilitätsalias, historischer/ungeprüfter Textpool und reine RP-Aktion. Die Oberfläche zeigt Kategorie und Begründung auch ohne lokale Registry. Bestehende Cast-Sperren bleiben aktiv; bestätigte Begleiter-/Erzählaktionen werden zusätzlich aus Cast-Makros ausgeschlossen, bleiben aber als Textschlüssel sichtbar. „Nur RP kopieren“ erzeugt ausschließlich den registrierten Slash-Befehl, ohne Zaubernamen und /cast. Historische und unbekannte manuelle Zuordnungen bleiben mit Prüfhinweis möglich. Bereits gespeicherte Zuordnungen werden nicht umgeschrieben oder gelöscht; blockierte Cast-Exporte melden einen Fehler. Keine neuen IDs, kein Lua-Ausführen, keine WoW-Änderungen. Registry-Fixierung der Editor-CI auf RPChatMod 0.7.2 (1.509 IDs). Windows-GUI und Ingame-Abnahme offen.

Beispiel: HexerRP → SPELL_LOCK wählen → „Nur RP kopieren“ ergibt `/wrp spell_lock`. Für FIREBALL einen gültigen Client-Zaubernamen eingeben und „Makro kopieren“ wählen. „Nur registrierte, im Editor sichtbare Cast-Schlüssel“ blendet reine RP-Aktionen aus. Für diese wieder den Filter deaktivieren.

## RPTextStudio 1.5.1: Historische Makros verwenden

Die im PaladinRP-Laufzeitcode definierten Altbefehle `HAMMER` (Hammer des Zorns, nicht Hammer der Gerechtigkeit) und `JUDGMENT` (Richturteil) werden bei vorhandenen, nichtleeren Basis-Textpools im manuellen Zauber-Manager erkannt. Registry-Filter bleiben kanonisch; Vorschau und Quellansicht verweisen auf den Originalschlüssel. Gespeicherte Altmakros werden unverändert exportiert. Keine neuen IDs, keine doppelten Textpools, keine Änderungen am WoW-Client.

## RPTextStudio 1.5.0: Textquellen nach Zauberschlüssel

Geprüfte Quellpfad-Zuordnungen verbinden Basis- und ausgewählte Erweiterungspools mit RP-Schlüsseln. Suche und Baum zeigen den zugeordneten Schlüssel, der Zauber-Manager zeigt Anzahl und detaillierte Quellpfade. Der vorhandene literale Paladin-Alias Seals.SEAL_OF_WISDOM = Seals.WISDOM wird an der Original-Liste erkannt, getrennt von Blessings.WISDOM. Keine zweite editierbare Alias-Kopie. Druiden-Gestaltentabellen forms werden zusätzlich erkannt. Unbekannte Zuordnungen bleiben reine Quellpools; keine Ausführung von Lua, keine automatische Makrofreigabe durch Erweiterungstexte, keine Änderung an gespeicherten Zuordnungen. Die Zuordnung ist eine konservative Quelltext-Interpretation und kein vollständiges Laufzeitmodell. Windows-GUI und Ingame-Abnahme offen.

Im Entwicklermodus im Zauber-Manager einen Schlüssel auswählen und „Textquellen anzeigen“ öffnen. Im Texteditor den AddOn-Filter und die gewünschte Sprache einstellen, „Alle Textarten“ wählen und nach dem Schlüssel suchen. Jede Zeile bleibt an ihre ursprüngliche Datei gebunden. Nicht zugeordnete Erweiterungspools können weiterhin über den Erweiterungsfilter bearbeitet werden.

## RPTextStudio 1.4.0: Erweiterungspools bearbeiten

Erweiterungstexte werden als getrennte, bearbeitbare Quellpools angezeigt. Unterstützt sind ausgewählte lokale literale Datentabellen (u. a. individual, remaining, racialHunts, voices, ambientVoices) und eigenständige add/append/extend-Aufrufe mit deklariertem root/locale-Alias. Expansion.lua ist nicht mehr pauschal ausgeschlossen. Filter „Erweiterungen (Quelltext)“; Datei und Quellpfad bleiben sichtbar. Kein Lua wird ausgeführt. Mehrdeutige wiederholte Quellpfade, gemischte Ausdrücke und nicht unterstützte Formen bleiben unberührt. Es gibt keine automatische Zusammenführung mit Basispools, keine vollständige Laufzeitinventur und keine Änderung der Makro-Registry. Sprachvergleich arbeitet mit gleichen Quellpfaden; Übersetzungen sind weiterhin manuell zuzuordnen. Bestehende Sicherungs- und Änderungsprüfungen gelten. Windows-GUI und Ingame-Abnahme offen.

Im Entwicklermodus den Sammlungsordner öffnen und Textart „Erweiterungen (Quelltext)“ auswählen. Änderungen wirken auf die konkrete Original-Liste in der angezeigten Lua-Datei, möglicherweise auf mehrere Laufzeit-Zielpools. Vor dem Speichern die Vorschau und Sprachzuordnung prüfen. Ein verbleibender nicht sichtbarer Schlüssel ist kein Nachweis fehlender Laufzeittexte.

## RP Text Studio 1.3.0 – Schnellstart

Dieses eigenständige Handbuch begleitet das Windows-Setup. Die ausführliche
Projektanleitung befindet sich im Sammlungs-Checkout unter
docs/RPTextStudio/HANDBUCH.md. Weitere Hinweise enthält die README des
[RPTextStudio-Repositories](https://github.com/Deathby-Snusnu/RPTextStudio).

## Anwender-Modus: AddOns installieren, aktualisieren oder reparieren

1. World of Warcraft vollständig schließen.
2. RP Text Studio starten. AddOns → Anwender: Installierte AddOns prüfen…
   öffnen und den richtigen WoW-Client auswählen.
3. Das Interface-Profil entsprechend dem tatsächlich verwendeten Client
   bestätigen (Forever derzeit 16001). Die Interface-Nummer allein garantiert
   keine API-Kompatibilität.
4. Entwicklungsstand wählen. Stabile Releases funktionieren nur, wenn im
   jeweiligen AddOn-Repository ein veröffentlichtes Release mit passender TOC
   existiert.
5. Installierte AddOns markieren und Einzeln aktualisieren…
   wählen. Auch bei gleicher Versionsnummer ist eine Reparatur möglich.
6. In der Vorschau werden neue Dateien, nachweislich unveränderte Originale
   sowie lokal geänderte oder nicht verifizierte Dateien unterschieden.
   Letztere bleiben geschützt. Alle erforderlichen Dateien markieren nur dann
   verwenden, wenn ihre lokalen Inhalte bewusst ersetzt werden dürfen.
7. Wenn erforderliche Dateien nicht freigegeben sind, bleibt das AddOn
   unverändert. Persönliche Änderungen vorher sichern oder manuell abgleichen.
8. Erst mit der abschließenden Installationsbestätigung wird der vorbereitete
   Ordner ausgetauscht. Ein vollständiges Backup liegt unter
   Interface/AddOns/.addon-backups. SavedVariables unter WTF bleiben unberührt.
9. WoW neu starten und das AddOn prüfen.

Die lokale Prüfsummenreferenz entsteht erst bei einer erfolgreichen
Installation. Sie erfasst nur Dateien, die dem überprüften Paket entsprechen.
Die Integritätsanzeige prüft diese Referenz und fehlende TOC-Dateien, nicht
den aktuellen Online-Inhalt. Lokale Änderungen können legitim sein.
Automatisches Zusammenführen bearbeiteter Lua-Textlisten findet nicht statt.

Der Katalog enthält elf AddOns einschließlich SchurkenRP und SchamanenRP. Fehlende AddOns ausdrücklich zur Erstinstallation auswählen. Die beiden neuen Klassen verwenden dieselbe Vorschau, Freigabe und Sicherung wie alle anderen.

## Entwicklermodus: Texte und Projekte

Projektordner öffnen oder ein Laufzeit-ZIP als Projekt entpacken. AddOn und
Navigationssprache wählen, Textpool und Zeile auswählen, DE/EN/FR bearbeiten.
Vor dem Speichern Alles prüfen. Platzhalter wie %s müssen erhalten bleiben.
Eigene Textlisten nicht ungeprüft durch GitHub-Dateien ersetzen.
Der Projektordner sollte nicht der produktive WoW-AddOn-Ordner sein.
SchurkenRP und SchamanenRP verwenden im Zauber-Manager /srp bzw. /shrp.
Passive Fähigkeiten und manuelle RP-Schlüssel wie Reinkarnation und Gifthandwerk
sind keine Cast-Makros; ihre Texte bleiben bearbeitbar.

## Wiederherstellung

WoW schließen. Die vorhandene Backup-Wiederherstellung verwenden und die
gewünschte Sicherung auswählen. Bei einer manuellen Wiederherstellung den
gesamten ursprünglichen AddOn-Ordner aus dem Backup zurückspielen, nicht nur
die TOC. Die Prüfsummenreferenz gehört zum wiederhergestellten Stand.
WTF und SavedVariables nicht löschen.

## Build und Herkunft

build_installer.bat erstellt die Windows-EXE und das Inno-Setup-Paket.
Erforderlich sind Python, Git und Inno Setup 6. Der Build erfasst die
Quellcommit-ID und Version in build_info.json. GitHub Actions stellt
ein Test-Setup zusammen mit der SHA-256-Prüfsumme als Artefakt bereit.
Ein erfolgreich gebautes Setup ersetzt weder die praktische GUI-Abnahme
noch die Ingame-Abnahme. Es erfolgt keine automatische Release-Veröffentlichung.

## Registry-gestützter Zauber-Manager

Im Entwicklermodus Projekt mit RPChatMod und Klassen-AddOns laden, Projekt → Zauber-Manager öffnen. Optional Registry-Filter aktivieren. RP-Schlüssel auswählen, angezeigte Ränge, Varianten und Textsprachen prüfen und exakten Client-Zaubernamen eingeben. Fehlende Editor-Pools im Tooltip; das ist keine vollständige Laufzeitdiagnose. Zuordnung hinzufügen und speichern. Klassensammlung kopieren übernimmt gespeicherte Zuordnungen der Klasse als getrennte Textblöcke; in WoW jeden Block einzeln ohne Überschrift einfügen. Registry fehlt oder ist ungültig: manueller Modus bleibt verfügbar. Passive/gesperrte Schlüssel bleiben ausgeschlossen. Keine automatischen Zauber oder Chatnachrichten.

## Integrierte Textinventur (ab 1.7.0)

Projekt öffnen und **Projekt → Textinventur…** wählen. Die obere Tabelle zählt je Klasse und Sprache alle im Editor erkannten Literal-Quellpools und Einträge; die untere Tabelle zeigt je RP-Schlüssel die fachlich zugeordneten Quelllisten, Registry-Status, IDs und sichtbare Sprachen. Die Zuordnung vereint kanonische Kompatibilitätsaliasse; sie zählt keine dynamisch erzeugten Laufzeitpools. Die Zahlen können daher vom Lua-Artefakt in RPAddOns abweichen. Ungespeicherte Textvarianten sind berücksichtigt. Suche/filtere die Liste und exportiere bei Bedarf die gefilterten Zeilen in eine CSV-Datei. Ein Strich bedeutet keine belastbare Angabe; ein nicht sichtbarer Schlüssel ist ein Prüfhinweis, nicht zwingend eine fehlende Übersetzung. Ohne gültige lokale Registry sind die entsprechenden Filter deaktiviert. Es wird keine Lua-Datei ausgeführt oder verändert und keine automatische Cast-Freigabe erteilt.

## Sprachparität und Dubletten (ab 1.8.0)

Neue schreibgeschützte **Projekt → Textqualität / Sprachparität…** für alle geladenen AddOns (inklusive RPChatMod, Rassen-, Ambient- und Erweiterungsquellen). Struktureller DE/EN/FR-Vergleich anhand von Dateiname und Literal-Quellpfad: nicht sichtbare Sprachpools, unterschiedliche Textanzahlen und nicht geladene Sprachen separat. Dubletten im selben Pool, Wiederverwendung über erkannte RP-Schlüssel, sonstige Poolpfade und AddOns getrennt gruppiert; Unicode-NFC und Leerraum normalisiert, Großschreibung, Satzzeichen, Platzhalter und Emote-Sterne unverändert. Filter nach AddOn/Sprache/Befund/Text, Original-Fundstellen samt Textnummer im Pool, direktes Öffnen im Editor und CSV-Export (Formelpräfixe aus untrusted Texten werden neutralisiert). Ungespeicherte Änderungen werden im Snapshot berücksichtigt. Keine automatische Löschung, Übersetzung oder Lua-Ausführung. Strukturelle Befunde sind Prüfhinweise, keine nachgewiesenen Übersetzungsfehler; Gruppen dürfen sich überschneiden. CI testet alle zehn gepinnten AddOn-Quellen.

### So geht die Prüfung

1. Projektordner laden und **Projekt → Textqualität / Sprachparität…** öffnen.
2. AddOn, Sprache und Befundtyp filtern oder nach einem RP-Schlüssel, Text oder Poolpfad suchen.
3. Befund anklicken: Detailansicht zeigt die Quellliste(n), Originaltext und bei Dubletten die Textnummer innerhalb des Pools (keine Lua-Zeilennummer).
4. Fundstelle wählen und **Quelle im Editor öffnen** drücken. Der Editor setzt Navigationsfilter passend; Texte werden nicht verändert. Bestehende Entwürfe bleiben erhalten.
5. Bei Bedarf **Gefilterte Befunde als CSV…** wählen. Je Fundstelle eine Zeile, bei nicht geladener Sprache eine Zeile ohne Fundstelle; wiederholte Befunddaten sind keine zusätzlichen Dubletten.

**Auswertung:** Unterschiedliche Poolanzahl oder fehlender gleichnamiger Pfad kann z. B. aus einer absichtlich anderen Zielregel, einem Fallback, aus einer Erweiterungsdatei oder einer nicht erkannten Lua-Struktur resultieren. Gleicher Text in mehreren Rassen oder Ziel-/Gruppenpools kann absichtlich sein. Nur tatsächlich geprüfte Einzelbefunde redaktionell bearbeiten; der Report bewertet keine Übersetzungsbedeutung und keine Laufzeitpools.

## MusicRP-Verwaltung (ab 1.9.0)

1. Projektordner im Entwicklereditor öffnen, dann **Projekt → MusicRP-Verwaltung…**.
2. AddOn, Sprache, Quellart oder Künstler wählen; im Suchfeld nach RP-Schlüssel, Titel, Motiv, Thema oder Text suchen. In `music/MusicRP.lua` sind Grundpools, gruppen-/zielbezogene Listen, Ergänzungen und Bonusmotive getrennt sichtbar. `music/CreativeVoices.lua` enthält normale RP-Dialoge und Emotes, keine Songreferenzen.
3. Zeile auswählen: Künstler/Titel sowie vorhandene Thema-/Rassenmetadaten, Fundstelle und /say-/me-Vorschau erscheinen. Sprachanzahlen beziehen sich auf erkennbare Varianten je Schlüssel/Motiv, nicht auf bestätigte Übersetzungspaare oder tatsächliche Laufzeitverfügbarkeit. Bonusreferenzen werden anhand der vorhandenen Quellstruktur angezeigt; weitere Bonuspaare ohne eigene Referenz bleiben unzugeordnet.
4. **Text bearbeiten…**: Nur eigenen RP-Dialog eingeben (keine Liedtexte). Platzhalter (%s, %p, %%) und Emote-Sterne bleiben erhalten. Nach Bestätigung wird genau das Literal gespeichert, der übrige Dateiinhalt bleibt bytegleich. Eine individuelle `.bak` neben der Datei sichert den vorherigen Stand. Diese Änderungen sind unabhängig von den noch ungespeicherten Locale-Texten des Haupteditors. Bei externen Dateiänderungen den Manager schließen und erneut öffnen.
5. **Gefilterte Texte als CSV…** erstellt eine Übersicht. **Quellhinweise…** zeigt Lese-/Strukturprobleme; betroffene Dateien sind für Bearbeitung gesperrt.

Metadaten und Poolstruktur werden nicht verändert. Neue Motive, Löschen/Reihenfolge und Änderungen von Künstler/Titel sind noch nicht Bestandteil dieses Editors. Es werden nur erkennbare Literalquellen vor dem Lua-Programmteil betrachtet; keine Lua-Ausführung, keine Prüfung der tatsächlichen Ausgabe oder Auswahlwahrscheinlichkeit. Die Ingame-Aktivierung und Zufallswahrscheinlichkeit bleiben im jeweiligen AddOn; der Manager nimmt keine Einstellung am WoW-Client vor. Änderungen für eine Installation separat wie gewohnt versionieren und deployen.

## Gemeinsame Updates (ab 2.0.0)

1. WoW vollständig schließen und im Anwender-Modus Client, Interface-Profil und GitHub-Kanal wählen.
2. **GitHub-Versionen prüfen** und **Verfügbare Updates markieren** wählen. Alternativ installierte AddOns manuell mehrfach markieren, auch für eine Reparatur bei gleicher Version.
3. **Gemeinsam aktualisieren…** lädt die ausgewählten Pakete im Hintergrund in einen temporären Ordner. Wenn ein Download oder eine Prüfung fehlschlägt, wird nichts installiert.
4. Die gemeinsame Vorschau zeigt lokale und GitHub-Version, neue Dateien, nachweislich unveränderte Originaldateien und das Ergebnis jedes AddOns. Tooltips zeigen Commit, TOC-Änderung und geschützte Dateien.
5. Nur die als aktualisierbar ausgewiesenen AddOns werden nach ausdrücklicher Bestätigung geändert. Schließen ohne Änderungen verwirft die temporären Pakete.
6. Lokal neuere AddOns werden nicht zurückgestuft. Geschützte Dateien und eine geänderte oder nicht verifizierte TOC, die ersetzt werden müsste, sperren das gesamte betroffene AddOn für das gemeinsame Update. Bei der erstmaligen Aktualisierung manuell installierter AddOns kann deshalb **Einzeln aktualisieren…** nötig sein. Eigene Inhalte dabei bewusst zusammenführen oder nach Backup einzeln freigeben.
7. Unmittelbar vor den Änderungen werden alle freigegebenen Pläne erneut geprüft. Bei späterem Fehler versucht RPTextStudio, bereits abgeschlossene Updates in umgekehrter Reihenfolge zurückzunehmen. Eine unvollständige Wiederherstellung wird mit Sicherungspfaden gemeldet; Sicherungen nicht löschen. Keine Garantie gegen Stromausfall oder gleichzeitige externe Schreibzugriffe.
8. Das Ergebnis enthält die Anzahl aktualisierter und unveränderter AddOns sowie die Pfade der Sicherungen. WoW erst danach starten, Funktion prüfen. AddOns ohne Aktualisierung können anschließend individuell geprüft werden.

Erstinstallation, Einzelprüfung und bestehende manuelle Backup-Wiederherstellung bleiben erhalten. SavedVariables unter WTF werden nicht verändert. Ein passendes Interface-Profil garantiert weiterhin keine API-Kompatibilität.


### KI-Kosten und Tokenverbrauch (C06, unveröffentlicht)

**KI-Einstellungen → KI-Kosten / Preise …** speichert selbst eingetragene
OpenAI-Preise je exakter Modellkennung und globale Warnschwellen. Die Freigabe
zeigt vor dem Versand eine grobe Schätzung und Ausgabelimits; danach werden die
verfügbaren gemeldeten Tokens und daraus geschätzten Kosten des aktuellen
Versuchs angezeigt. Fehlende Preise/Nutzungsdaten bedeuten unbekannte Kosten,
nicht null. Keine Kontostandsabfrage, keine Abrechnung, kein Kostenlimit.
Details und Grenzen siehe [KI-Charakterwerkstatt](docs/ai-character-workshop.md#ki-kostenübersicht-c06-unveröffentlicht).


### Persönliche Textqualität (C07, unveröffentlicht)

Charakter und AddOn auswählen, dann **Textqualität…**. Lokale Hinweise zu
Platzhaltern, Format, Dubletten und persönlichen Sprachvarianten aller drei
Sprachen prüfen. Optional eine Stichprobe von bis zu acht ausgewählten Zeilen
mit einer vollständig offengelegten KI-Anfrage und C06-Kostenfreigabe auf
Wiederholungen, Lore, Sprachstil und Kontakteinbindung beurteilen lassen.
Alles bleibt schreibgeschützt; keine automatischen Korrekturen.
[Details zur persönlichen Textqualität](docs/ai-character-workshop.md#persönliche-textqualität-c07-unveröffentlicht).


### Anwender- und Expertenansicht (UX-Grundlage, unveröffentlicht)

Oben in der Werkzeugleiste oder unter **Ansicht** zwischen
**Anwenderansicht** und **Expertenansicht** wählen. Die ausdrücklich gewählte
Ansicht wird lokal gespeichert. Ist noch keine Ansicht gespeichert, öffnet sich
die Anwender-Startseite (auch beim Update eines älteren Profils, in dem noch
keine Ansicht gewählt wurde). Eine gültige gespeicherte Ansicht bleibt erhalten.
Ein vorhandener ungültiger Einstellungswert führt wie bisher zur Expertenansicht;
der Start überschreibt ihn nicht. Mit einem vorhandenen Projektordner als
Startargument öffnet sich der Experteneditor für diese Sitzung, ohne die
gespeicherte Vorliebe zu überschreiben. Ein Wechsel zur Expertenansicht ist
jederzeit über die Werkzeugleiste, das Menü „Ansicht“ oder „Einstellungen
und Hilfe“ möglich.

- Die Anwender-Startseite bietet „Meine AddOns“, „Meine Charaktere“, „Meine RP-Texte“,
  „KI-Textwerkstatt“, „Übersetzungen“, „RP-Simulator“, „Sichern und übertragen“, „Einstellungen und Hilfe“, Auswahl der WoW-Installation sowie KI-Einstellungen. Die Seitennavigation
  führt zur Startseite, zum selben Charakter-Arbeitsbereich, zu Meine AddOns
  im Hauptfenster und zu bestehenden Einstellungs-/Hilfedialogen. Zum ersten Mal wird die WoW-Installation ausdrücklich gewählt.
- Die Expertenansicht behält alle bisherigen Reiter, Menüs und Funktionen.
  Ein Wechsel speichert oder verwirft keine ungespeicherten Projekttexte oder
  Übersetzungszuordnungen; sie bleiben im selben Editor, und der vorherige
  Expertenreiter wird bei der Rückkehr wieder angezeigt.
- In der Anwenderansicht sind Quelltextaktionen inklusive Tastenkürzeln
  verborgen/gesperrt. Rückkehr zum Expertenmodus erlaubt die normale
  Bearbeitung. Beim Beenden gilt weiterhin die bisherige Speicherabfrage.
  Ansichtswechsel allein startet keine WoW-Erkennung, Installation, Änderung
  von Spieldateien oder KI-Anfrage.
- Mit Tab bzw. Umschalt+Tab zwischen Bedienelementen wechseln und eine
  fokussierte Schaltfläche mit der Leertaste betätigen. Enter folgt dem
  nativen Dialog- und Texteingabeverhalten; im Hauptfenster ist es kein
  allgemeiner Ersatz für die Leertaste. Esc bricht Dialoge ab, F1 öffnet
  die Hilfe.

### Meine AddOns (U01, unveröffentlicht)

- Öffne **Meine AddOns** von Startseite oder Navigation. Erst dann startet
  einmalig die lokale WoW-Erkennung. Wähle die gewünschte bestätigte Installation;
  ein bereits im Charakter-Arbeitsbereich ausgewählter Client wird übernommen,
  falls er erkannt wird. Mit **Pfad wählen…** kann ein weiterer Pfad geprüft werden.
- Die Bestandsübersicht zeigt installierte, fehlende und ungeklärte Katalog-AddOns.
  Filter verändern nur die Ansicht, nicht Dateien. Mit **Lokal neu einlesen**
  wird der Bestand aktualisiert; bei späterem Wiederöffnen bleibt die letzte
  Übersicht zunächst erhalten.
- **GitHub-Versionen prüfen** ist ein eigener, ausdrücklich gestarteter Abgleich.
  Erkannte Updates können markiert und über die bisherigen geschützten
  Vorschauen einzeln oder gemeinsam freigegeben werden. Ein Wechsel des
  GitHub-Kanals verwirft die bisherige Versionsübersicht.
- **Zu meinen Charakteren** öffnet den gemeinsamen Charakter-Arbeitsbereich
  mit demselben ausgewählten WoW-Client. Während einer laufenden Prüfung oder
  Updatekette bleiben Navigation, Ansichtswechsel und Fensterschließung gesperrt.
  Der Expertendialog verwendet dieselbe AddOn-Verwaltung und Sicherheitslogik.

### Meine Charaktere (U02, unveröffentlicht)

- Öffne **Meine Charaktere** in der Anwenderansicht und wähle zunächst eine
  WoW-Installation, dann den gewünschten Charakter. Gleichnamige Charaktere
  bleiben über ihren Realm und Account unterscheidbar. Verschwindet der
  ausgewählte Charakter beim Einlesen, bleibt die Auswahl leer.
- Die Übersicht zeigt RP-Grunddaten, Hintergrundgeschichte, Persönlichkeit,
  Sprachstil und gespeicherte Beziehungen. Leere Angaben werden nicht aus
  WoW abgeleitet. Die Charakterübersicht liest keine persönlichen AddOn-Texte.
- **Charakterprofil anlegen… / bearbeiten…** öffnet den bisherigen Profil-Editor
  mit seinen Vorlagen sowie Import/Export und Speicherprüfung. Ein unlesbares
  Profil wird nicht überschrieben; zunächst die Datei prüfen.
- **Bezugspersonen verwalten…** öffnet die gleiche lokale Kontaktverwaltung
  wie die KI-Werkstatt, aber ohne aktive Auswahl, KI-Vorschlag oder Anfrage.
  Kontakte vormerken und anschließend ausdrücklich **Bezugspersonen speichern**
  wählen; Abbrechen verwirft vorgemerkte Änderungen. Die letzte gültige
  KI-Auswahl bleibt für die Werkstatt erhalten. Ein defekter Kontaktbestand
  wird nicht automatisch ersetzt.
- **Zu meinen RP-Texten** oder der gleichnamige Navigationsbereich öffnet
  denselben Texteditor mit derselben Charakter-/Clientauswahl. Zurück zu
  **Meine Charaktere** wechselt nur die Aufgabe. Die Expertenansicht behält
  ihren persönlichen RP-Text-Reiter und ihre bisherigen Funktionen.
- Profile und Kontakte werden in den lokalen RPTextStudio-Einstellungen
  gepflegt. Kein Speichern in WoW und keine KI-Anfrage durch Navigation.

### Meine RP-Texte (U03, unveröffentlicht)

- Öffne **Meine RP-Texte** in der Anwenderansicht. Wähle die WoW-Installation
  und ausdrücklich den Charakter (Account/Realm bleiben unterscheidbar).
  Ein beim Neueinlesen verschwundener Charakter wird nicht automatisch ersetzt.
- Die AddOn-Auswahl zeigt standardmäßig lokal belegte bzw. unklare Einträge:
  AddOn-Ordner und charakterbezogene Datei werden nur auf Vorhandensein und
  lokale Lesbarkeit geprüft. Das ist kein Live-Ladestatus, keine
  Kompatibilitäts- oder Inhaltsprüfung. Auch persönliche Altbestände ohne
  AddOn-Ordner sind erreichbar. **Alle unterstützten AddOns anzeigen** erweitert
  die Liste; bei nicht mehr sichtbarer Auswahl erneut ein AddOn wählen.
- Sprache und Textbereich filtern, nach RP-Text, Originalschlüssel, lesbarer
  Schlüsselform oder Kontext suchen. Schlüssel in der Liste werden optisch
  aufbereitet, nicht umbenannt oder als bestätigte lokalisierte Zaubernamen
  ausgegeben. Der Originalschlüssel steht im Tooltip und in den auswählbaren
  Detailangaben. Anzahl eigener Pools und Zeilen bezieht sich auf den lokal
  auswertbaren Bestand, bei Hinweisen auf einen möglichen Teilbestand.
- Einen Pool auswählen; die untere, größenverstellbare Vorschau zeigt seine
  Varianten und eine einfache Beispielausgabe. **Anlegen…**, **Bearbeiten…**
  (alternativ Doppelklick auf einen bearbeitbaren Pool) und **Löschen…** nutzen
  den vorhandenen Editor und die genaue Änderungsvorschau. Sprachunabhängiger
  Altbestand ist nur lesbar. Fehlende Charakterdateien werden nicht automatisch
  angelegt; AddOn zuerst im Spiel nutzen und WoW anschließend vollständig beenden.
- **Priorität ändern…** ist bei belegter ausreichender lokaler AddOn-Version
  und lesbarer Datei verfügbar: 0 % nur Standard, 100 % eigene Texte bevorzugen,
  dazwischen gewichtete Auswahl mit Rückfall. Nicht die allgemeine Ausgabechance.
  Jede Änderung benötigt dieselbe ausdrückliche Bestätigung, erneute Datei- und
  WoW-Prozessprüfung und Sicherung wie bisher.
- **Standardtexte vergleichen…** und **Alle Textpools…** öffnen die bestehende
  Vergleichs-/Inventuransicht. **Weitere Werkzeuge** enthält Profil, KI-Entwurf,
  KI-Sammlung, Überarbeitung, Textqualität sowie Import, Export, Sicherung und
  Charakterpaket. Keine KI-Anfrage beim bloßen Öffnen oder Filtern.
- In der Expertenansicht bleiben sämtliche unterstützten AddOns, technische
  Bezeichnungen und direkte Schaltflächen zugänglich. Client, Charakter und
  weiterhin gültige Auswahl werden beim Wechsel im gemeinsamen Editor erhalten.

### KI-Textwerkstatt (U04, unveröffentlicht)

- Öffne **KI-Textwerkstatt** in der Anwendernavigation oder über die
  Startseite. Dieselbe Auswahl von WoW-Installation, Charakter und AddOn
  gilt wie unter „Meine RP-Texte“. Die Werkstatt liest Profilstatus,
  auswählbare persönliche Sprachpools und Metadaten des lokalen Arbeitsstands.
  Es wird dabei keine KI kontaktiert, kein Profil erstellt und kein Entwurf
  automatisch wiederhergestellt.
- Die gewünschte Textsprache (deDE, enUS, frFR) wählen und die passende
  Aufgabe öffnen:
  - **Einzelnen Entwurf erstellen:** gespeichertes Charakterprofil erforderlich.
    Einen lokal belegten Pool ausdrücklich wählen (auch nach Sprachwechsel).
    Vorschläge sind nur als JSON-Sammlung exportierbar.
  - **Fehlende persönliche Texte ergänzen:** startet den vorhandenen
    Sammlungsdialog im Modus „Nur fehlende Pools erzeugen“; vorhandene Pools
    sind ausgeschlossen.
  - **Neue Varianten hinzufügen:** öffnet den Modus „Neue Varianten ergänzen“,
    in dem vorhandene Zeilen nicht ersetzt werden.
  - **Vorhandene Texte überarbeiten:** einen persönlichen Pool der gewünschten
    Sprache sowie das Ziel „Charakterstimme vertiefen“, „Stil und Ausdruck
    verbessern“, „Weniger Wiederholungen, mehr Abwechslung“ oder „Kürzer
    und natürlicher formulieren“ wählen. Vorhandene Texte können auch ohne
    Profil überarbeitet werden; der Sammlungsdialog zeigt die ausgewählten
    Pools und erlaubt zusätzliche Wünsche. Nur freigegebene Vorschläge
    ersetzen Originalzeilen.
- Die Aufgaben sind Voreinstellungen für bestehende Dialoge, keine eigenen
  KI-Anfragen. Bei Sammlungen bleiben alle Pools zunächst unmarkiert; die
  Sprache ist ein Filter, kein dauerhaftes Verbot anderer Sprachen. Die
  Dialoge prüfen lokale Quellen und vollständigen Bestand erneut. Fehlende
  Charakterdateien werden nicht angelegt: Entwürfe können exportiert, aber
  erst nach Anlage der Datei durch WoW überprüft übernommen werden.
- **KI-Sammlung und lokaler Arbeitsstand** öffnet alle bisherigen
  Sammlungsmodi einschließlich vorhandener Entwürfe. Liegt ein Arbeitsstand
  vor oder ist seine Prüfung unklar, sind die neuen Sammlungs-Aufgabenkürzel
  gesperrt, bis der Zustand im Sammlungsdialog geklärt wurde. Ein einzelner
  exportierbarer Entwurf bleibt unabhängig davon möglich. Fortsetzen erfordert
  wie bisher erneute Anzeige und Freigabe der ausstehenden Anfragen.
- **Charakterprofil bearbeiten…** und **KI-Einstellungen…** öffnen dieselben
  lokalen Editoren und Anbieter-Einstellungen. OpenAI/Ollama, Profildaten,
  Bezugspersonen, Kostenhinweise und exakte Nutzdaten vor dem Senden prüfen.
  Keine automatische Wiederholung oder Übernahme; bei einer Übernahme bleiben
  Konflikt-, WoW-Prozess- und Sicherungsprüfungen verbindlich. Direkte
  Expertenfunktionen und die KI-Werkzeuge unter „Meine RP-Texte“ bleiben erhalten.

### Übersetzungen (U05, unveröffentlicht)

- Öffne **Übersetzungen** über die Anwendernavigation oder die Startseite.
  Mit derselben WoW-Installation, demselben Charakter (Account/Realm
  unterscheidbar) und AddOn wie unter „Meine RP-Texte“ arbeiten.
- Persönliche lokalisierte Textpools werden nach Originalschlüssel und Kontext
  zusammengefasst. Die Spalten **DE**, **EN**, **FR** zählen persönliche
  Varianten; „–“ bedeutet kein persönlicher Pool mit Texten. Standardtexte
  und sprachunabhängiger Altbestand sind keine Übersetzungsquellen. Ein
  vorhandener Zielpool ist kein Nachweis einer vollständigen oder guten
  Übersetzung. Gleiche Zeilennummern werden nicht automatisch verknüpft.
- Wähle **Quellsprache** und **Zielsprache** (alle sechs Richtungen möglich;
  gleiche Sprache ist ungültig). Die Liste unterscheidet vorhandene Zielpools,
  fehlende auswählbare Übersetzungsziele, fehlende persönliche Quelltexte,
  lokal nicht eindeutig belegte Ziele und inkompatible Platzhalter.
  Die lokale Sammlungsprüfung ist absichtlich streng; bei unvollständig
  auswertbarem Bestand wird kein vermeintlich fehlender Pool angeboten.
  Quellenhinweise erscheinen im Tooltip. Das ist keine Live-Aussage über WoW.
- Nach Status oder RP-Schlüssel, Kontext und Textinhalt filtern. Pool
  auswählen, um vorhandene Quell- und Zieltexte nebeneinander zu lesen.
  Die Filter in dieser Übersicht ändern nur die Anzeige.
- **Fehlende Übersetzungen vorbereiten…** öffnet die bekannte KI-Sammlung
  mit der gewählten Quell-/Zielsprache und dem Modus „Fehlende Übersetzungen
  erstellen“. Der Sprachfilter gilt als Voreinstellung, nicht als
  unveränderliche Beschränkung; keine Pools sind automatisch markiert.
  Pools bewusst auswählen und sämtliche Nutzdaten und Kostenhinweise
  vor dem Versand prüfen. Ein Charakterprofil ist optional.
  Bei zwischenzeitlich geänderten Dateien muss die aktualisierte Übersicht
  vor dem Öffnen erneut bestätigt werden.
- Ein vorhandener oder nicht sicher prüfbarer lokaler KI-Arbeitsstand
  sperrt neue Übersetzungsstarts. **Arbeitsstand prüfen…** öffnet denselben
  Sammlungsdialog. Keine automatische Wiederherstellung oder Wiederaufnahme.
  Nur vollständige freigegebene Zielpools können exportiert oder nach
  erneuter Konflikt-, Datei- und WoW-Prozessprüfung mit Sicherung übernommen
  werden. Bereits vorhandene Übersetzungen bleiben im Übersetzungsmodus
  unverändert. Die Expertenfunktionen zum Übersetzen/Verknüpfen allgemeiner
  AddOn-Quelltexte sind weiterhin separat verfügbar.

### RP-Simulator (U06, unveröffentlicht)

- Öffne **RP-Simulator** in der Anwendernavigation oder über die Startseite.
  Wähle bewusst WoW-Installation, Charakter und AddOn; dieselbe Auswahl gilt
  in den anderen persönlichen Arbeitsbereichen.
- Filtere nach Sprache, Textbereich, Schlüssel, Kontext oder Text. Die Tabelle
  zeigt nur lokal auswertbare persönliche Sprachpools und literale
  Standardpools. „–“ bedeutet keine eindeutige Variante in dieser Quelle;
  Quellenhinweise erscheinen im Tooltip. Das ist kein Live-Ladestatus.
- Wähle einen Pool und die Quelle **Persönlich** oder **Lokaler Standard**.
  Wähle eine konkrete Variante oder eine zufällige verwendbare Variante.
  Testnamen für Ziel (%s) und beim HexerRP Dämon (%p) sind optional, sofern der
  Text sie nicht benötigt. %% ergibt ein Prozentzeichen. Ungültige Texte und
  fehlende Platzhalterwerte werden nicht ausgegeben; auch die Länge der
  ersetzten Variante wird geprüft. Musikbezogene Pools erscheinen nur als Text.
- **Gewichtete Testauswahl** ist nur verfügbar, wenn die lokale TOC-Version
  die dokumentierte Mindestversion erfüllt, die gespeicherte Priorität lesbar
  und der persönliche Bestand vollständig auswertbar ist. Der Testwert
  startet mit der gelesenen Priorität, verändert sie jedoch nicht in WoW.
  0 % wählt nur Standard, 100 % bevorzugt persönliche Texte; dazwischen entscheidet
  ein Zufallswurf. Bei nicht verwendbarer bevorzugter Quelle ist im Modell
  ein Rückfall auf die andere Quelle möglich (außer bei 0 %), ausschließlich
  innerhalb desselben Schlüssels, Kontexts und derselben Sprache.
- **Testausgabe erzeugen** zeigt eine Probe mit Charaktername und Quelle;
  **10 Zufallsausgaben testen** zeigt bei Zufallsauswahl zehn Proben mit
  Quellenstatistik. Geänderte Dateien erfordern erneute Poolauswahl.
  Vorschau und Testwerte werden nicht in Charakterdateien gespeichert.
- Das Modell ist ausdrücklich keine WoW-Laufzeit: keine Lua-Ausführung,
  KI-Anfrage, echten Chatkanäle, Zielzustände, Zauber-/Chat-Auslöser oder
  Cooldowns; keine Rassen-, Sprach-, Kontext- oder Altbestand-Rückfälle.
  Die tatsächliche Ingame-Ausgabe muss weiterhin separat geprüft werden.

### Sichern und übertragen (U07, unveröffentlicht)

- Öffne **Sichern und übertragen** in der Anwendernavigation oder über die
  Startseite. Wähle ausdrücklich Client und Charakter (Account/Realm beachten).
  Bei den AddOn-spezifischen Aktionen gilt auch die gemeinsame AddOn-Auswahl.
- **Charakterpaket exportieren…** liest den lokalen Paketbestand in der
  vorhandenen Paketwerkstatt ein. Dort Bestandteile prüfen und anhaken:
  Profil, Bezugspersonen, persönliche lokalisierte Texte je AddOn, belegte
  Textpriorität und unterstützte Ausgabesprache. Hinweise zu ausgelassenen
  Daten beachten und in eine neue JSON-Datei exportieren.
- **Charakterpaket importieren…** öffnet die Dateiauswahl und anschließend
  die Paketwerkstatt für den oben genannten Zielcharakter. Jeden Bestandteil
  einzeln prüfen und bestätigen. Standardmäßig nur fehlende Textpools
  ergänzen, RP-Namen des Ziels beibehalten, nur fehlende ungebundene
  Bezugspersonen ergänzen. Keine automatische Komplettübernahme.
  Voraussetzung für das Paket ist nur der ausgewählte Charakter; AddOn-
  Bestandteile werden jedoch nur über vorhandene geeignete Zieldateien übernommen.
  Pakete enthalten keine Zugangsdaten, Account-/Pfadbindungen oder
  sprachunabhängigen Altbestand, können aber persönliche Namen, Lore und
  Beziehungsinformationen enthalten. Es ist kein vollständiges WoW-Backup.
- **Textsammlung exportieren… / importieren…** verwenden das bestehende
  JSON-Sammlungsformat für lokalisierte persönliche Textpools des gewählten
  AddOns in allen vorhandenen Sprachen. Beim Import standardmäßig nur
  fehlende Pools hinzufügen oder ausdrücklich passende vorhandene ersetzen.
  Fremde AddOns und veränderte Zieldateien werden abgewiesen.
- Unter **Lokale Sicherungen** erscheinen RPTextStudio-Backup-Dateien des
  gewählten Charakters und AddOns mit Änderungszeit und Größe; ihr Inhalt
  wird erst bei der Wiederherstellung geprüft. Es wird keine Sicherung
  vorausgewählt. Bei geändert angezeigtem Sicherungsbestand neu einlesen
  und neu auswählen.
- **Ausgewählte Sicherung prüfen und wiederherstellen…** öffnet die vorhandene
  Änderungsvorschau, ohne den Dateiauswahldialog zu wiederholen. Die
  Wiederherstellung ersetzt nur den lokalisierten persönlichen Textbestand
  durch den der ausgewählten Sicherung; neuere Pools können gelöscht
  werden. Andere SavedVariables-Einstellungen bleiben unverändert.
  Vor dem Speichern alle WoW-Clients schließen und ausdrücklich bestätigen;
  Konfliktprüfung und neue Sicherung erfolgen im bestehenden Schreibpfad.
  Ohne sicher eingelesene Zieldatei bleiben Textsammlung und Wiederherstellung
  gesperrt. Es werden keine neuen SavedVariables-Dateien angelegt.
- Alle Aktionen sind offline; keine KI-Anfrage oder automatische Dateiübernahme.
  Die bisherigen Experten- und Texteditor-Werkzeuge bleiben verfügbar.

### Einstellungen und Hilfe (U08, unveröffentlicht)

- Öffne **Einstellungen und Hilfe** über Startseite oder Seitennavigation.
  Alternativ im Expertenmodus unter **Hilfe → Anwender: Einstellungen und
  Hilfe** ausdrücklich in die Anwenderansicht wechseln; die gewählte Ansicht
  wird wie zuvor lokal gespeichert. Ungespeicherte Expertenentwürfe bleiben
  erhalten. **Zur Expertenansicht** führt zurück in den bestehenden Editor.
- Oben steht die installierte RPTextStudio-Version mit Buildkennung. Die
  WoW-Übersicht zeigt, ob im Charakter-Arbeitsbereich eine Installation gewählt
  ist, und die Anzahl zuletzt erkannter Charaktere. Die Seite startet keine
  neue WoW-Erkennung. **Installation auswählen…** führt zur gemeinsamen
  Client-Auswahl.
- **KI-Einstellungen…** öffnet den vorhandenen Anbieter-/Modell-/Kosten-
  Dialog. Die Übersicht zeigt nur die lokal lesbare Anbietervorgabe und ob
  eine Modellvorgabe vorhanden ist; keine Modellkennungen oder Zugangsdaten
  werden angezeigt oder geprüft. Nach Schließen des Dialogs wird diese lokale
  Zusammenfassung aktualisiert.
- **Nach Updates suchen…** öffnet den bestehenden App-Update-Dialog und
  stößt eine ausdrückliche Release-Prüfung an. Der Status auf der Seite stammt
  aus diesem Controller; er ist keine erneute Online-Abfrage. Die automatische
  Startprüfung lässt sich wie bisher dort einstellen (nur gebaute Windows-App).
  Download, unabhängige Signatur-/Prüfsummenprüfung und Installer-Start
  bleiben getrennte Schritte mit den bisherigen Schutzprüfungen.
- **Handbuch öffnen** zeigt die bestehende Bedienungsanleitung. **Diagnose
  öffnen…** nutzt die vorhandene lokale Momentaufnahme und bereinigte
  Kopierfunktion. Online-Prüfungen im Diagnosedialog müssen bewusst ausgelöst
  werden; es erfolgt keine KI-Textgenerierung.
- **Feedback geben…** öffnet den vorhandenen Issue-Entwurf mit Vorschau.
  Angaben und mögliche öffentliche Sichtbarkeit vor dem Browseraufruf prüfen;
  das Issue veröffentlichst du selbst. **Projekt unterstützen…** zeigt nur
  die freigegebenen freiwilligen Links, die erst bei Klick im Browser öffnen.
  RPTextStudio bleibt unabhängig davon kostenlos. Keine automatische
  Datenübermittlung oder Werbung beim Öffnen der Übersicht.
- Alle bisherigen Menüeinträge, Freigaben und Expertenzugänge bleiben
  erhalten; auch ohne ausgewählte WoW-Installation ist die Seite verfügbar.

Die Aufgabenansichten U01–U08 sind damit implementiert. Die bestehenden
Dialoge werden weiterverwendet; übergreifende Aktionssuche, Designsystem,
Barrierearmut und praktische Abnahme folgen in weiteren Schritten.
