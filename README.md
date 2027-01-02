# Readme

## Windows-Installer und Release-Entwurf

Der aktuelle Quellstand ist 2.6.2 mit nachfolgender, unveröffentlichter Entwicklung.
Der stabile Release 2.6.2 wurde am 29. Dezember 2026 mit signiertem Update-Manifest veröffentlicht. Downloads stehen unter
[Releases](https://github.com/Deathby-Snusnu/RPTextStudio/releases).
Der Windows-Build erzeugt ein befristetes CI-Artefakt mit Versions-/Commit-Metadaten
und Prüfsumme. Maintainer können über den manuellen Workflow einen
unveröffentlichten, geprüften Release-Entwurf vorbereiten. Eine Veröffentlichung
bleibt ein separater manueller Schritt. Siehe
[Windows-Installer und Release-Verfahren](WINDOWS-INSTALLER.md).

## RPTextStudio 2.6.2: Stabilität und Bedienkomfort

**Nachfolgender Entwicklungsstand (C01a, unveröffentlicht):** Im Hauptfenster
führt der Reiter **Persönliche RP-Texte** direkt zur Charakterverwaltung.
WoW-Installation bewusst auswählen; kein AddOn-Projekt nötig. Die Funktionen
zum Bearbeiten, Importieren, Sichern, KI-Entwurf und zur persönlichen Priorität
verwenden dieselben geprüften Abläufe wie der bestehende Dialog. Allgemeine
Quelltexte bleiben in einem eigenen Reiter; nicht gespeicherte Änderungen
bleiben beim Wechsel erhalten.

**C02 (unveröffentlicht):** „Standardtexte vergleichen…“ stellt nach Sprache,
Schlüssel und Kontext lokale installierte Standardpools den persönlichen
Varianten gegenüber. Einzelne Standardzeilen lassen sich nach Vorschau und
Freigabe ergänzen; vorhandene Zeilen bleiben erhalten, exakte Duplikate
werden übersprungen. Nur eindeutig belegte Quellpools; keine Simulation
der Laufzeit oder automatische KI-Anfrage. Quelltextdateien bleiben unverändert.

**C03 (unveröffentlicht):** „Textinventur…“ bietet die AddOn-übergreifende
Übersicht des ausgewählten Charakters: bestätigte Standardpools, persönliche
Varianten, fehlende eigene Pools und unklarer oder sprachunabhängiger Bestand.
Filter für Sprache, Bereich, AddOn und Status; gezielt vergleichen, eigene
Varianten bearbeiten/anlegen oder einen KI-Entwurf vorbereiten. Keine
Laufzeit-Abdeckungsquote, kein automatisches Schreiben oder KI-Aufruf.

**C04 (unveröffentlicht):** Im Charakterprofil öffnet „Vorlagenbibliothek…“
integrierte Stilvorlagen (ausgewogen, rustikal, episch, sarkastisch,
naturverbunden) und eigene benannte Stil-/Profilkopien. Stilregler frei
anpassen, Entwurf als Vorlage speichern, JSON importieren/exportieren und
gezielt in andere Profilentwürfe übernehmen. Bibliothek lokal und getrennt
von Charakterprofil, SavedVariables, Bezugspersonen und KI-Einstellungen.

**C05 (unveröffentlicht):** „Charakterpaket…“ bündelt ausgewählte lokale
Profil-, Beziehungs-, Text- und Einstellungsdaten (Priorität, RP-Ausgabesprache)
für mehrere AddOns als portables JSON. Zielcharakter ausdrücklich auswählen,
Bestandteile einzeln prüfen und übernehmen. Keine automatische Kopie von
Accountbindungen, Zugangsdaten, Altbestand oder KI-Kontaktauswahlen.

**C07 (unveröffentlicht):** „Textqualität…“ prüft persönliche Sprachbestände
lokal auf technische Befunde und Dubletten; optional KI-Hinweise für ausdrücklich
gewählte Stichproben mit Kostenfreigabe. Keine automatische Korrektur.

**UX-Grundlage (unveröffentlicht):** Anwender- und Expertenansicht per
Werkzeugleiste oder Menü wechseln. Aufgabenorientierte Startseite mit
Anwendernavigation; alle bestehenden Editoren/Workflows bleiben erhalten,
auch ungespeicherte Quellentwürfe. Ansicht lokal merken.
Ohne gespeicherte Ansicht startet RPTextStudio jetzt in der Anwenderansicht.
Eine ausdrücklich gespeicherte Ansicht bleibt beim Update erhalten; ein
Projektordner als Startargument öffnet nur für diese Sitzung den Experteneditor.

**U01 (unveröffentlicht):** „Meine AddOns“ direkt im Hauptfenster:
WoW-Installation wählen, lokalen Bestand nach Status filtern,
GitHub-Versionsabgleich ausdrücklich starten, geprüfte Updates/Installationen
mit den bestehenden Schutzmechanismen ausführen. Expertenansicht behält den
bisherigen Dialog. Laufende AddOn-Vorgänge blockieren Ansichtswechsel.

**U02 (unveröffentlicht):** „Meine Charaktere“ und „Meine RP-Texte“ sind
getrennte Aufgabenbereiche mit derselben Auswahl von WoW-Client, Account,
Realm und Charakter. Profile, Lore, Sprachstil und Bezugspersonen lokal ansehen
und über die bekannten Editoren pflegen; keine AddOn-Datei oder KI-Anfrage
für die Charakterübersicht erforderlich. Bezugspersonen lassen sich ohne
aktive KI-Auswahl verwalten.

**U03 (unveröffentlicht):** „Meine RP-Texte“ konzentriert sich auf die
manuelle Textpflege. Lokal belegte AddOn-Ordner bzw. Charakterdateien erscheinen
in der Auswahl; weitere unterstützte AddOns lassen sich einblenden (kein
Ingame-Ladestatus). Sprach-/Bereichsfilter, Suchfeld, Textpool-Zahlen,
verschiebbare Vorschau und klare Textpriorität. Weitere KI-, Prüf- und
Transferwerkzeuge bleiben über ein Menü verfügbar. Änderungen ausschließlich
über die vorhandene sichere Vorschau, Bestätigung und Sicherung.

**U04 (unveröffentlicht):** „KI-Textwerkstatt“ direkt in der
Anwendernavigation mit derselben Client-/Charakter-/AddOn-Auswahl.
Einzelentwürfe, fehlende persönliche Pools, neue Varianten und Überarbeitung
mit Sprach- und Zielvorgaben; der bestehende Einzeldialog bzw. die
Sammlungswerkstatt prüft Auswahl, Profildaten und Kosten vor jeder Freigabe.
Gespeicherte Arbeitsstände werden nur angezeigt und lassen sich ausdrücklich
im Sammlungsdialog prüfen. Kein automatischer KI-Aufruf oder Schreibzugriff.

**U05 (unveröffentlicht):** „Übersetzungen“ zeigt persönliche DE-/EN-/FR-
Pools mit Variantenanzahl je Schlüssel und Kontext, Quell- und Zielvorschau,
Sprachrichtung sowie Status- und Suchfilter. Nur fehlende, lokal belegte
und kompatible Zielpools im bestehenden Übersetzungsmodus vorbereiten.
Vorhandene Texte und Altbestand bleiben geschützt, kein automatisches
Senden oder Speichern. Lokale Arbeitsstände und geänderte Dateien
müssen wie bisher geprüft werden.

**U06 (unveröffentlicht):** „RP-Simulator“ bietet eine kontrollierte,
schreibgeschützte Vorschau persönlicher und lokal belegter Standardvarianten
pro Sprache, RP-Schlüssel und Kontext. Ziel-/Dämon-Testnamen einsetzen,
eine konkrete Variante oder bis zu zehn Zufallsausgaben prüfen und bei belegter
Mindestversion das persönliche Prioritätsmodell testen. Keine KI-Anfrage,
Dateiänderung, Lua-Ausführung oder echte WoW-Laufzeitsimulation; insbesondere
keine echten Auslöser, Chatkanäle, Cooldowns oder kontextübergreifenden Rückfälle.

**U07 (unveröffentlicht):** „Sichern und übertragen“ bündelt die bestehenden
Charakterpaket- und Textsammlungsfunktionen sowie eine lokale Sicherungsliste
für den gewählten Charakter und das gewählte AddOn. Paketbestandteile wählen
und einzeln prüfen; lokale RPTextStudio-Backups ausdrücklich auswählen und
nur persönliche lokalisierte Textpools wiederherstellen. Keine neuen
SavedVariables, kein vollständiges WoW-Backup und keine automatischen
Importe. Vor Änderungen bleiben Vorschau, Prozessprüfung und Sicherung Pflicht.

**U08 (unveröffentlicht):** „Einstellungen und Hilfe“ bündelt die vorhandenen
Einstellungen, Update-, Hilfe-, Diagnose-, Feedback- und Unterstützungsdialoge.
Lokale Version, Buildkennung, KI-Anbietervorgabe und vorhandenen Update-Status
anzeigen, ohne Zugangsdaten auszulesen oder eine Online-Prüfung zu starten.
WoW-Installation wählen, KI-Einstellungen öffnen, App-Updates ausdrücklich
prüfen und bei Bedarf in den Expertenmodus wechseln. Feedback wird erst nach
Prüfung selbst auf GitHub veröffentlicht; Unterstützung bleibt freiwillig.

**A01 – Abnahmephase (unveröffentlicht):** Die acht Aufgabenbereiche sind
gemergt. Der [UX-Abnahmeplan](docs/abnahme/ux-arbeitsbereiche.md) bündelt
bereichsübergreifende Tests mit synthetischen Charakteren, eine Windows-CI-
Bildstrecke und die noch offenen praktischen Bedien-, Sicherheits- und
Releaseprüfungen. Kein unveröffentlichtes Setup über die produktive
Installation installieren.

**A02a – Erste Bildbefunde (unveröffentlicht):** A01-CI ist grün; die
18 A01-Vorschauen hatten jedoch eine erzwungene Breite von 1944 und
fehlende Schriftglyphen. Scrollbare Arbeitsbereiche und kompaktere
Bediengruppen beheben die Mindestgrößenfalle; die Windows-Bildstrecke
prüft nun native Schriftglyphen und tatsächliche Widget-Größen.
PR #114 gemergt: sieben Workflows erfolgreich, alle 18 neuen Windows-PNGs
bei beiden Sollgrößen und mit lesbarer Segoe-UI-Schrift gesichtet.

**A02b – Kompaktere Arbeitsbereiche (unveröffentlicht):** Aktive statt
verdeckte Charakterseite bestimmt die Layoutgröße. Primäre Textpool- und
Übersetzungsaktionen stehen vor der Liste; kompakte Tabellen und
vollständige Zell-Tooltips erleichtern die Bedienung. Die erneute
Windows-Bildstrecke prüft auch die Erreichbarkeit realer Aktionsbuttons.
PR #115 gemergt, sechs Workflows erfolgreich. Alle 18 neuen Windows-PNGs
gesichtet, 42/42 geprüfte Aktionswege erreichbar.

**A02c – Windows-Praxisabnahme (unveröffentlicht):** Das Entwicklerskript
`dev_ux_fixture.py` erzeugt einen neuen temporären synthetischen Testbestand
für die manuelle Abnahme, ohne bestehende WoW-Dateien oder App-Einstellungen
zu lesen oder zu verändern. Der [Windows-Kurztest](docs/abnahme/ux-kurztest.md)
erklärt die getrennte Testumgebung und die Prüfschritte. Reale Abnahme und
Releasefreigabe bleiben offen.

- App-Updates mit optionalem Hinweis beim Start und unabhängig signiertem
  Installer-Download für spätere neuere Releases.
- Verfügbare KI-Modelle ausdrücklich abfragen, differenzierte API-Fehler
  erhalten und Modellzugriff getrennt von Generierung testen.
- KI-Sammlungen lokal sichern, nach Unterbrechungen wiederherstellen und
  fehlende Anfragen nach erneuter Freigabe fortsetzen; geänderte
  SavedVariables sicher abgleichen.
- Bis zu 256 wiederverwendbare Bezugspersonen pro Charakter speichern;
  weiterhin höchstens vier aktive Bezugspersonen pro KI-Anfrage.
- Feedback, freiwillige Projektunterstützung und bereinigte Diagnose.

[Release-Notizen](docs/releases/2.6.2-notes.md) ·
[Abnahmecheckliste](docs/releases/2.6.2-checklist.md) ·
[Entwicklungsfahrplan](docs/entwicklungsfahrplan.md)

### Status und Diagnose

**Hilfe → Status und Diagnose…** zeigt im Entwicklungsstand die lokale WoW-
Installation, mögliche laufende Clients, AddOn-Stand und KI-Konfiguration.
Nur ausdrücklich bestätigte Prüfungen fragen GitHub bzw. Modellmetadaten ab;
es findet keine KI-Textgenerierung statt. Ein bereinigter Bericht lässt sich
vor dem Teilen prüfen und kopieren.

### Projekt unterstützen

RPTextStudio entsteht mit Freude am Rollenspiel und bleibt kostenlos.
Wer mir freiwillig eine kleine Freude machen möchte, findet hier meine
[Amazon-Wunschliste](https://www.amazon.de/hz/wishlist/ls/29KQ4RBSWTMXE)
und meinen [PayPal.Me-Link](https://www.paypal.me/RPTextStudio) ohne Betragsvorgabe.
Auch Fehlerberichte, Verbesserungsvorschläge und ein einfaches Dankeschön
sind willkommen. In der App gibt es dazu **Hilfe → Projekt unterstützen…**.

### Feedback und Verbesserungsvorschläge (ab 2.6.2)

**Hilfe → Feedback geben…** bereitet Fehlerberichte, Funktionswünsche,
Bedienungsfeedback und allgemeines Feedback als GitHub-Issue-Entwurf vor.
Optionale technische Basisdaten, Vorschau, ausdrückliche Browserfreigabe,
Kopieren/Markdown-Export und vier Issue-Vorlagen. Kein GitHub-API-Key und
keine automatische Veröffentlichung; Nutzer prüfen und veröffentlichen
selbst im Browser. Private Daten werden nicht automatisch gesammelt.
Siehe [Handbuch](HANDBUCH.md#feedback-geben-ab-262).

### App-Updateprüfung (ab 2.6.2)

**Hilfe → Nach Updates suchen…** zeigt den letzten stabilen Release,
Versionshinweise und die Installergröße. Die optionale Startprüfung meldet
ein verfügbares App-Update in der Statusleiste. Die GitHub-Release-Seite
öffnet sich nur auf Klick. Der signierte Download und der interaktive
Installer-Start sind angebunden. Ein vom Release unabhängiger öffentlicher
Prüfschlüssel ist im Quellcode hinterlegt. 2.6.2 ist der erste veröffentlichte
signierte Release und muss von 2.6.1 aus noch manuell installiert werden.
Keine automatische Schließung anderer Programme oder ungefragte Installation. Siehe
[Handbuch](HANDBUCH.md) und [Update-Signatur für Maintainer](UPDATE-SIGNING.md).

## RPTextStudio 2.6.1: Zentrale KI-Einstellungen

Unter **Übersetzungen → KI-Einstellungen…**, in **Persönliche RP-Texte…**
und direkt in jedem KI-Dialog lassen sich die Zugangsdaten und bevorzugten
Modelle einmal für alle Charaktere einstellen. Den API-Key einfügen und
bewusst **Nur für diese Sitzung** oder **Dauerhaft speichern…** wählen.
Dauerhafte Speicherung erfolgt nur in der Windows-Anmeldeinformationsverwaltung
des aktuellen Benutzers (`RPTextStudio/OpenAI`), nicht in Klartextdateien.
Ohne Windows-Speicher bleibt die Sitzungsoption verfügbar. Die Vorgaben für
Anbieter, Modelle und Ollama-Port/-Zeitlimit werden getrennt gespeichert;
die lokale Cloud-Abschaltung wird nie vorausgewählt. Zugriffstest, Austausch
und Entfernen sind ausdrücklich auszulösen. Kein automatischer KI-Aufruf.
Siehe [Handbuch](HANDBUCH.md#zentrale-ki-einstellungen-ab-261).

## RPTextStudio 2.6.0: AI Character Workshop

**Phase 1 – Charakterprofile:** Unter **AddOn-Verwaltung → Persönliche RP-Texte… →
Charakterprofil…** lassen sich Lore, Volk, Klasse, Persönlichkeit, Beziehungen,
Begleiter, Sprachstil und sechs Stilregler für den gewählten Charakter verwalten.
Das Profil gilt für alle AddOns dieses Charakters und bleibt unabhängig von
SavedVariables und persönlicher Textpriorität. Import und Export nutzen ein
eigenes portables JSON-Format. Die Funktion ist vollständig lokal und benötigt
weder eine KI noch einen API-Schlüssel.

**Phase 2 – KI-Textentwurf:** Im selben Dialog **KI-Textentwurf…** öffnen,
einen lokal belegten Pool und die Sprache auswählen, Profilfelder für die
Übermittlung markieren und die Anfrage an den ausgewählten Anbieter ausdrücklich
freigeben. Der Modellname ist einstellbar; OpenAI-Key und Modell können aus den
zentralen KI-Einstellungen oder alternativ `OPENAI_API_KEY` stammen. Pro bewusst gesendeter Anfrage können
1–8 originale Varianten validiert, angesehen und in eine neue JSON-Sammlung
exportiert werden. Bei OpenAI sind Kosten möglich; ChatGPT-Abos enthalten kein
API-Guthaben. Keine automatische Übernahme oder Wiederholung.

**Phase 3a – bestehende persönliche Texte überarbeiten:** Einen vorhandenen
lokalisierten Textpool in der Tabelle markieren und **KI-Überarbeitung…**
öffnen. Auch manuelle persönliche Schlüssel ohne SpellRegistry-Eintrag sind
möglich. Wähle bis zu acht Originalzeilen pro bewusst freigegebener Anfrage,
Überarbeitungsziel und optional Lore-Felder; ohne gespeichertes Profil funktioniert
die Überarbeitung anhand der Originaltexte. Original und editierbarer Vorschlag
stehen nebeneinander. Nur ausdrücklich freigegebene Zeilen können nach der
normalen Änderungsvorschau, WoW-Prozessprüfung und Sicherung übernommen werden.
Nicht ausgewählte Zeilen und andere Pools bleiben unverändert.

**Phase 3b – KI-Sammlung:** Über **KI-Sammlung…** mehrere Pools und Sprachen
des aktuell ausgewählten AddOns gemeinsam bearbeiten. Standardmäßig werden nur
fehlende persönliche Pools erzeugt; wahlweise neue Varianten ergänzen, Pools
bewusst ersetzen oder vorhandene Zeilen überarbeiten. Vor dem Start werden alle
Anfragen und ihr Umfang angezeigt. Abbrechbare, nacheinander ausgeführte Batches
liefern editierbare Vorschläge zur selektiven Freigabe und zum Export oder zur
abgesicherten Übernahme. Pro Lauf maximal 24 Anfragen und 512 Vorschläge;
jeweils ein AddOn, keine AddOn-übergreifende Schreibtransaktion. Siehe
[Handbuch](HANDBUCH.md#ai-character-workshop--ki-sammlung-phase-3b) und
[Entwicklungsplan der Charakterwerkstatt](docs/ai-character-workshop.md).

**Phase 4a – mehrsprachige Charakterstimme:** Im Dialog **KI-Sammlung…**
den Modus **Fehlende Übersetzungen erstellen** und die Quellsprache (deDE,
enUS oder frFR) wählen. Persönliche Texte werden in noch fehlende, lokal
belegte Zielpools derselben Schlüssel/Kontexte übertragen; Namen, Charakterstimme,
Platzhalter und Emote-Typ sollen erhalten bleiben. Bestehende Zielpools
werden nicht angeboten. Quelltext und Vorschlag vergleichen, bearbeiten und
vollständige Zielpools freigeben. Optionales Lore-Profil, kein Zwang zur
Neugenerierung. Siehe [Handbuch](HANDBUCH.md#ai-character-workshop--mehrsprachige-charakterstimme-phase-4a).

**Phase 4b – Charakterbeziehungen:** In KI-Textentwurf, KI-Überarbeitung
und KI-Sammlung über **Bezugspersonen…** bis zu 256 Kontakte pro Hauptcharakter
lokal speichern (lokales Profil oder portable JSON-Datei), suchen und bearbeiten.
Beziehung und ausgewählte RP-Felder werden lokal als Kopie gespeichert. Bis zu
vier Kontakte ausdrücklich aktivieren oder die letzte Auswahl bewusst laden;
neue KI-Werkstätten starten leer. Optional per OpenAI/Ollama einen bearbeitbaren
Beziehungsvorschlag aus ausdrücklich gewählten Profilfeldern erzeugen und erst
nach Prüfung in den Kontakteditor übernehmen. Keine automatische Übermittlung,
Speicherung oder Änderung der beteiligten Profile oder SavedVariables. Siehe
[Handbuch](HANDBUCH.md#ai-character-workshop--bezugspersonen-phase-4b).

**Phase 4c – Anbieterwahl:** In allen Charakterwerkstatt-Dialogen sind
OpenAI (bisheriger Standard) und ein lokal betriebener Ollama-Dienst wählbar.
Ollama benötigt ein bereits installiertes Modell, einen gestarteten Dienst
mit deaktivierten Cloud-Funktionen und keinen API-Key. RPTextStudio sendet
ausschließlich an `127.0.0.1` (Standardport 11434), ohne Proxy, Weiterleitung
oder automatischen Cloud-Fallback. Dieselbe Anfragevorschau, Antwortvalidierung
und Freigabe bleiben verbindlich; auch Einzelanfragen können abgebrochen werden.
[Einrichtung und Grenzen](HANDBUCH.md#ai-character-workshop--ki-anbieter-phase-4c).

## Historisch: RPTextStudio 2.5.1: WoW-Prozessprüfung

Der WoW-Lua-Sprachserver (`wowlua_ls.exe`) darf bei der Bearbeitung persönlicher
RP-Texte weiterlaufen. Tatsächliche und unbekannte WoW-Clientvarianten bleiben
gesperrt; die Warnung zeigt die erkannten Prozessnamen und PIDs an.

## Historisch: RPTextStudio 2.5.0 (Quellstand): Persönliche Textpriorität

Unter **AddOn-Verwaltung → Persönliche RP-Texte… → Priorität ändern…** kann die
Priorität persönlicher Textpools je Charakter und AddOn auf 0 bis 100 % eingestellt
werden. 0 bedeutet ausschließlich Standard, 100 bedeutet persönlichen Vorrang
(bisheriges Verhalten). Zwischenwerte wählen gewichtete Quellen mit Rückfall.
Eine lokal erkannte kompatible TOC-Version ist Voraussetzung; Speichern erfolgt
über Diff-Vorschau, WoW-Prozessprüfung und Sicherung. Transfer und Wiederherstellung
von Textsammlungen verändern diese Einstellung nicht. Siehe [Handbuch](HANDBUCH.md#persönliche-textpriorität-ab-250).

## Historisch: RPTextStudio 2.4.0 (Quellstand): Persönliches Ambient und MusicRP

Unter **AddOn-Verwaltung → Persönliche RP-Texte…** lassen sich die Textpools
der neun Klassen-AddOns nach RP-Texte, Ambient und MusicRP filtern. Beim Anlegen
werden die zum AddOn passenden Ambient-Kategorien bzw. MusicRP-Schlüssel
aus der lokal gelesenen SpellRegistry angeboten. MusicRP nimmt auch einen
manuell angegebenen Zauberschlüssel an und ergänzt bei Bedarf das Präfix
`MUSIC_`. Ältere individuelle Schlüssel bleiben sichtbar und bearbeitbar.

Dabei bleiben dieselben persönlichen SavedVariables, Sprachen und
Sicherungs-/Vorschauverfahren erhalten. Voraussetzung für die automatische
Sonderauswahl sind die aktualisierten Klassen-AddOns aus der
[geprüften Runtime-Baseline](docs/personal-runtime-compatibility.md).
Die tatsächlichen Klassen-Runtimes werden in einem separaten CI-Workflow
gegen die Editor-Regeln getestet. RPChatMod
verwendet weiterhin nur die normale persönliche Textverwaltung. Die
Zauberregistrierung ist ein Vorschlag, kein Nachweis der Erreichbarkeit im
laufenden Client; dessen tatsächlicher Praxistest steht aus.
Siehe [Handbuch](HANDBUCH.md#persönliches-ambient-und-musicrp-ab-240).

## Historisch: RPTextStudio 2.3.0 (Quellstand): Persönliche Sammlungen übertragen

Unter **AddOn-Verwaltung → Persönliche RP-Texte…** lassen sich alle lokalisierten
persönlichen Pools des gewählten AddOns als versionierte JSON-Sammlung exportieren
und beim ausgewählten Charakter desselben AddOns importieren. Das Format enthält
keine Account-, Realm-, Charakter- oder Pfadmetadaten. Standardmäßig werden nur
fehlende Pools ergänzt; optional können passende vorhandene Pools ersetzt
werden. Nicht enthaltene Pools bleiben beim Import unverändert.

Die geführte Wiederherstellung aus einer RPTextStudio-Sicherungsdatei desselben
Charakters/AddOns betrifft ausschließlich `personalTextsByLocale`; neuere
sonstige SavedVariables und sprachunabhängige Alttexte bleiben erhalten.
Import und Wiederherstellung nutzen die bestehende Vorschau, WoW-Prozessprüfung,
Sicherung und atomare Einzeldatei-Transaktion. Siehe
[Handbuch](HANDBUCH.md#persönliche-rp-sammlungen-ab-230).
Der Praxistest im tatsächlichen Spielclient bleibt erforderlich.

## Historisch: RPTextStudio 2.2.0 (Quellstand): Persönliche RP-Texte bearbeiten

Unter **AddOn-Verwaltung → Persönliche RP-Texte…** lassen sich persönliche
Sprachpools des gewählten Charakters in deDE, enUS und frFR anlegen, bearbeiten
und löschen. Die Auswahl unterscheidet weiterhin Client, Account, Realm,
Charakter, AddOn, Textschlüssel und Kontext. Vorhandene Schlüssel und die
unterstützte lokale SpellRegistry liefern Vorschläge; eigene Schlüssel werden
syntaktisch geprüft, ohne ihre Verfügbarkeit im Spiel zu garantieren.

Vor dem Speichern alle WoW-Clients vollständig schließen. Windows-Prozessprüfung,
exakte Diff-Vorschau, Prüfung der unveränderten SavedVariables, eine eindeutige
Sicherung und atomarer Dateiaustausch sind verpflichtend. Bearbeitet wird nur
eine vorhandene charaktergebundene Datei; der sprachunabhängige Altbestand bleibt
schreibgeschützt. Unbekannte oder nichtliterale Poolformen werden nicht
überschrieben. Keine Lua-Ausführung, Migration, Änderung anderer Charaktere oder
automatische Chat-Ausgabe. Siehe [Handbuch](HANDBUCH.md#persönliche-rp-texte-bearbeiten-ab-220).

Import/Export und geführte Wiederherstellung folgen separat; Client-Praxistest
steht noch aus.

## Historisch: RPTextStudio 2.1.0 (Quellstand): Persönliche RP-Texte pro Charakter

Im Anwender-Modus unter **AddOn-Verwaltung → Persönliche RP-Texte…** lassen
sich die Charaktere des ausgewählten WoW-Clients nach Account, Realm und Name
unterscheiden. Die Ansicht zeigt die gespeicherten persönlichen Textpools von
RPChatMod und allen neun Klassen-AddOns getrennt nach AddOn, Textschlüssel,
Sprache (deDE/enUS/frFR bzw. sprachunabhängig) und Kontext (direkt, ziel, gruppe).
Text- und Schlüsselsuche sowie eine Vorschau der gespeicherten Zeilen sind
enthalten. Nach Logout oder /reload im Spiel kann der Stand neu eingelesen werden.

**Schreibgeschützter erster Schritt:** Lua wird nicht ausgeführt. Nur unterstützte
literale SavedVariables-Dateien des gewählten Charakters werden gelesen.
Es werden weder Dateien verändert noch RP-Texte in den Spielchat gesendet.
Unbekannte oder nicht eindeutig auswertbare Formate werden gemeldet.
Bearbeitung, Import/Export und Sicherungsstrategie folgen separat.
Siehe [Handbuch](HANDBUCH.md#persönliche-rp-texte-ab-210).

## Historisch: RPTextStudio 2.0.0 (Quellstand): Gemeinsame [AddOn-Updates](HANDBUCH.md#gemeinsame-updates-ab-200)

Neue gemeinsame Update-Vorschau im Anwender-Modus: verfügbare Updates nach dem GitHub-Versionsvergleich mit einem Klick markieren; alle ausgewählten installierten AddOns im Hintergrund herunterladen und prüfen. Eine Übersicht zeigt lokale und GitHub-Version, neue und nachweislich unveränderte Originaldateien sowie das Ergebnis pro AddOn. Erst nach gemeinsamer Bestätigung werden konfliktfreie Pakete installiert. AddOns mit geschützten Dateien, geänderter/nicht verifizierter und zu ersetzender TOC, älterer GitHub-Version oder nicht vergleichbaren Versionen werden übersprungen; individuelle Prüfung und Erstinstallation bleiben separat verfügbar. Alle freigegebenen Pläne werden vor Installation erneut geprüft; bei Teilfehlern werden bereits abgeschlossene Updates nach Möglichkeit über ihre Sicherungen zurückgenommen. Unvollständige Wiederherstellung wird ausdrücklich gemeldet. Fortschritt und Sicherungspfade werden angezeigt; Versionsanzeigen werden beim Kanalwechsel zurückgesetzt. Keine Änderungen an SavedVariables oder Entwicklerquellen. WoW vor Installation schließen. Windows-Installer erhält Version 2.0.0 und Commit-ID; Live-Abnahme weiterhin erforderlich.

## Historisch: RPTextStudio 1.9.0 (Quellstand): MusicRP-Verwaltung

Neue **Projekt → MusicRP-Verwaltung…** im Entwicklereditor: neun Klassen, DE/EN/FR, Grundpools, table.insert-Ergänzungen, Hexer-Bonusmotive und separate nichtmusikalische CreativeVoices. Filter nach AddOn, Sprache, Quellart, Künstler und Freitext (Titel, Schlüssel, Motiv oder Text); Metadaten, Quellzeile, /say-/me-Vorschau, sichtbare Sprachanzahlen und CSV-Export mit Formelpräfix-Neutralisierung. Einzelne vorhandene RP-Textliterale können nach ausdrücklicher Bestätigung direkt geändert werden; exakte Quelldatei-Prüfung, eindeutige Sicherungskopie, atomarer Austausch und Wiederprüfung der Struktur. Platzhalter und Emote-Kennzeichnung bleiben unverändert. Metadaten sind schreibgeschützt. Unbekannte Datenstrukturen sperren die Datei für Änderungen. Keine automatische Übersetzung, kein Erstellen/Löschen von Motiven, keine Lua-Ausführung und keine Live- oder SavedVariables-Änderungen. Nutzer-Installer unverändert.

Reproduzierbarer Quellstand: 13 Dateien, 771 sichtbare Varianten (399 Grundpool, 108 Ergänzungen, 132 Hexer-Bonus, 132 CreativeVoices), je 257 in DE/EN/FR, 16 Künstler und 35 verschiedene Künstler-/Titel-Kombinationen. Zwölf Bonustexte besitzen keine eigene Motivmetadaten-Zuordnung und werden nicht einer fremden Referenz zugeschrieben.

## Historisch: RPTextStudio 1.8.0 (Quellstand): Sprachparität und Textqualität

Neue schreibgeschützte **Projekt → Textqualität / Sprachparität…** für alle geladenen AddOns (inklusive RPChatMod, Rassen-, Ambient- und Erweiterungsquellen). Struktureller DE/EN/FR-Vergleich anhand von Dateiname und Literal-Quellpfad: nicht sichtbare Sprachpools, unterschiedliche Textanzahlen und nicht geladene Sprachen separat. Dubletten im selben Pool, Wiederverwendung über erkannte RP-Schlüssel, sonstige Poolpfade und AddOns getrennt gruppiert; Unicode-NFC und Leerraum normalisiert, Großschreibung, Satzzeichen, Platzhalter und Emote-Sterne unverändert. Filter nach AddOn/Sprache/Befund/Text, Original-Fundstellen samt Textnummer im Pool, direktes Öffnen im Editor und CSV-Export (Formelpräfixe aus untrusted Texten werden neutralisiert). Ungespeicherte Änderungen werden im Snapshot berücksichtigt. Keine automatische Löschung, Übersetzung oder Lua-Ausführung. Strukturelle Befunde sind Prüfhinweise, keine nachgewiesenen Übersetzungsfehler; Gruppen dürfen sich überschneiden. CI testet alle zehn gepinnten AddOn-Quellen.

Erste reproduzierbare Messung: 11.304 Literalpools / 35.203 Einträge (neun Klassen plus RPChatMod), 74 nicht sichtbare Sprachpool-Gruppen, 565 Anzahlunterschiede, eine Dublettengruppe im selben Pool (JaegerRP enUS Ambient/CAMP), 33 Wiederverwendungen über erkannte RP-Schlüssel, 1.370 sonstige Poolpfad-Gruppen, acht AddOn-übergreifende Gruppen. Die 12 Sprachpool-Gruppen der Klassen allein verteilen sich auf JaegerRP (6), PaladinRP (5), HexerRP (1); 62 zusätzliche Gruppen entfallen auf RPChatMod. Die Zahlen sind keine automatische Fehler- oder Löschliste.

## Historisch: RPTextStudio 1.7.0 (Quellstand): Integrierte Textinventur

Neue schreibgeschützte **Projekt → Textinventur…** für alle neun Klassen-AddOns. Übersicht der geladenen Literal-Pools und Einträge je Sprache, Schlüsselklassifizierung und Registry-IDs, sichtbare Textsprachen, nicht geladene bzw. nicht sichtbare Sprachen, Filter nach Klasse/Schlüssel/Kategorie/ID/Registry sowie CSV-Export der gefilterten Schlüssel. Ungespeicherte Textänderungen sind enthalten, ohne Quelldateien zu verändern. Quelltextassoziationen zählen Original-Listen (inklusive Erweiterungen) und keine Lua-Laufzeitpools; fehlende Sichtbarkeit ist ein Prüfhinweis, kein Live-Befund. Die separate Lua-Inventur in RPAddOns bleibt für Laufzeitdaten zuständig. `RECKLESS_SWINGS` (1329555) ist als aktives Talent klassifiziert; RPChatMod 0.7.4, KriegerRP 0.2.1, Registry-Fixture 1.517 IDs / 460 Klassenfamilien. Alle neun gepinnten Klassen in DE/EN/FR als CI-Fixture; keine Chat-, Installations- oder Makroautomatik geändert.

## Historisch: RPTextStudio 1.6.1 (Quellstand): Magier-Zauberaudit

Ergebnis des Magier-Zauberaudits: `DETECT_MAGIC` und `FROST_BLAST` sind historisch/entfernt; `FELFIRE` und `PORTAL_DALARAN` haben keinen bestätigten Spieler-Lernweg. Diese vier Textschlüssel bleiben sicht- und als „Nur RP kopieren“ verwendbar, /cast-Erstellung und -Export sind gesperrt. `PORTAL`, `TELEPORT` und `CREATE_MANA_GEM` sind Sammelpools; bereits vorhandene manuelle Zuordnungen bleiben kompatibel, konkrete Orts-/Edelsteinzauber sind vorzuziehen. `ARCANE_WRATH` ist ein aktives Talent, `COMPREHEND_SCROLL` eine aktive Hilfsfähigkeit. Kuh-Verwandlung ist im Datensatz, der Lernweg aber noch nicht live bestätigt. Schwein und Schildkröte werden getrennt über die lokale Registry erkannt. Keine automatische Migration von gespeicherten Zuordnungen. CI-Fixtures: RPChatMod 0.7.3 (1.516 IDs) und MagierRP 0.2.1 (61 registrierte Familien mit DE/EN/FR-Basispools). Die Client-Zaubernamen und Ingame-Erlernbarkeit bleiben manuell zu prüfen.

## Historisch: RPTextStudio 1.6.0 (Quellstand): Schlüsselklassifizierung

Gemeinsame, klassenbezogene Schlüsselklassifizierung für Zauber-Manager und spätere Textinventur. Geprüfte Kategorien: registrierter Spielerzauber, aktives Talent, passiv, ausgelöster Effekt, Begleiterfähigkeit, Hilfsaktion, Kompatibilitätsalias, historischer/ungeprüfter Textpool und reine RP-Aktion. Die Oberfläche zeigt Kategorie und Begründung auch ohne lokale Registry. Bestehende Cast-Sperren bleiben aktiv; bestätigte Begleiter-/Erzählaktionen werden zusätzlich aus Cast-Makros ausgeschlossen, bleiben aber als Textschlüssel sichtbar. „Nur RP kopieren“ erzeugt ausschließlich den registrierten Slash-Befehl, ohne Zaubernamen und /cast. Historische und unbekannte manuelle Zuordnungen bleiben mit Prüfhinweis möglich. Bereits gespeicherte Zuordnungen werden nicht umgeschrieben oder gelöscht; blockierte Cast-Exporte melden einen Fehler. Keine neuen IDs, kein Lua-Ausführen, keine WoW-Änderungen. Registry-Fixierung der Editor-CI auf RPChatMod 0.7.2 (1.509 IDs). Windows-GUI und Ingame-Abnahme offen.

## Historisch: RPTextStudio 1.5.1 (Quellstand): Kompatible Paladin-Aliasse

Die im PaladinRP-Laufzeitcode definierten Altbefehle `HAMMER` (Hammer des Zorns, nicht Hammer der Gerechtigkeit) und `JUDGMENT` (Richturteil) werden bei vorhandenen, nichtleeren Basis-Textpools im manuellen Zauber-Manager erkannt. Registry-Filter bleiben kanonisch; Vorschau und Quellansicht verweisen auf den Originalschlüssel. Gespeicherte Altmakros werden unverändert exportiert. Keine neuen IDs, keine doppelten Textpools, keine Änderungen am WoW-Client.

## Historisch: RPTextStudio 1.5.0 (Quellstand): Fachliche Textquellen

Geprüfte Quellpfad-Zuordnungen verbinden Basis- und ausgewählte Erweiterungspools mit RP-Schlüsseln. Suche und Baum zeigen den zugeordneten Schlüssel, der Zauber-Manager zeigt Anzahl und detaillierte Quellpfade. Der vorhandene literale Paladin-Alias Seals.SEAL_OF_WISDOM = Seals.WISDOM wird an der Original-Liste erkannt, getrennt von Blessings.WISDOM. Keine zweite editierbare Alias-Kopie. Druiden-Gestaltentabellen forms werden zusätzlich erkannt. Unbekannte Zuordnungen bleiben reine Quellpools; keine Ausführung von Lua, keine automatische Makrofreigabe durch Erweiterungstexte, keine Änderung an gespeicherten Zuordnungen. Die Zuordnung ist eine konservative Quelltext-Interpretation und kein vollständiges Laufzeitmodell. Windows-GUI und Ingame-Abnahme offen.

## Historisch: RPTextStudio 1.4.0 (Quellstand): Erweiterungstexte

Erweiterungstexte werden als getrennte, bearbeitbare Quellpools angezeigt. Unterstützt sind ausgewählte lokale literale Datentabellen (u. a. individual, remaining, racialHunts, voices, ambientVoices) und eigenständige add/append/extend-Aufrufe mit deklariertem root/locale-Alias. Expansion.lua ist nicht mehr pauschal ausgeschlossen. Filter „Erweiterungen (Quelltext)“; Datei und Quellpfad bleiben sichtbar. Kein Lua wird ausgeführt. Mehrdeutige wiederholte Quellpfade, gemischte Ausdrücke und nicht unterstützte Formen bleiben unberührt. Es gibt keine automatische Zusammenführung mit Basispools, keine vollständige Laufzeitinventur und keine Änderung der Makro-Registry. Sprachvergleich arbeitet mit gleichen Quellpfaden; Übersetzungen sind weiterhin manuell zuzuordnen. Bestehende Sicherungs- und Änderungsprüfungen gelten. Windows-GUI und Ingame-Abnahme offen.

## Historisch: RPTextStudio 1.3.0 (Quellstand): Registry-gestützter Zauber-Manager

Im Entwicklermodus lädt der Zauber-Manager die lokale `RPChatMod/core/SpellRegistry.lua` lesend, ohne Lua auszuführen. Klassenfilter, Rang-/Varianten-IDs und vorhandene Editor-Textsprachen werden angezeigt; fehlende Editor-Pools stehen im Tooltip. Optional nur registrierte Cast-Schlüssel anzeigen. Bestehende manuelle Zuordnungen bleiben erhalten, auch bei fehlender oder fehlerhafter Registry. Die vorhandenen konservativen Cast-Sperren gelten weiterhin. Client-Zaubernamen müssen weiterhin manuell eingegeben werden; IDs sind Referenzmetadaten und werden nicht als /cast-Namen eingesetzt. Klassensammlung kopieren exportiert gespeicherte Zuordnungen als getrennte, einzeln zu übernehmende Makroblöcke. Kein automatischer Cast, keine WoW-Dateiänderung, kein Download. Nicht alle Laufzeit-Aliasse oder dynamischen Pools sind im Editor sichtbar. Keine automatische vollständige Zaubernamendatenbank. Windows-GUI und Ingame-Abnahme offen.

## Historisch: RPTextStudio 1.2.0 (Quellstand): alle neun Klassen

SchurkenRP und SchamanenRP sind im vertrauenswürdigen AddOn-Katalog enthalten. Die Anwenderverwaltung, Neuinstallation, Versionsprüfung und geschützte Aktualisierung verwenden damit elf AddOns (neun Klassen, RPChatMod und RPControlCenter). Die Downloadquelle ist jeweils das gleichnamige Repository von Deathby-Snusnu. Development bleibt der vorausgewählte Kanal; Stable erfordert ein veröffentlichtes Release.

Im Entwicklermodus den gemeinsamen übergeordneten Ordner mit den lokalen AddOn-Repositories oder den RPAddOns-Sammlungsordner öffnen. Die vorhandene dynamische Erkennung lädt die deDE/enUS/frFR-Textpools und registrierten Slash-Befehle `/srp` und `/shrp`. Beispielmakros:

```text
#showtooltip Finsterer Stoß
/cast Finsterer Stoß
/srp sinister_strike
```

```text
#showtooltip Blitzschlag
/cast Blitzschlag
/shrp lightning_bolt
```

Makros verwenden den tatsächlichen Zaubernamen des Clients. Passive, handwerkliche oder noch nicht eindeutig als Cast bestätigte Schlüssel (u. a. SAFE_FALL, Gifte, PICK_LOCK, REINCARNATION, TOTEMIC_CALL) bleiben im Texteditor erhalten, werden aber für Cast-Makros abgelehnt. Keine automatische Zaubererkennung, kein automatischer Import der SpellRegistry-IDs; der separate Ausbau des Makrogenerators bleibt offen. Kompatibilität außerhalb oder innerhalb von Forever wird durch den Katalog nicht behauptet. Bestandschutz, Backup, Rollback und vollständige TOC-Prüfung bleiben unverändert.

Der Windows-Build erzeugt ein neues Test-Setup mit Version 1.2.0 und tatsächlicher Commit-ID. Alte Build-Artefakte und ihre Metadaten werden nicht umetikettiert. Windows-GUI und Ingame-Abnahme stehen separat aus.

## RPTextStudio 1.1.0 (Quellstand): konsistente AddOn-Updates

Der Entwicklungsstand ist in der Anwenderverwaltung und Versionsprüfung vorausgewählt, da die neun AddOn-Repositories keine stabilen Releases veröffentlichen. Stable bleibt explizit auswählbar; kein stiller Kanalwechsel.

Ein Update wird vollständig abgebrochen, wenn erforderliche Dateien nicht freigegeben sind. Die TOC kann nicht mehr unabhängig von veralteten erforderlichen Lua-Dateien installiert werden. Eine lokale SHA-256-Referenz aus der letzten erfolgreichen Installation erkennt nachweislich unveränderte Originaldateien; sie werden nach der abschließenden Installationsbestätigung automatisch aktualisiert. Alte Installationen ohne Referenz und lokal abweichende Dateien erfordern eine bewusste Freigabe. Eigene Textänderungen müssen vorab zusammengeführt oder zur gesicherten Ersetzung freigegeben werden. Keine automatische Textzusammenführung. SavedVariables unter WTF bleiben unberührt. Updates auch bei gleicher Versionsnummer reparieren Mischstände.

Die lokale Integritätsanzeige prüft fehlende TOC-Dateien und Abweichungen zur gespeicherten Referenz, nicht den aktuellen GitHub-Inhalt. Vollständiges Backup und Rollback einschließlich Referenzdatei bleiben erhalten. Der Workflow `Windows installer build` erzeugt ein versions- und commit-identifiziertes Test-Setup mit SHA-256-Prüfsumme als Actions-Artefakt. Die praktische Windows-GUI-Abnahme und ein veröffentlichtes Release bleiben separat.

## MusicRP und Versionsupdates (0.1.3)

Die AddOns `MagierRP` und `KriegerRP` führen ihre aktuelle Version in der jeweiligen `.toc`-Datei. RPTextStudio vergleicht numerische Versionen (z. B. `0.1.2` und `0.1.3`) und prüft beim GitHub-Staging **alle** referenzierten Runtime-Dateien. Die beiden neuen Dateien `music/CreativeVoices.lua` und `music/MusicRP.lua` werden als reguläre Lua-Runtimedateien inklusive Unterordner übernommen. Ein fehlender Dateipfad in der TOC führt vor der Installation zum Abbruch.

Im **Development-Kanal** ist eine neue TOC-Version nach Merge in den GitHub-Hauptbranch sichtbar. Im **Stable-Kanal** muss zusätzlich ein Release mit numerischem Tag (z. B. `v0.1.3`) und passender TOC-Version veröffentlicht sein. Ein Merge erzeugt keinen GitHub-Release. Installation und Updates erfolgen weiterhin ausschließlich mit Vorschau und Sicherung.

## RP Text Studio – Grundlagen und Projektstruktur

![RP Text Studio – Texte gestalten. Welten erzählen.](assets/rp_text_studio_logo.svg)

Python-/PySide6-Desktopeditor für statische RP-Textpools, unter anderem von
**RPChatMod, HexerRP, PaladinRP, JaegerRP, DruidenRP, MagierRP, KriegerRP, PriesterRP, SchurkenRP und SchamanenRP**.
RPControlCenter enthält keine entsprechenden Textpools.

## Dokumentation

[Sammlungsübersicht](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/README.md) · [Bedienungsanleitung](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/docs/RPTextStudio/HANDBUCH.md) ·
[Changelog](CHANGELOG.md) · [Verpackung](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/docs/VERPACKUNG.md)

Weitere Anleitungen: [Anwender-Modus](ANWENDER-ADDON-MODUS.md),
[Erstinstallation](FIRST-INSTALL-RP-ADDONS.md),
[sichere Updates](SAFE-GITHUB-INSTALL.md), [GitHub-Staging](GITHUB-STAGING.md),
[Client-Profile](WOW-CLIENT-PROFILE.md), [Text-Merge-Vorschau](RP-TEXT-MERGE.md)
und [Windows-Installer](WINDOWS-INSTALLER.md).

Der Editor liegt unter `apps\RPTextStudio`, die elf Ingame-AddOns
(einschließlich RPControlCenter) unter `addons`.
Beim Öffnen sind sowohl der Projektstamm als auch dessen `addons`-Ordner
möglich. Entpackte Installations-ZIPs mit direkten AddOn-Unterordnern bleiben
unterstützt. Die drei Text-, Zauber- und Profilregister werden im jeweiligen
Projekt unter `data` gespeichert. Ihre älteren Fassungen direkt im
Projektstamm werden weiterhin gelesen, solange keine neuere Fassung in
`data` existiert; beim Speichern entsteht die kanonische Datei in `data`,
ohne das Original zu entfernen. Das optionale AddOn-Register `addons.json`
liegt dagegen im Projektstamm und ist vom mitgelieferten Katalog getrennt.
Vorhandene EXEs wurden beim Umzug erhalten, aber nicht neu gebaut.
Für den aktuellen Quellstand Python direkt verwenden oder die EXE neu bauen.
Die oben verlinkten gemeinsamen Handbücher liegen außerhalb des
Editor-Repositories und setzen den vollständigen Sammlungs-Checkout voraus;
sie stehen auch im
[Sammlungsrepository](https://github.com/Deathby-Snusnu/RPAddOns).
Ein einzelner Editor-Checkout benötigt für den EXE-Build ein `HANDBUCH.md`
neben dem Build-Skript oder das Handbuch an der gemeinsamen Projektposition.

## Windows-Setup

Ein Windows-Setup mit Startmenü, optionaler Desktopverknüpfung und
Deinstallation lässt sich mit `build_installer.bat` erzeugen. Dazu werden
Python, Git und Inno Setup 6 benötigt. Das Paket wird unter `installer-dist/`
abgelegt und installiert ausschließlich den Editor, keine WoW-AddOns.
Build-Voraussetzungen und manuelle Abnahmeschritte stehen in
[WINDOWS-INSTALLER.md](WINDOWS-INSTALLER.md). Ein aktueller Windows-Abnahmestand
oder eine Installer-Freigabe wird dadurch nicht belegt.

## Installation (Windows)

**Ohne Python auf dem Zielrechner:** Mit `build_exe.bat` lässt sich auf einem
Windows-Rechner mit Python eine einzelne `dist\RPTextStudio.exe` erstellen.
Sie enthält Python, Qt und das Handbuch und kann ohne die Python-Ordnerstruktur
weitergegeben werden. Die bearbeiteten AddOn-Dateien bleiben separat und
werden über **Projektordner öffnen** geladen.
Der Build benötigt außerdem Git und eine Arbeitskopie ohne Änderungen an
verfolgten Dateien. Build-Anleitung, Schreibrechte und Hinweise zur Weitergabe:
[Windows-EXE bauen](../../docs/RPTextStudio/HANDBUCH.md#windows-exe-bauen).
Im vollständigen Entwicklungsprojekt startet `Start.bat` immer den aktuellen
Python-Quellstand, damit eine alte EXE keine veralteten Pfade verwendet.
Außerhalb dieser Struktur bevorzugt der Starter eine vorhandene
`RPTextStudio.exe` im Editor-Ordner, danach `dist\RPTextStudio.exe`.

**Voraussetzungen:** Windows, Python und die Laufzeitabhängigkeit
`PySide6>=6.8,<7` aus [requirements.txt](requirements.txt). Der bisher
dokumentierte Python-Bereich ist 3.11–3.13; eine vollständig ausgeführte
Testmatrix für diese Versionen ist nicht nachgewiesen.

**Automatischer Python-Start:** [Start.bat](Start.bat) doppelklicken. Das Skript
verwendet im vollständigen Projekt die gemeinsame `.venv` im Projektstamm,
erstellt sie bei Bedarf und installiert `requirements.txt` nur bei fehlendem
PySide6. Außerhalb dieser Struktur wird eine lokale `.venv` verwendet.
Anschließend startet es `main.py`. [start_windows.bat](start_windows.bat)
ist ein Alias. Python muss über `py` oder `python` erreichbar sein.
`py -3` wählt die verfügbare Python-3-Installation, nicht ausdrücklich eine
Version aus dem oben genannten Bereich. Bei Fehlern bleibt das Fenster offen.

**Manuelle Einrichtung:** PowerShell im Projektstamm öffnen.
Beispiel mit installiertem Python 3.13:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps\RPTextStudio\requirements.txt
.\.venv\Scripts\python.exe apps\RPTextStudio\main.py .
```

Die Umgebung nur erstellen, wenn noch keine passende `.venv` existiert.
Bei bereits installierten Abhängigkeiten kann der letzte Befehl den Editor
ohne den pip-Schritt des Starters öffnen. Es wird keine Aktivierung der
Umgebung und keine Änderung der PowerShell-Ausführungsrichtlinie benötigt.
Die Versionskonstante in [app_build_info.py](app_build_info.py) ist die
maßgebliche Quellversion; Fenstertitel und Info-Dialog verwenden sie gemeinsam.
Eine deklarierte Quellversion ist keine Aussage über eine Veröffentlichung.
Die dokumentierte Historie steht im [Changelog](CHANGELOG.md).

## Einstieg

1. Über **Projektordner öffnen** die AddOn-Sammlung laden oder über **ZIP als Projekt entpacken** eine ZIP in einen leeren Arbeitsordner importieren.
2. AddOn und Navigationssprache auswählen, im Textpool-Baum einen Eintrag und danach eine Textzeile markieren.
3. Rechts den Text bearbeiten oder unten Deutsch, Englisch und Französisch parallel vergleichen/bearbeiten.
4. **Alles prüfen**, dann **Änderungen speichern**. Der Editor legt Sicherungen als `.bak` an.

**Hilfe:** Über das Menü **Hilfe > Bedienungsanleitung** oder **F1** wird das [Handbuch](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/docs/RPTextStudio/HANDBUCH.md) im Programm angezeigt. Beim EXE-Build wird es eingebettet. Kurze Hinweise erscheinen als Tooltips an den Bedienelementen.

## Übersetzungszuordnung

- Explizite Übersetzungsgruppen für unterschiedliche Zeilenpositionen in deDE/enUS/frFR.
- „Gespeicherte Verknüpfung anzeigen“ nutzt ausschließlich bestätigte Zuordnungen, keine automatischen Vermutungen.
- Textvarianten per Dropdown mit sofortiger Vorschau auswählen und dann „Diese Texte verknüpfen“ anklicken.
- Mit „Zuordnung lösen“ die Gruppe entfernen, ohne den RP-Text zu löschen.
- Zuordnungen werden getrennt in `data\.rptextstudio-translations.json` im Projekt gespeichert. Lua-Dateien bleiben kompatibel.
- Alte oder nicht mehr eindeutig auffindbare Referenzen gelten als nicht zugeordnet, statt falsche Übersetzungen anzuzeigen.

## Sprachvergleich

- Dreispaltige, bearbeitbare Ansicht für `deDE`, `enUS`, `frFR` zum ausgewählten Textpool.
- Varianten pro Sprache ausdrücklich über das Dropdown wählen; gleiche Zeilenindizes werden nicht automatisch verknüpft.
- Die Sprachsegmente der Lua-Schlüssel werden seit `0.1.10` beim Lesen und Speichern auf die jeweilige Sprache angepasst.
- Integrierte Hilfe (F1), Tooltips, erweitertes Handbuch.

## Textformat und Grenzen

- `*Handlung*` kennzeichnet `/me`; gewöhnlicher Text wird in der Vorschau als `/say` gezeigt. Im Spiel gilt der konfigurierte Sprachkanal.
- `%s` = aufgelöster Name, `%p` = Begleiter/Dämon in HexerRP. Die tatsächliche Ersetzung hängt vom AddOn ab.
- Nur wörtliche Stringlisten in `*/locales/{deDE,enUS,frFR}/*.lua` werden bearbeitet. `Expansion.lua`, Core/Config/TOC sowie dynamische Lua-Ausdrücke bleiben ausgenommen.
- Bei Änderungen einer Stringliste gehen Kommentare **innerhalb** der Liste möglicherweise verloren. Nicht bearbeitete Listen und übrige Dateibereiche werden beibehalten.
- **Alles prüfen** ersetzt keinen vollständigen Lua-Syntaxtest und keinen Spieltest.
- Windows-EXE über `build_exe.bat` selbst erstellbar. Optionale
  KI-Übersetzungsvorschläge erfordern eine ausdrückliche Prüfung und Freigabe;
  es gibt keine unbeaufsichtigte Stapelverarbeitung.

Detaillierte Arbeitsschritte, Einschränkungen und Fehlerbehebung stehen im [Handbuch](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/docs/RPTextStudio/HANDBUCH.md).

## Tests

Im Projektstamm mit der gemeinsamen Python-Umgebung ausführen.
`pytest` ist eine zusätzliche Testabhängigkeit und nicht in den
Laufzeitabhängigkeiten aus `requirements.txt` enthalten. Bei Bedarf einmalig
in der projektlokalen Umgebung installieren:

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
```

```powershell
.\.venv\Scripts\python.exe -m pytest apps\RPTextStudio\tests -v
```

Pytest führt auch die vorhandenen `unittest.TestCase`-Tests aus; die
Testimplementierung muss dafür nicht umgeschrieben werden. Die Tests decken
Parser/Speichern, Schlüsselverwaltung, Rassendateien, Sprachvergleich,
Übersetzungsgruppen und beide Manager ab. GUI-Interaktionen und das Verhalten
im WoW-Client sind zusätzlich manuell zu prüfen. Tests fehlen im Installations-ZIP.
Auf übersprungene Tests achten: Ein erfolgreicher pytest-Lauf bedeutet nicht,
dass jede GUI-/Sprachvergleichsprüfung tatsächlich ausgeführt wurde.

## Filter

Textart- und Rassenfilter trennen allgemeine Texte, Rassentexte und
Ambient-Pools. **Alle Textarten** zeigt auch andere Dateien, etwa
Paladin-Segen oder die sozialen RPChatMod-Kategorien. **Allgemein (Texts.lua)**
filtert dagegen ausschließlich auf Dateien dieses Namens.

## Schlüsselverwaltung

Über **Neuen Schlüssel anlegen** lassen sich neue Zauber-/Aktionsschlüssel in bestehenden Lua-Texttabellen erzeugen:

- **Rasse** in `Racial.lua`, beispielsweise `Gnome / CURSE_RECKLESSNESS`.
- **Klasse** in `Classes.lua`, beispielsweise `WARLOCK / HELLO` (falls das AddOn diese Datei hat).
- **Rasse + Klasse** in `RaceClass.lua`, beispielsweise `Dwarf / PALADIN / HELLO` (falls vorhanden).
- **Allgemein** in `Texts.lua` (falls vorhanden).

Der Editor erstellt die Schlüssel in allen vorhandenen Sprachdateien dieser Art und prüft die Änderungen vorab an temporären Kopien. Bestehende Dateien werden vor jeder Änderung gesichert. Je nach vorhandenem Schema schreibt er entweder direkte Textlisten oder `ziel`/`gruppe`-Listen. Neu erzeugte Texte heißen zunächst `Neuer RP-Text` und sind vor Verwendung anzupassen.
Die Strukturerstellung schreibt bereits beim Bestätigen des Dialogs in die
Lua-Dateien. Anschließende Textbearbeitungen werden erst mit
**Änderungen speichern** geschrieben.

**Wichtig:** Das Anlegen eines Schlüssels erzeugt **keine neue Zaubererkennung**.
Die Klassen-AddOns werden manuell per Slash-Befehl oder `TryText` aufgerufen.
Ob ein neuer Schlüssel nutzbar ist, hängt zusätzlich von der vorhandenen
Poolauswahl ab. Rassen- und Klassen-IDs müssen zu den vom AddOn erwarteten IDs
passen. Der Editor ändert weder Core-Handler noch TOCs und erzeugt keine
fehlenden Sprachdateien.

## Zauber-Manager

Über **Zauber-Manager** lassen sich vorhandene RP-Schlüssel für die AddOns
HexerRP, PaladinRP, JaegerRP und DruidenRP mit einem WoW-Zaubernamen
verknüpfen. Angeboten werden aus geladenen `Texts.lua`, `Racial.lua`,
`Classes.lua` und `RaceClass.lua` ermittelte Schlüssel. Für PaladinRP werden
zusätzlich unterstützte Pools aus `Abilities.lua`, `Blessings.lua`,
`GreaterBlessings.lua`, `Auras.lua` und `Seals.lua` berücksichtigt.
Ambient-Pools und MagierRP sind nicht Bestandteil dieses Makro-Managers;
die Vorschläge sind keine vollständige Laufzeit-Schlüsselliste.

Bei PaladinRP liegen große Segen in `GreaterBlessings.lua` beispielsweise
unter `MIGHT`. Der Manager bietet dafür den Laufzeitschlüssel `GREATER_MIGHT`
an und erzeugt `/prp greater_might`. Die verfügbaren Aufrufe mit
`/prp list` überprüfen.

1. Projektordner mit AddOns öffnen.
2. **Zauber-Manager** anklicken und AddOn auswählen.
3. Den **exakten Zaubernamen in der Sprache des Spielclients** eingeben.
4. Den RP-Schlüssel wählen und **Zuordnung hinzufügen** klicken.
5. Das erzeugte Makro mit **Makro kopieren** in die Zwischenablage übernehmen
   und im Spiel im Makrofenster einfügen.
6. Über **Zuordnungen speichern** die Liste projektlokal ablegen.

**Wichtig:** Dies ist ein Makro-Assistent, **keine automatische Spell-ID-Erkennung**.
Die Speicherung in `.rptextstudio-spells.json` hat keinerlei Wirkung im Spiel, solange
nicht das entsprechende Makro benutzt wird. Die Core-Dateien der AddOns werden nicht
verändert. Ein Makro löst `/cast` und dann den RP-Slash-Befehl aus; die RP-Ausgabe
belegt **keinen erfolgreichen Zaubertreffer**. Chatbeschränkungen, Cooldowns und
Würfelchance gelten weiter. Bei veränderten Textschlüsseln die Zuordnung erneut prüfen.
Vor einem Überschreiben der Zuordnungsdatei entsteht `.bak`.

## Rassen- und Klassen-Manager

Über **Rassen-/Klassen-Manager** neue redaktionelle Profile mit Anzeigenamen, interner ID und RP-Sprachstil anlegen. Beispiel: `Nachtelf` / `NightElf` / `Naturverbunden, geheimnisvoll, traditionsbewusst`. Das neue Projektregister `.rptextstudio-races-classes.json` hält diese Metadaten unabhängig von den WoW-Dateien. Optional wird in vorhandenen `Racial.lua` oder `Classes.lua` des gewählten AddOns in allen verfügbaren Sprachen ein neuer Textzweig mit `RP_GREETING` erstellt. Eingaben werden validiert; vor Lua-Änderungen erfolgen Testläufe auf temporären Kopien und Backups.

**Kein Runtime-Patch:** Das Programm macht keine Rassen/Klassen spielbar und passt die Rassen-/Klassen-Erkennung im AddOn nicht automatisch an. ID-Schreibweise und Core-Handler müssen gesondert geprüft werden. Details siehe [Handbuch](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/docs/RPTextStudio/HANDBUCH.md).

## Projektdateien und Sicherungen

| Datei | Inhalt | Wirkung im Spiel |
| --- | --- | --- |
| `data\.rptextstudio-translations.json` | Explizite Übersetzungsgruppen | Keine |
| `data\.rptextstudio-spells.json` | Zauber-/Schlüsselzuordnungen für Makros | Erst durch Nutzung des erzeugten Makros |
| `data\.rptextstudio-races-classes.json` | Redaktionelle Rassen-/Klassenprofile | Keine; optionale Lua-Zweige sind separat |
| `addons.json` im Projektstamm | Optionale lokale AddOn- und Repository-Zuordnungen | Keine |

Bei Auswahl von `addons` im vollständigen Quellprojekt wird der übergeordnete
Projektstamm verwendet. Installationspakete lassen diese Register aus; bei
einem Projektumzug den gesamten `data`-Ordner und gegebenenfalls die
`addons.json` mitnehmen. Lua-Sicherungen liegen neben der jeweiligen Datei
und tragen einen Zeitstempel vor `.bak`. Beim Überschreiben des Übersetzungs-
oder Zauberregisters entsteht eine JSON-Sicherung mit zusätzlichem `.bak`.
Das Rassen-/Klassenregister und `addons.json` erhalten beim Speichern keine
solche automatische Sicherung; vor Änderungen bei Bedarf selbst sichern.
Zusammenhängende Änderungen über mehrere Dateien sind nicht atomar.

## Module

| Modul | Zuständigkeit |
| --- | --- |
| [main.py](main.py) | Editoroberfläche, Projekt-/ZIP-Öffnen, Filter, Sprachvergleich, Menüs und Arbeitsassistent |
| [project_paths.py](project_paths.py) | Projekt-/AddOn-Wurzeln, Metadaten- und Handbuchpfade |
| [lua_text.py](lua_text.py) | Statischer Lua-Listenparser, Validierung, gezieltes Schreiben und Sicherungen |
| `key_creation.py`, `key_deletion.py` | Neue Schlüssel anlegen bzw. ausgewählte Textschlüssel sicher entfernen |
| [translation_links.py](translation_links.py) | Sprachübergreifende Poolkennungen, Textreferenzen und JSON-Speicherung |
| [spell_manager.py](spell_manager.py) | Schlüsselvorschläge, Makroerzeugung und Zuordnungsregister |
| [race_class_manager.py](race_class_manager.py) | Profilregister und optionale Lua-Textzweige |
| `addon_manager.py`, `user_addon_manager.py` | AddOn-Erkennung, Vorschau und sichere Installations-/Updateoperationen |
| `github_updates.py`, `github_staging.py`, `safe_github_install.py` | Versionsprüfung, validiertes Paket-Staging und bestätigte Installation |
| `wow_detection.py`, `wow_client_profiles.py` | WoW-Installationen erkennen und Interface-Profile verwalten |
| `addon_registry.py` | Vorhandene AddOn-Projekte erkennen und lokal registrieren |
| `ai_translation.py`, `workspace_wizard.py`, `workflow_wizard.py` | Geprüfte Übersetzungsvorschläge und geführte Arbeitsabläufe |

## Lizenz

Der Editor steht laut [LICENSE](LICENSE) unter **MPL-2.0**.
Die Lizenz der bearbeiteten RP-Texte wird dadurch nicht geändert; für die
AddOn-Textdaten gelten die jeweiligen Lizenz- und SPDX-Hinweise.

## Ambient-Texte (Version 0.1.11)

Neu: `Ambient.lua` und `AmbientRacial.lua` in JaegerRP, PaladinRP und DruidenRP. Die Textverwaltung erkennt die Tabellen als Textpools. Waehle die Textart und bei rassenspezifischen Kategorien die Rasse. Alle Textaenderungen muessen wie bisher gespeichert werden. `*Handlungen*` werden zu `/me`.

### Falsch angelegte Schlüssel entfernen (0.1.12)

Gewünschten Textpool auswählen und **Schlüssel löschen** anklicken. Vor dem Löschen wird die Liste der betroffenen Sprachdateien gezeigt und eine Bestätigung verlangt. Es werden nur die Texte des gewählten Schlüssels (inklusive `ziel`/`gruppe`), nicht der übergeordnete Rassen-/Klassenzweig gelöscht. Alle geänderten Lua-Dateien erhalten ein `.bak`-Backup. Makro- und Übersetzungsmetadaten bei Bedarf separat prüfen. Siehe [Handbuch](https://github.com/Deathby-Snusnu/RPAddOns/blob/main/docs/RPTextStudio/HANDBUCH.md).

## KI-Übersetzung mit OpenAI

Im Sprachvergleich einen **deutschen** Text auswählen und **KI-Übersetzung …** anklicken. In dem Dialog den zentral hinterlegten OpenAI API-Key verwenden, einen eigenen eingeben oder `OPENAI_API_KEY` als Umgebungsvariable setzen; Modell und RP-Stil können angepasst werden. Erst **Vorschläge erzeugen** sendet Originaltext, AddOn, Rasse und Stil über die OpenAI Responses API an den Dienst (API-Nutzung kann Kosten verursachen).

Die Vorschläge für `enUS` und `frFR` werden zunächst nur angezeigt. Sie können korrigiert und **einzeln freigegeben** werden. Der Editor prüft dabei `%s`, `%p`, `%%`, `*...*` und Zeilenumbrüche. Erst nach Freigabe werden Varianten in die vorhandenen Sprachpools übernommen und dem deutschen Text zugeordnet. Bestehende Sprachvarianten werden **nicht überschrieben**. Abschließend **Änderungen speichern** wählen, um Lua-Änderungen und Übersetzungsverknüpfungen mit Backups zu sichern.

**Sicherheit und Grenzen:** API-Schlüssel werden nicht in Projektdateien gespeichert. Es gibt keine automatische Stapelverarbeitung. Zielsprach-Textpools müssen schon existieren. Ein vorhandener Übersetzungslink wird nicht automatisch geändert. Die automatisierten API-Tests nutzen Mocks; eine aktuelle Abnahme mit echtem Online-Dienst und Windows-GUI ist hier nicht belegt.

## Klassische Menüführung (0.1.13)

Die Anwendung nutzt die Menüleiste **Datei, Bearbeiten, Projekt, AddOns,
Übersetzungen, Ansicht, Hilfe** und eine kompakte Standardsymbolleiste.
Die wichtigsten Kürzel: **Strg+O** Projekt öffnen, **Strg+S** speichern,
**Strg+N** Text hinzufügen, **Strg+D** duplizieren, **Strg+F** Suche
fokussieren, **F7** Projekt prüfen, **F1** Handbuch und **F2**
Arbeitsassistent.

Unten zeigt die dauerhafte Statusleiste Projekt, Navigationssprache, ausgewählte Textzeile und ungespeicherte Textpool-/Verknüpfungsänderungen. Die bisherigen Texteditoren, Sprachvergleiche und Prüfungen bleiben erhalten.

## Geführter Workflow-Assistent (0.1.14)

Über **Hilfe → Einfacher Assistent…** startet der frühere dreistufige
Navigationsassistent. Er bietet **Text bearbeiten**, **Zauber ergänzen**,
**KI-Übersetzung** und **Projekt prüfen**. Der Dialog beschreibt die
Voraussetzungen und öffnet nach **Fertigstellen** das jeweilige Werkzeug.
Er schreibt keine Dateien und sendet keine API-Anfragen selbstständig.
**F2** öffnet stattdessen den nachfolgend beschriebenen Arbeitsassistenten.

Der Assistent in 0.1.14 war eine geführte Navigation. Der spätere
Arbeitsassistent mit Entwurf, Prüfung und Speichern ist unter 0.1.15
beschrieben; die Anlage neuer Strukturen kam in 0.1.16 hinzu.

## Arbeitsassistent mit Schrittnavigation (0.1.15)

Der neue **große Arbeitsassistent** startet über **Hilfe → Arbeitsassistent…** oder **F2**. Links befinden sich die Schritte **Text auswählen**, **Original bearbeiten**, **Übersetzen**, **Prüfen & speichern**. Rechts bleibt der jeweilige Editor sichtbar; die Eingaben werden zwischen den Schritten als Entwurf erhalten.

1. Projekt laden und vorhandene Änderungen speichern.
2. Assistent aufrufen, deutschen Textpool und Ausgangszeile auswählen.
3. Original bearbeiten, bei Bedarf OpenAI-Vorschläge für `enUS` und `frFR` erzeugen und einzeln freigeben.
4. Prüfbericht lesen und **Prüfen und speichern** bestätigen. Erst dann werden Lua-Dateien und Übersetzungsverknüpfungen über die vorhandene Speicherlogik geschrieben (mit Backups).

Ohne API-Schlüssel können Übersetzungen manuell eingetragen werden. Fehlerhafte `%s`/`%p`/`%%`-Platzhalter oder Emote-Markierungen werden nicht übernommen. Bereits bestehende Links werden nicht ersetzt. Zielsprachpools müssen vorhanden sein. Der frühere einfache Navigationsassistent steht über **Hilfe → Einfacher Assistent…** weiterhin zur Verfügung.

Die Neuanlage von Zauber- und Rassenstrukturen gehörte noch nicht zu 0.1.15;
sie ist im folgenden Abschnitt für 0.1.16 beschrieben. Ein Windows-GUI-Test
ist weiterhin erforderlich.

## Arbeitsassistent: neue Strukturen anlegen (0.1.16)

Der mit **F2** erreichbare große Arbeitsassistent enthält zusätzlich **Strukturen anlegen**. Hier lassen sich neue **allgemeine, rassen- und klassenbezogene Zauberschlüssel** oder **Rassen-/Klassenprofile** vorbereiten. Ein Profil kann wahlweise nur das Projektregister erweitern oder zusätzlich vorhandene unterstützte `Racial.lua`-/`Classes.lua`-Sprachdateien ergänzen.

Die Vorschau prüft Kennungen, vorhandene Dateien, eindeutige Lua-Root-Strukturen und doppelte Einträge auf temporären Kopien. Erst **Struktur prüfen und anlegen** plus eine weitere Bestätigung verändern Dateien; Lua-Dateien erhalten Backups. Danach wird das Projekt neu geladen, damit neue Schlüssel im Texteditor sichtbar sind.

**Grenzen:** Neue Schlüssel sind reine RP-Textdaten. Die Zauber- oder Rassenerkennung im laufenden WoW-AddOn wird dadurch nicht automatisch erweitert. Für vorhandene Texte und Übersetzungen gelten weiterhin die getrennten Schritte **Text auswählen → Bearbeiten → Übersetzen → Prüfen & speichern**.

## Eigenständige Klassen-AddOns

Klassen-AddOns wie MagierRP werden in ihren eigenen GitHub-Repositories entwickelt.
RP Text Studio erzeugt keine neuen AddOn-Quellcodeprojekte mehr. Bestehende
RP-AddOns lassen sich weiterhin öffnen, bearbeiten, übersetzen, prüfen,
installieren und aktualisieren. Die lokale AddOn-Erkennung über `.toc`
und `addons.json` bleibt erhalten.

### KriegerRP im GitHub-Katalog

`KriegerRP` gehört mit der Klassenkennung `WARRIOR` und dem
Quell-Repository [Deathby-Snusnu/KriegerRP](https://github.com/Deathby-Snusnu/KriegerRP)
zum geschützten AddOn-Katalog (Änderung in
[PR #44](https://github.com/Deathby-Snusnu/RPTextStudio/pull/44)).
Bei bestätigter Installation werden dieselben Download-, Prüf- und
Bestandsschutz-Regeln wie bei anderen AddOns verwendet.
Die enthaltenen Texte können nach deDE, enUS und frFR getrennt
bearbeitet werden. Die enthaltenen /krp-Schlüssel sind im
Projektquellcode definiert; passive oder nicht eigenständig wirkbare Schlüssel wie `TACTICAL_MASTERY`
und `DEVASTATE` werden vom Makro-Generator **zurückgewiesen**. Sie bleiben
als manuell aufrufbare RP-Texte verfügbar.

KriegerRP ist inzwischen im Hauptzweig des eigenen Repositories enthalten.
Neuere Text-Erweiterungen bleiben bis zu ihrem jeweiligen Merge in separaten
Pull Requests. Für PriesterRP gilt derselbe geschützte Installationsablauf.
