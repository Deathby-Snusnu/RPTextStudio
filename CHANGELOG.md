# Changelog

Die dokumentierte Historie wird nach Versionen geordnet. Undatierte
Versionen erhalten kein nachträglich angenommenes Release-Datum.

**Nachfolgende Entwicklung – C06 (unveröffentlicht):** KI-Kostenübersicht vor und
nach Generierung, Sammlung, Überarbeitung, Beziehungsvorschlägen, Übersetzungen
und potenziell kostenpflichtigem Generierungstest. Grobe Eingabetokenschätzung, Ausgabelimits,
lokal hinterlegte Modellpreise (USD je Million Tokens), bestätigte Cache-Preise,
Warnschwellen und unbekannte Kosten ausdrücklich ausweisen. Gemeldete Tokens
auch bei fehlgeschlagener Entwurfsvalidierung erfassen; bei Abbruch/Fehler können
Kosten unbekannt bleiben. Kein zusätzlicher API-Aufruf, keine Wiederholung,
kein Abrechnungshistorikum. Einzelübersetzungen erhalten ein Ausgabelimit von
3000 Tokens je Anfrage. CI erfolgreich (PR #102), Praxisabnahme offen.

**Nachfolgende Entwicklung – C07 (unveröffentlicht):** „Textqualität…“ für
persönliche Texte des gewählten Charakters/AddOns in deDE, enUS, frFR.
Lokale Vertragsprüfung, Dubletten, Wiederverwendung und fehlende persönliche
Sprachvarianten bei vollständigem Bestand; keine Standardquellenbeurteilung.
Optional explizit freigegebene KI-Stichprobe (bis zu acht Zeilen), Profil-/Stil-
und Kontaktkontext nur nach Auswahl, Kostenübersicht und unverbindliche Hinweise
mit Originalzeilennummern. Keine automatische Übernahme oder Speicherung.
CI erfolgreich (PR #103), Praxisabnahme offen.

**Nachfolgende Entwicklung – UX-Grundlage (unveröffentlicht):** Zwei wählbare
Ansichten über Werkzeugleiste und Menü „Ansicht“. Aufgabenorientierte
Anwender-Startseite mit seitlicher Navigation zu existierenden AddOn-,
Charakter-/RP-Text-, WoW- und KI-Einstellungsabläufen. Experteneditor bleibt
unverändert erreichbar; ungespeicherte Texte/Zuordnungen bleiben beim Wechsel
erhalten, Quellaktionen/Shortcuts im Anwenderbereich gesperrt. Lokale
Ansichtsvorliebe; ohne gültigen Wert bisherige Expertenansicht. Kein
automatischer Schreib- oder KI-Zugriff durch Navigation. CI erfolgreich (PR #104), Praxisabnahme offen.

**Nachfolgende Entwicklung – U01 (unveröffentlicht):** „Meine AddOns“ als
eigener Anwender-Arbeitsbereich im Hauptfenster mit lokaler Bestandsübersicht,
Filtern für installierte/fehlende AddOns und erkannte Updates, expliziter
Client-/Pfadauswahl und manuellem lokalen/Online-Abgleich. Bestehende
geschützte Installations- und Updateabläufe werden gemeinsam mit dem
Expertendialog weiterverwendet. Laufende Prüfungen und Updateketten blockieren
Ansichtswechsel und Fensterschließung; Charakter-Arbeitsbereich mit dem
gewählten Client direkt erreichbar. Alle sieben CI-Workflows erfolgreich (PR #105), Praxisabnahme offen.

**Nachfolgende Entwicklung – U02 (unveröffentlicht):** „Meine Charaktere“
als eigener Anwender-Arbeitsbereich mit gemeinsamer WoW-/Charakterauswahl und
direktem Wechsel zu „Meine RP-Texte“. Gespeicherte RP-Grunddaten, Lore, Sprachstil
und Bezugspersonen unabhängig von AddOn-Dateien lokal lesen. Neue Profile und
Kontakte bewusst über die vorhandenen Editoren verwalten; Kontaktmodus ohne
aktive KI-Auswahl oder Anbieteranfrage, letzte gültige Auswahlliste bleibt
erhalten. Fehlende/defekte Profile und Kontakte getrennt ausweisen, keine
automatische Ersatzwahl nach verschwundenem Charakter. Expertentexte bleiben
im selben Panel. Alle sieben CI-Workflows erfolgreich (PR #106), Praxisabnahme offen.

**Nachfolgende Entwicklung – U03 (unveröffentlicht):** „Meine RP-Texte“ mit
lokal belegten/unklaren AddOn-Einträgen des gewählten Charakters (Ordner und
Charakterdatei prüfen, kein Live-Ladestatus), optional alle unterstützten AddOns
anzeigen. Explizite Charakterauswahl, keine automatische Ersatzwahl bei
verschwundenem Charakter oder zuvor gewähltem gefilterten AddOn. Verständliche
Sprach-/Bereichsbezeichnungen, Suchfilter für Text, technischen RP-Schlüssel und
lesbare Schlüsselform; keine erfundenen lokalisierten Zaubernamen. Anzahl eigener
und alter Textpools, verschiebbare Textvorschau, manuelle Anlegen-/Bearbeiten-/
Löschen-Aktionen und verständliche Prioritätsanzeige. Sekundäre Werkzeuge
weiterhin erreichbar, Expertenansicht behält Direktzugriff. Bestehende
Prüf-, WoW-Prozess-, Sicherungs- und Speicherpfade unverändert. Keine automatische
Dateianlage oder KI-Anfrage. Alle sechs CI-Workflows des finalen Commits
erfolgreich (PR #107); Praxisabnahme offen.

**Nachfolgende Entwicklung – U04 (unveröffentlicht):** „KI-Textwerkstatt“ als
eigener Anwender-Arbeitsbereich mit gemeinsamer WoW-/Charakter-/AddOn-Auswahl.
Einzelentwurf, fehlende Pools, neue Varianten oder Überarbeitung mit
Sprachvorgabe und Ziel (Charakterstimme, Stil, Abwechslung, Kürze) vorbereiten.
Bestehende Dialoge übernehmen die Voreinstellungen ohne automatische
Poolwahl, Freigabe, Anfrage oder Wiederherstellung. Lokale Profil- und
Dateibestände sowie Metadaten eines vorhandenen Sammlungsarbeitsstands
anzeigen; fehlende/unklare Voraussetzungen und Export-only-Fälle erklären.
Arbeitsstand in derselben Sammlungswerkstatt prüfen, wiederherstellen oder
verwerfen. Bestehende Daten-/Kostenfreigabe, Anfrage-, Konflikt-, Backup- und
WoW-Prozessprüfungen bleiben maßgeblich; Expertenzugänge bleiben verfügbar.
Alle sechs CI-Workflows des finalen Commits erfolgreich (PR #108);
Praxisabnahme offen.

**Nachfolgende Entwicklung – U05 (unveröffentlicht):** „Übersetzungen“ als
eigener Anwender-Arbeitsbereich mit gemeinsamer Client-/Charakter-/AddOn-Auswahl.
Persönliche DE-/EN-/FR-Textpools je Originalschlüssel und Kontext vergleichen;
Varianten zählen und Quell-/Zieltexte lokal ansehen. Alle sechs Richtungen,
Status- und Suchfilter; bestehende Zielpools, fehlende persönliche Quelle,
nicht belegtes lokales Ziel und inkompatible Platzhalter unterscheiden.
Vollständigen lokalen Sprachbestand und belegte Zielpools mit bestehender
Sammlungslogik prüfen, keine automatische Zeilenzuordnung. Die gewählte
Richtung öffnet den Übersetzungsmodus ohne Poolmarkierung oder KI-Anfrage;
geänderte Dateien erfordern erneute Prüfung, vorhandene lokale Arbeitsstände
zuerst in der Sammlungswerkstatt klären. Nur fehlende Zielpools, vollständige
geprüfte Übersetzungen, bisherige Kosten-/Nutzdatenfreigabe, Konflikt-,
Sicherungs- und WoW-Prozessprüfung. Experten-Quelltextübersetzungen bleiben
separat unverändert. Alle sechs CI-Workflows des finalen Commits erfolgreich
(PR #109); Praxisabnahme offen.

**Nachfolgende Entwicklung – U06 (unveröffentlicht):** „RP-Simulator“ als eigener
Anwender-Arbeitsbereich mit gemeinsamer Client-/Charakter-/AddOn-Auswahl.
Genau einen lokalen RP-Schlüssel, Kontext und Sprache auswählen; persönliche
oder literale lokale Standardvarianten einzeln oder zufällig als Text ansehen.
Testnamen für Ziel und (HexerRP) Dämon einsetzen; Platzhalter und Länge prüfen.
Gewichtetes Testmodell mit veränderlicher, nicht gespeicherter Priorität nur
bei belegter Mindestversion, lesbarer Priorität und vollständigem persönlichen
Bestand. Einzel- oder zehn Zufallsausgaben mit Quellnachweis, Modell-Rückfall
und Statistik. Vor jeder Ausgabe erneut auf geänderte Quellen prüfen.
Reine lokale Vorschau: keine KI, keine Lua-Ausführung, kein Schreibzugriff,
kein echter Chat, keine echten Auslöser/Cooldowns oder Laufzeit-Rückfälle
zwischen Kontexten, Sprachen, Rassen und Altbestand. PR #110 gemergt:
sechs Workflows am ersten Commit erfolgreich, fünf am finalen PR-Commit;
Windows-Workflow dort durch eine falsch eingerückte Testzeile ungültig.
YAML-Einrückung in U07 korrigiert; alle sechs Workflows des finalen U07-Commits
erfolgreich (PR #111), einschließlich U06-Tests im Windows-Workflow.
Praxisabnahme offen.

**Nachfolgende Entwicklung – U07 (unveröffentlicht):** „Sichern und übertragen“
im gemeinsamen Client-/Charakter-/AddOn-Arbeitsbereich. Charakterpaket-Export
und -Import auch ohne aktuelle AddOn-Datei über die bestehende C05-Werkstatt;
ausdrückliche Bestandteilauswahl bzw. Einzelübernahme bleibt erforderlich.
Separater Einstieg für lokalisierte persönliche Textsammlungen eines AddOns.
Lokale RPTextStudio-Sicherungen mit Name, Änderungszeit und Größe anzeigen,
keine Inhaltsprüfung beim Auflisten. Auswahl explizit, veränderter
Sicherungsbestand führt zu erneuter Auswahl. Wiederherstellung nur
lokalisierter Textpools mit bestehender Vorschau, Konflikt-, WoW-Prozess-
und Sicherungsprüfung; neuere Pools können entfernt werden. Fehlende/unklare
Zieldateien sperren Sammlung und Wiederherstellung, Paket bleibt verfügbar.
Kein vollständiges WoW-Backup, keine neuen SavedVariables, keine KI-Anfrage
oder automatische Wiederherstellung. Alle sechs Workflows des finalen
Commits erfolgreich (PR #111); Praxisabnahme offen.

**Nachfolgende Entwicklung – U08 (unveröffentlicht):** Zentraler
Anwenderbereich „Einstellungen und Hilfe“ über Startseite, Navigation und
ausdrücklichen Menü-Einstieg aus der Expertenansicht. Installierte App-Version,
Buildkennung, zuletzt gewählte Charakter-Installation (ohne private Pfade),
lokale KI-Anbietervorgabe ohne Modellkennung/Schlüsselprüfung und bereits
vorliegender App-Update-/Startprüfungsstatus. Status folgt bestehendem
Update-Controller; keine neue automatische Prüfung oder Änderung von
Startpräferenzen. Direkte Einstiege zur gemeinsamen Installationsauswahl,
KI-Konfiguration einschließlich Kosten, Update-Dialog, Handbuch, Diagnose,
Feedback, freiwilliger Unterstützung, Versionsinformation und Expertenansicht.
Vorhandene Dialoge, Freigaben, Signaturprüfung und private Datenbegrenzung
unverändert; Öffnen der Übersicht verursacht keine Online-Anfrage oder
automatische Übermittlung. Alle sechs Workflows des finalen Commits
erfolgreich (PR #112); Praxisabnahme offen.
Aufgabenbereiche U01–U08 damit implementiert; übergreifende UX-/Designarbeit,
praktische Abnahme und Release bleiben offen.

**Nachfolgende Entwicklung – A01 (unveröffentlicht):** Abnahmephase U01–U08.
Gemeinsamer GUI-Regressionstest mit zwei synthetischen WoW-Installationen,
gleichnamigen Figuren in mehreren Accounts/Realms, getrennten Textdaten,
Profil, Bezugsperson und Testsicherung. Navigation, eindeutige Zielauswahl,
keine Ersatzwahl bei entferntem Charakter, Dateiunverändertheit sowie
Erhalt ungespeicherter Expertenentwürfe prüfen; keine echten Netzwerk-,
KI- oder Browseraktionen. Windows-CI erzeugt 18 Offscreen-Qt-Screenshots
(9 Seiten, zwei angeforderte Größen) mit Manifest als separates
Abnahme-Artefakt. Screenshot-Erstellung ist keine visuelle oder praktische
Windows-/WoW-Abnahme. Prüfliste, Kriterien, Testprotokoll und getrennte
Releaseregeln dokumentiert. Kein neuer Release, Version unverändert.
PR #113 gemergt; alle sieben Workflows des finalen Commits erfolgreich.

**Nachfolgende Entwicklung – A02a (unveröffentlicht):** Sichtung der 18
A01-PNGs zeigt 1944 statt 1024/1320 Widget-Breite und fehlende Schriftglyphen.
Expertentab, Charakter-Arbeitsbereich, eingebettete AddOn-Verwaltung und
Navigation erhalten eigene Scrollbereiche; Originalwidgets und vorhandene
Aktionen bleiben erhalten. Breite Bediengruppen auf mehrere Zeilen
verteilt. Windows-Bilder mit nativer Qt-Plattform, Glyphen-/Größenprüfung
und Scroll-/DPR-Manifest; Test für scrollbare breite/hohe Inhalte. Neuer
Windows-Lauf erfolgreich (PR #114, 7/7); 18/18 neue PNGs entsprechen der
Sollgröße und zeigen lesbare native Segoe-UI-Schrift. Praktische Abnahme
noch offen. Keine Änderung der Version, kein Release.

**Nachfolgende Entwicklung – A02b (unveröffentlicht):** Zweite Bildsichtung
identifiziert unnötige Tabellenhöhe, abgeschnittene Zellen und zunächst
verdeckte Aktionen. Aktivseitenabhängige Stack-Größe, kompakte Tabellen
mit Schriftreserve/Tooltips, Textpool- und Übersetzungsaktionen oberhalb
der Tabelle. GUI-Test für versteckte Seiten und Scroll-Erreichbarkeit
realer Aktionen bei beiden Testgrößen. Alle vorhandenen Seiten und
Freigabewege bleiben erhalten; Windows-Bildstrecke bestätigt (PR #115).
Praktische Abnahme ausstehend. Kein Release.

**Nachfolgende Entwicklung – A02c (unveröffentlicht):** PR #115 gemergt,
sechs Workflows erfolgreich; alle 18 Windows-Vorschaubilder erneut
gesichtet und 42/42 protokollierte Aktionswege scrollbar erreichbar.
Technische Bild-/Layoutprüfung dokumentiert. Gemeinsames
Entwickler-Fixture für CI und manuelle Praxisabnahme: zwei künstliche
Clientverzeichnisse, vier gleichnamige Figuren und Testsicherung im
frischen temporären Ordner; bestehende Ziele werden abgewiesen.
Windows-Kurztest und Rückmeldeprotokoll, keine Änderung an der Anwendung
oder ihrer Versionsnummer. Reale Windows-/WoW-/Releaseabnahme offen.

**Nachfolgende Entwicklung – A02d (unveröffentlicht):** Praktische Abnahme
begonnen; persönliche Alpha-/Beta-Pools getrennt angezeigt. Gemischtsprachige
Qt-Standardbuttons zentral auf Deutsch vereinheitlicht (beide Ansichten);
Qt-eigene Datei- und Ordnerdialoge statt betriebssystemsprachabhängiger
nativer Dialoge, deutsche Qt-Sprachdatei ausdrücklich in die EXE eingebettet.
Englische KI-Dialogtitel vereinheitlicht. RP-Sprachen, Button-Funktionen und
Schreibschutz unverändert. PR #117 gemergt, Windows-Regression und übrige CI erfolgreich; praktische Nachprüfung teilweise erfolgt.
Kein Release.

**Nachfolgende Entwicklung – A02e (unveröffentlicht):** Erster lokaler
Praxiskurztest durch U01–U08 dokumentiert; keine tatsächliche KI-Generierung
oder Wiederherstellung. Sammlungsfortschritt zeigt vor dem Lauf einen neutralen
Status, Einzahl/Mehrzahl im Anfrageplan und Fortschritt korrigiert. Import-/
Wiederherstellungs- und andere Transferpläne erhalten eine lesbare,
schreibgeschützte Vorher-/Nachher-Ansicht pro geändertem Pool; technischer
Lua-Diff weiterhin verfügbar. Schreibfreigabe, Sicherung und erneute
Dateiprüfung unverändert. PR #118 gemergt, 6/6 PR- und 6/6 Main-Workflows
erfolgreich; neutrale Leerlaufanzeige und Textvergleich praktisch bestätigt.

**Nachfolgende Entwicklung – A02f (unveröffentlicht):** Gezielte praktische
Nachprüfung im künstlichen Windows-Testbestand: Trennung von vier gleichnamigen
Figuren über zwei Installationen, bestätigtes Schreiben mit Sicherung,
Wiederherstellung mit neuer Sicherung, Sammlungsexport und Import nur fehlender
Pools sowie Ablehnung einer veralteten Speichervorschau. Einzelbefunde und
verbleibende Prüfungen im Abnahmeprotokoll dokumentiert. Keine Änderung an
der Anwendung oder Versionsnummer; vollständige Release-Abnahme offen.

**Nachfolgende Entwicklung – A02g (unveröffentlicht):** Weitere praktische
Beobachtungen zur laufenden WoW-Prozesssperre und zum komponentenweisen
Charakterpaket-Import zwischen zwei künstlichen Installationen festgehalten.
Charakterpaket-Dialog und lokale Profil-/Kontaktprüfung zeigen jetzt zusätzlich
den vollständigen WoW-Installationspfad, damit gleichnamige lokale Zielidentitäten
unterscheidbar sind. Paketformat, Schreibpfade und Schutzprüfungen unverändert.
Testumgebung der praktischen Fälle nach PR #120 bestätigt; GUI-CI und
praktische Nachprüfung der neuen Anzeige offen.

**Nachfolgende Entwicklung – A02h (unveröffentlicht):** Installationspfad
im Charakterpaket-Dialog, Erhalt des Quellenentwurfs beim Ansichtswechsel
und Wiederherstellung der gewählten Ansicht nach Neustart praktisch bestätigt.
Qt-Warnung beim Änderungsstatus beseitigt: der Hauptfenstertitel verwendet
den nativen `[*]`-Platzhalter statt eines manuell gesetzten Sternchens.
Regressionstest für Pool-/Zuordnungsänderungen, Ansichtswechsel und sauberen
Zustand ergänzt; Windows-Nachprüfung der Korrektur offen. Keine Änderung
der Speicherlogik oder Standardansicht.

**Nachfolgende Entwicklung – A02i (unveröffentlicht):** Praktische
Nachprüfung nach PR #122 im künstlichen Windows-Testbestand: bisherige
Qt-Warnung nicht erneut aufgetreten. Prioritätsänderung und -import,
abweichende Ausgabesprache, sprachselektiver ersetzender Import,
Altbestandsschutz, Poollöschung mit Rücksicherung und Charakterumbenennung
ohne automatische Ersatzwahl einschließlich getrennter Sicherungsanzeige
bestätigt. Test-Commit, Umgebung, Einzelbefunde und Restprüfungen
dokumentiert. Keine Änderung der Anwendung, Startpräferenz oder
Versionsnummer; vollständige Release-Abnahme offen.

**Nachfolgende Entwicklung – A02j (unveröffentlicht):** Praktische
Nachprüfung beider lokalen Profil-/Kontakt-Übernahmedialoge mit Zielpfad,
explizitem RP-Namenswechsel und ergänzendem Kontaktimport. Kompaktes
Hauptfenster bis etwa 592 × 500 Pixel und Tastaturgrundbedienung erprobt.
Experimentell aktiviert Enter bzw. die Eingabetaste am Ziffernblock eine fokussierte,
sichtbare und freigegebene Schaltfläche im Anwender-Hauptfenster einmal
beim Loslassen. Leertaste, Eingabefelder, Dialoge, Expertenansicht und
bestehende Freigaben unverändert. GUI-Regression und Windows-Nachprüfung
der Ergänzung vorgesehen (Ergebnis und Rücknahme siehe A02k);
vollständige Skalierungs-/Sprachprüfung offen.

**Nachfolgende Entwicklung – A02k (unveröffentlicht):** Praktische
Enter-Aktivierung im Anwender-Hauptfenster nicht durchgängig bestätigt;
Leertaste funktioniert. Den experimentellen globalen Tastaturfilter aus
PR #124 wieder entfernt: native Qt-Tastaturbedienung in beiden Ansichten,
Zeilenumbrüche und Dialog-Standardaktionen unverändert. Anleitung und
GUI-Regressionen darauf ausgerichtet. Abnahmebefunde und CI-Stand ergänzt;
keine Änderung der Version oder der Startpräferenz.

**Nachfolgende Entwicklung – A03a (unveröffentlicht):** Die Anwenderansicht
ist der Standard, wenn noch keine Ansicht im lokalen Benutzerprofil
gespeichert ist (auch für ältere unkonfigurierte Profile). Gültige bestehende
Ansichtseinstellungen bleiben unverändert; ungültige gespeicherte Werte
verwenden weiterhin den Experten-Fallback. Der Start schreibt keine
Ansichtsvorliebe; Projektordner als Startargument öffnet weiterhin temporär
den Experteneditor. Beide Ansichten bleiben vollständig erreichbar.
Regressionen für Erststart, gespeicherte Werte und temporären Projektstart,
Dokumentation und positive A02k-Stichprobe ergänzt. Windows-CI und
Erststart-/Upgrade-Nachtest offen. Kein Release und keine Versionsänderung.

**Nachfolgende Entwicklung – C01a (unveröffentlicht):** Ein eigener Reiter
„Persönliche RP-Texte“ bietet die bestehende Charakterverwaltung direkt im
Hauptfenster. WoW-Installation explizit auswählen; Quelltextänderungen bleiben
beim Wechsel erhalten und Quelltextaktionen sind im persönlichen Reiter gesperrt.
Keine Änderung an Speicher-/Backup-/Prozessprüfungen. CI erfolgreich (PR #97),
praktische Windows-Abnahme offen.

**Nachfolgende Entwicklung – C02 (unveröffentlicht):** Standardtexte aus
den lokal installierten AddOns und persönliche Varianten nach Sprache,
Textbereich und Kontext vergleichen. Ausgewählte Standardvarianten nach
expliziter Änderungsvorschau und Sicherung ergänzen, ohne persönliche Zeilen
zu ersetzen oder exakt zu duplizieren. Erneute Quell- und Zielprüfung;
uneindeutige Quellen und fehlende SavedVariables-Dateien nicht beschreiben.
Nur bestätigte literale Quellformen; keine Laufzeit-Fallback-Simulation,
kein KI-Aufruf. CI erfolgreich (PR #98), Praxisabnahme offen.

**Nachfolgende Entwicklung – C03 (unveröffentlicht):** „Textinventur…“ zeigt
über die lokal belegten unterstützten AddOns eines Charakters die bestätigten
Standardpools und persönlichen Varianten, einschließlich Klassenaktionen,
Ambient und MusicRP. Filter nach AddOn, Sprache, Bereich, Bestandsstatus und
Schlüssel/Kontext/Text. Fehlende persönliche Pools lassen sich über die
bestehenden Prüf-/Sicherungswege gezielt anlegen; Vergleich und KI-Entwurf
öffnen die ausgewählte Poolidentität. Fehlende Dateien und nicht vollständig
auswertbare Bestände werden nicht als sichere Lücken gewertet; Altbestand
bleibt schreibgeschützt. Keine Prozentabdeckung oder Simulation der Runtime.
CI erfolgreich (PR #99), Praxisabnahme offen.

**Nachfolgende Entwicklung – C04 (unveröffentlicht):** „Vorlagenbibliothek…“
im Charakterprofil mit fünf integrierten Stil-Ausgangspunkten und benannten,
charakterübergreifenden eigenen Stil- und Profilkopien. Stil-Übernahme betrifft
nur die sechs Regler und optional das Sprachstil-Feld; Profilkopien ersetzen
den Entwurf nach Bestätigung (RP-Name standardmäßig beibehalten). Separate
lokale Bibliothek, portabler JSON-Import/-Export, bestehendes Profilformat,
explizites Ersetzen/Löschen und Schutz gegen zwischenzeitlich geänderte
Bibliotheksdateien. Keine WoW-Daten, gespeicherten Bezugspersonen, API-Anfragen
oder automatische Speicherung des Zielprofils. CI erfolgreich (PR #100), Praxisabnahme offen.

**Nachfolgende Entwicklung – C05 (unveröffentlicht):** „Charakterpaket…“
im Charakter-Arbeitsbereich exportiert ausgewählte Bestandteile der lokalen
Momentaufnahme: Profil, portable Bezugspersonen, persönliche lokalisierte Pools
mehrerer AddOns, Prioritäten und unterstützte RP-Ausgabesprachen. Paketimport
auf den ausdrücklich gewählten Zielcharakter, je Bestandteil mit separater
Vorschau/Freigabe; kein dateiübergreifendes automatisches Schreiben. Profilkopie
mit Sicherung, Kontakte nur ergänzen, Textpools je AddOn/Sprache und Einstellungen
mit bestehender WoW-Prozess-, Konflikt- und Sicherungsprüfung. Keine Übernahme
lokaler Accountbindungen, Kontakt-IDs, letzter KI-Auswahl, Altbestände, anderer
Einstellungen oder API-Daten; unlesbare Komponenten werden gemeldet.
CI-/Praxisabnahme offen.

## 2.6.2 – Stabilität, Bedienkomfort und App-Updates (29. Dezember 2026)

S01–S13 sind im Hauptbranch integriert. Der Installer mit signiertem Manifest
ist veröffentlicht; die vollständige praktische Upgrade-Abnahme auf einen
neueren Release steht noch aus. Siehe [Release-Notizen](docs/releases/2.6.2-notes.md)
und [Abnahmecheckliste](docs/releases/2.6.2-checklist.md).

- S13: „Hilfe → Status und Diagnose…“ mit lokaler WoW-Erkennung,
  Prozessstatus, Interface-Vorgabe, Katalog-AddOn-Versionen und lokaler
  Integritätsübersicht sowie KI-Konfigurationsstatus. Separate, bestätigte
  App-/AddOn-Releaseprüfungen und OpenAI-/Ollama-Metadatenchecks ohne
  Generierungsanfragen. Kopierbarer bereinigter Bericht ohne private Pfade,
  Prozess-IDs, Modellkennungen, RP-Texte, Zugangsdaten oder Rohfehlermeldungen.
  Prüfungen im Hintergrund; keine Installation oder Änderung an WoW-Dateien.

- S12: dezenter Menüpunkt „Hilfe → Projekt unterstützen…“ mit freiwilliger
  Amazon-Wunschliste (kanonische URL ohne Referenzparameter) und PayPal.Me
  (ohne Betragsvorgabe). Weitere freigegebene Links können zentral ergänzt werden. Externe Webseite nur
  nach ausdrücklichem Klick im Standardbrowser; keine Werbung, Betragsvorgaben,
  Erinnerungen, Tracking durch die App oder Funktionsbeschränkung. Auch
  Feedback und Dankeschön sind willkommen.

- S11: „Hilfe → Feedback geben…“ mit vier Kategorien, Fehler-Reproduktion,
  optionaler App-Version/Buildkennung/Betriebssystem, Titel-/Markdown-Vorschau
  und ausdrücklicher GitHub-Freigabe. Vorausgefüllter Issue-Entwurf im
  Standardbrowser, keine Veröffentlichung oder API-Schreiboperation in
  RPTextStudio und kein GitHub-Key. Lange Entwürfe ohne Kürzung per
  Kopieren/Markdown-Export und leere passende Issue-Vorlage; alternative
  Vorlagenöffnung ohne Textübermittlung. Keine automatisch gesammelten
  privaten Daten, erkennbare Zugangsdaten blockiert, jede Änderung hebt
  die Übermittlungsfreigabe auf.

- S10: optionaler KI-Beziehungsvorschlag im Kontakteditor. Ein gerichteter
  Entwurf (DE/EN/FR, maximal 600 Zeichen) aus ausdrücklich ausgewählten
  Feldern beider Profile und optional bisherigem Beziehungstext; eigene
  OpenAI-/Ollama-Anfragevorschau und Freigabe, kein automatisches Wiederholen.
  Unsichere Beziehungen als Möglichkeiten formulieren; Entwurf prüfen,
  bearbeiten und ausdrücklich in den Editor übernehmen. Weder Bestand,
  aktive Auswahl, gespeicherte Freigaben, Charakterprofile noch SavedVariables
  werden durch die KI-Anfrage verändert. Keine automatische Speicherung.

- S08/S09: dauerhafter, gerichteter Beziehungsbestand je WoW-Installation,
  Account, Realm und Hauptcharakter, AddOn-übergreifend in allen KI-Werkstätten.
  Bis zu 256 Kontakte (lokales oder portables Profil), Beziehungsbeschreibung
  und ausschließlich markierte RP-Feldwerte speichern, suchen, bearbeiten,
  löschen und bei Bedarf aus Profil aktualisieren. Letzte bestätigte aktive
  Auswahl explizit wieder laden; neue Werkstatt startet leer, weiterhin maximal
  vier aktive Personen und 24 KiB Kontext. Keine automatischen Profil-Updates
  oder KI-Aufrufe; bei nicht verfügbarem/geändertem Lokalprofil bewusste
  Entscheidung über gespeicherte Kopie. Atomare Speicherung mit Scope- und
  Konfliktschutz; keine vollständigen Profile, Quelldateipfade oder Zugangsdaten.

- S07: unterbrochene KI-Sammlungen nach erneuter ausdrücklicher Freigabe
  fortsetzen. Nur der nicht erfolgreich gespeicherte Anfrageteil wird anhand
  des unveränderten Pool-/Zeilenplans und der aktuell ausgewählten KI- und
  Profildaten neu erstellt. Entwürfe, Bearbeitungen und Freigaben bleiben
  erhalten. Geänderte offene Ziel-/Quellpools sperren die Fortsetzung; neue
  Quellenprüfung und Vorschau vor Versand. Fortschritt über mehrere Versuche,
  exklusive lokale Laufsperre und Sicherung nach jeder validierten Antwort vor
  der nächsten Anfrage; bei Speicherausfall keine weiteren Anfragen.
  Frühere abgebrochene/ungültige Antworten können bereits Kosten verursacht
  haben. Bestehende S06-Arbeitsstände bleiben kompatibel.

- S06: automatisch lokal gesicherte KI-Sammlungsarbeitsstände je WoW-Client,
  Account, Realm, Charakter und AddOn inklusive validierter Teilantworten,
  Bearbeitungen, Freigaben und betroffenem Poolstand. Explizite Wiederherstellung
  ohne KI-Aufruf, erneuter Konfliktabgleich und atomare, versionsgebundene
  Speicherung; kein API-Key, keine vollständigen KI-Anfragen. Erfolgreiche
  Übernahme oder bestätigtes Verwerfen entfernt den Arbeitsstand.

- S05: SavedVariables im KI-Sammlungsdialog neu einlesen, bestehende
  Vorschläge und Bearbeitungen erhalten, Freigaben nur betroffener Ziel- bzw.
  Übersetzungsquellpools zurücksetzen. Konflikte beim Ergänzen/Ersetzen nach
  bestätigtem Vergleich erneut freigeben; andere Konflikte bleiben gesperrt.
  Klartext-Kopie der Entwürfe; kein importierbarer Export aus veraltetem
  Snapshot, keine KI-Anfrage oder Dateiänderung beim Neueinlesen.

- S04: sichere, konkrete API-Fehlerdiagnose für OpenAI und Ollama; Authentifizierung,
  Berechtigungen, Modellzugriff, Guthaben/Quota, Rate-Limits, Netzwerk/TLS,
  Überlastung, Antwortformat und unvollständige Antworten getrennt behandeln.
  Nur bekannte Fehlerkennungen aus größenbegrenzten Antwortkörpern auswerten;
  keine Rohfehler oder Zugangsdaten anzeigen, keine automatische Wiederholung.
  Separate bestätigte synthetische Responses-/JSON-Schema-Testanfrage ohne RP-Daten;
  Übersetzungen akzeptieren nur vollständig abgeschlossene Antworten.

- S03a: explizite OpenAI-Modellliste mit dem eingegebenen Key; geeignete
  Textmodell-Kandidaten, Hinweis auf fehlende bisherige Kennung und manuelle
  Wahl. Keine Textgenerierung, automatische Modelländerung oder Speicherung
  durch den Abruf. Empfehlung GPT-6 Luna nur bei Verfügbarkeit.

- Öffentlichen Produktions-Prüfschlüssel des Maintainers eingebettet; der
  verschlüsselte private Schlüssel bleibt ausschließlich lokal. Erster
  signierter Release und praktische Upgrade-Abnahme stehen noch aus.

- S02b: expliziter Download mit Fortschritt und Abbruch, getrennte
  Installationsfreigabe und Sperre bei ungespeicherten Änderungen oder
  geöffneten Bearbeitungsdialogen. Erneute Signatur-/SHA-256-Prüfung unter
  Windows-Dateisperren erst nach freigegebenem Ende der Qt-Oberfläche.
  Interaktives Setup ohne erzwungenes Schließen anderer Apps, AppMutex,
  bereinigte Umgebung und Rückkehr zum Editor bei Startfehler. Download
  und Start sind ohne gültigen Produktions-Prüfschlüssel grundsätzlich gesperrt;
  native Windows-CI erfolgreich; praktische Upgrade-Abnahme offen.

- S02a: unabhängig Ed25519-signierte Update-Manifeste, lokale verschlüsselte
  Schlüsselerzeugung und Offline-Signierung geprüfter CI-Pakete. Feste
  öffentliche Vertrauenswurzeln im Quellcode, frische anonyme Release-/Tag-Abfrage,
  begrenzte HTTPS-Downloads, Signatur- und SHA-256-Prüfung sowie Revalidierung.
  Fehlender Produktionsschlüssel blockiert bereits den Download; Anbindung
  an den Dialog und Installer-Start siehe S02b. Manipulations-, Netzwerk-, Abbruch- und Signaturtests.

- App-Updateprüfung über Hilfe mit optionaler Startprüfung in der gebauten
  Windows-App, nicht blockierender Abfrage und anklickbarem Statushinweis.
  Ausschließlich veröffentlichte stabile GitHub-Releases, numerischer
  Versionsvergleich, Versionshinweise, passende Installergröße und
  expliziter Browser-Verweis; gemeinsamer API-Cache und Rate-Limits.
- Keine automatische Installer-Ausführung: unabhängige Herkunftsprüfung
  bleibt Voraussetzung für die nächste Updater-Stufe. Fachliche und
  Qt-Regressionstests ergänzt; keine Änderung an Release-Version oder WoW-Daten.

## 2.6.1 – 2026-12-26 – Zentrale KI-Einstellungen

- Einmalige, charakter- und AddOn-unabhängige API-Key-Verwaltung in allen fünf
  KI-Einstiegen. Explizite Wahl zwischen nur Sitzung und dauerhaftem Speichern
  in der Windows-Anmeldeinformationsverwaltung (generischer, rechnerlokaler
  Eintrag pro Windows-Benutzer); ändern, löschen und Zugriff testen.
- Kein Schlüssel in JSON, Projekt, Profil, Sammlung, Anfragevorschau oder Logs;
  keine Klartext-Ausweichspeicherung auf anderen Systemen. Vorrang:
  Sitzung, Windows-Eintrag, Umgebungsvariable; individuelle Dialogeingaben
  bleiben möglich. Speichern und Löschen ausschließlich nach Nutzeraktion.
- Gespeicherte nicht geheime Vorgaben für KI-Anbieter, Modell, lokalen Port und
  Zeitlimit. Ollamas Cloud-Abschaltung muss weiterhin pro Dialog bestätigt
  werden; alle bisherigen Anfrage- und Freigabegrenzen gelten unverändert.
- Expliziter OpenAI-Modell-Metadaten-Test ohne Prompts oder Generierung;
  keine Garantie für Responses-API-Berechtigung oder Guthaben. Auch der
  bisherige Übersetzungsweg verwendet den begrenzten, redirectgesperrten
  HTTP-Transport; keine unbereinigten Antwortfehler an die Oberfläche.
- Native Windows-Speicherregression mit eindeutigem synthetischen Testeintrag,
  Fake-Backend- und Qt-Tests. Keine WoW- oder AddOn-Dateien verändert.

## 2.6.0 – 2026-12-26 – AI Character Workshop

- Eigenständige lokale Lore-Profile pro WoW-Installation, Account, Realm und
  Charakter; dieselbe Persönlichkeit für alle AddOns, ohne SavedVariables-Eingriff.
- Tab-Dialog mit Grunddaten, Lore/Beziehungen und sechs Stilreglern; frei
  editierbare Charaktereigenschaften ohne fest verdrahtete Persönlichkeiten.
- Versionierter JSON-Import als Entwurf, Export ohne lokale Zuordnung,
  explizites Speichern/Löschen, atomarer Schreibpfad mit Bestandsprüfung.
- Backend- und Qt-Regressionstests; Windows-CI prüft die neuen Funktionen.
- KI-Generierungsplan aus lokalen Basisquellen und SpellRegistry mit
  konservativen Platzhalterregeln, inklusive RPChatMod, Ambient und MusicRP.
- Anbieterneutrale Engine und optionaler OpenAI-Responses-Adapter mit
  Structured Outputs, begrenzter Antwort, strenger Prüfung, ohne Wiederholung.
- KI-Textentwurf für einen Pool: bewusste Auswahl der Profilfelder, vollständige
  Datenvorschau, explizite Anfrage im Hintergrund und Export als separate
  persönliche Sammlung. Keine automatische Speicherung oder Übernahme.
- KI-Überarbeitung bestehender persönlicher lokalisierter Pools, auch ohne
  Registry-Eintrag oder gespeichertes Charakterprofil. Einzelne Originalzeilen
  bewusst auswählen; nur diese werden nach Anfragevorschau übertragen.
- Vier Überarbeitungsziele und Zusatzwunsch, Original/Vorschlag im Vergleich,
  editierbare Vorschläge, zeilenweise ausdrückliche Freigabe und unabhängige
  Anfragen für bis zu acht Zeilen. Exakte Index-, Platzhalter- und Emote-Prüfung.
- Übernahme ausschließlich freigegebener Zeilen über bestehenden Edit-Plan,
  Diff, WoW-Prozessprüfung, Sicherung und atomaren Austausch; keine Änderung
  übriger Pools oder nicht ausgewählter Texte.
- Sammlungswerkstatt für mehrere Pools und Sprachen eines Charakters/AddOns:
  fehlende Pools erzeugen, Varianten ergänzen, bewusst ersetzen oder
  vorhandene Zeilen überarbeiten. Maximal 24 Anfragen/512 Vorschläge je Lauf.
- Vollständige Anfrageplanung mit expliziter Einwilligung, nacheinander
  ausgeführte abbrechbare Requests und Erhalt bereits validierter Vorschläge
  bei Abbruch/Fehler; keine automatischen Wiederholungen.
- Editierbare Vorschläge mit selektiver Freigabe, vollständige Zielpools im
  JSON-Export und geprüfte Übernahme über bestehenden Sammlungstransfer.
- Quellsprachengestützte Übersetzung persönlicher Pools nach deDE, enUS und
  frFR, nur in noch fehlende lokal belegte, kompatible Zielpools. Optionaler
  Profilkontext, natürliche Charakterstimme als Ziel, zeilenidentische
  Platzhalter und Emote-Typen, keine Änderung bestehender Übersetzungen.
- Vollständige Zielpool-Freigabe, Originalvergleich und manuelle Korrekturen;
  unvollständige Zielpools nach Fehler/Abbruch nicht übernehmbar.
- Freiwilliger Beziehungskontext in allen KI-Dialogen: bis zu vier explizit
  geladene lokale oder portable Charakterprofile; RP-Name und gerichtete
  Beziehungsbeschreibung, zusätzliche Felder nur einzeln gewählt. Keine
  automatischen weiteren Profilzugriffe, persistierten Verknüpfungen oder
  Änderungen der beteiligten Profile; vollständige Anfragevorschau.
- Providerwahl OpenAI oder lokaler Ollama-Dienst in allen Werkstattdialogen.
  Gemeinsames Antwortschema und unveränderte RP-Validierung; Ollama ohne
  API-Key nur per numerischer Loopback-Adresse, Proxy-/Redirect-Sperre,
  explizite Bestätigung des lokalen Betriebs und der deaktivierten Cloud.
  Keine automatische Modellinstallation, Wiederholung oder Cloud-Ausweichanfrage.
- Einzelpool-Anfragen nun ebenfalls abbrechbar; getrennte Anbieter-/Modell-
  und Zielvorschau, lokales Zeitlimit konfigurierbar.
- Keine Änderung der Ingame-Textpriorität, der AddOn-Runtimes oder der
  persönlichen Sammlungsschemata; vorhandene Profile und Texte bleiben nutzbar.
- Zentrale Quellversion 2.6.0; Setup und Build-Metadaten werden vom bestehenden
  Windows-Build erzeugt. Veröffentlichung erst nach Paket- und Praxisabnahme.

## 2.5.1 – 2026-12-21

- WoW-Prozessprüfung erkennt den WoW-Lua-Sprachserver `wowlua_ls.exe`
  nicht mehr fälschlich als Spielclient. Andere passende Prozessnamen
  und nicht eindeutig prüfbare Prozesslisten sperren weiterhin das Schreiben.
- Die Warnung nennt erkannte Client-Prozesse einschließlich PID, damit
  blockierende Prozesse im Taskmanager identifiziert werden können.
- Regressionstests für den Sprachserver, echte und unbekannte Clientvarianten
  sowie die abgesicherte Speicherung.

## Historischer Quellstand: APP_VERSION 2.5.0 (unveröffentlicht)

- Persönliche Textpriorität 0–100 je Charakter und AddOn, mit Anzeige des
  effektiven Standardwerts und Versionsprüfung der installierten TOC.
- Bearbeitung nur als expliziter Einzelfeld-Patch mit Vorschau, WoW-Prozessprüfung,
  Sicherung und atomarem Austausch; keine Änderung von Textpools beim Speichern.
- Runtime-Matrix auf die neun gemergten Mischmodus-Versionen aktualisiert.
- Backend- und Qt-Regressionen; Ingame-Abnahme bleibt offen.
- Windows-CI prüft das fertige Paket auf Quellversion, Commit und SHA-256.
  Optionaler, expliziter Main-Workflow für einen unveröffentlichten GitHub-
  Release-Entwurf; kein automatisches Veröffentlichungsrecht für PR-/Push-Builds,
  kein Überschreiben bereits vorhandener Tags oder Release-Entwürfe.

## Historischer Quellstand: APP_VERSION 2.4.0 (unveröffentlicht)

- Persönliche Textinventur mit Bereichsfilter und getrennten RP-, Ambient- und
  MusicRP-Schlüsselvorschlägen für die neun Klassen-AddOns.
- AddOn-spezifische Ambient-Kategorien einschließlich der dämonischen Stimmen;
  MusicRP-Key-Vorschläge aus der lokalen klassengebundenen SpellRegistry, manuelle
  Eingabe mit automatischem Präfix `MUSIC_` bleibt möglich.
- Bei Einzelbearbeitung zusätzliche Platzhalterprüfung passend zur Runtime;
  bestehende unbekannte Schlüssel bleiben erhalten. Keine SavedVariables-Migration,
  unveränderter kompatibler JSON-Transfer und Sicherungs-/Freigabepfad.
- Backend- und Qt-Regressionstests, zusätzlich separater
  Laufzeit-Kompatibilitätstest gegen die neun exakt gepinnten Klassen-Checkouts
  und eigenständige Dokumentation der Quellreferenzen; kein neuer Chat-Ausgabeweg und keine
  Änderung der Ingame-Timer oder -Zufallswahrscheinlichkeit.

## Historischer Quellstand: APP_VERSION 2.3.0 (unveröffentlicht)

- Portabler, versionierter JSON-Export aller lokalisierten persönlichen Textpools
  eines AddOns, ohne Charakter-, Account-, Realm- oder Pfadmetadaten.
- Import in den explizit gewählten Charakter desselben AddOns, standardmäßig
  fehlende Pools ergänzen, optional übereinstimmende Pools ersetzen.
- Geführte selektive Wiederherstellung aus charakterbezogenen RPTextStudio-Backups:
  nur persönliche Sprachsammlung zurücksetzen; aktuelle übrige Einstellungen
  und sprachunabhängige Alttexte bleiben unverändert.
- Validierung von Format, Schlüsseln, Sprachen und Texten; doppelter Schlüssel
  oder unbekannte Struktur sperren die Übertragung. Exakte gemeinsame Vorschau,
  Prozess-/Snapshot-Prüfung, Sicherung und atomare Einzeldatei-Transaktion.
- Neue Backend- und Qt-Regressionstests, Handbuch und Windows-Workflow.

## Historischer Quellstand: APP_VERSION 2.2.0 (unveröffentlicht)

- Persönliche deDE/enUS/frFR-Textpools je Charakter anlegen, bearbeiten und löschen;
  vorhandene Schlüssel und unterstützte lokale SpellRegistry als Vorschläge.
- Textvalidierung, reservierte Schlüssel, unterstützte Platzhalter und Emote-Regeln,
  Warnung bei Platzhalteränderungen, exakte Diff-Vorschau vor der Freigabe.
- Speichern nur in vorhandene lokale Charakter-SavedVariables unter Windows mit
  bestätigtem Spielende, Prozessprüfung, Dateisperre, eindeutiger Sicherung,
  unveränderter Vorschaugrundlage sowie atomarem Austausch.
- Lua-Literalparser erfasst für gezielte Änderungen Quelltextpositionen;
  vollständiger Vorher-Nachher-Datenvergleich, andere Einstellungen bleiben erhalten.
- Offline- und Qt-Regressionstests; Import/Export und geführte Wiederherstellung
  sind separate Ausbaustufen. Sprachunabhängige Alttexte bleiben schreibgeschützt.

## Historischer Quellstand: APP_VERSION 2.1.0 (unveröffentlicht)

- Schreibgeschützte Charakterverwaltung im Anwender-Modus: Erkennung im
  gewählten Client unter WTF/Account, getrennt nach Account, Realm und Charakter.
- Persönliche Textpools in zehn RP-AddOns, getrennt nach AddOn, Locale,
  Schlüssel und Kontext; sprachunabhängiger Altbestand bleibt sichtbar.
- Such- und Sprachfilter, reine Textvorschau, erneutes Einlesen.
- Konservativer Lua-Literalparser ohne Lua-Ausführung, Größen- und Pfadgrenzen,
  Ablehnung verlinkter Pfade und Diagnose bei unbekannten Formaten.
- Offline-Tests für Isolation, Dateierhalt und Parser, Qt-Offscreen-Test im
  Windows-Workflow. Keine Bearbeitung oder Änderung von SavedVariables.

## Historischer Quellstand: APP_VERSION 2.0.0 (unveröffentlicht)

Neue gemeinsame Update-Vorschau im Anwender-Modus: verfügbare Updates nach dem GitHub-Versionsvergleich mit einem Klick markieren; alle ausgewählten installierten AddOns im Hintergrund herunterladen und prüfen. Eine Übersicht zeigt lokale und GitHub-Version, neue und nachweislich unveränderte Originaldateien sowie das Ergebnis pro AddOn. Erst nach gemeinsamer Bestätigung werden konfliktfreie Pakete installiert. AddOns mit geschützten Dateien, geänderter/nicht verifizierter und zu ersetzender TOC, älterer GitHub-Version oder nicht vergleichbaren Versionen werden übersprungen; individuelle Prüfung und Erstinstallation bleiben separat verfügbar. Alle freigegebenen Pläne werden vor Installation erneut geprüft; bei Teilfehlern werden bereits abgeschlossene Updates nach Möglichkeit über ihre Sicherungen zurückgenommen. Unvollständige Wiederherstellung wird ausdrücklich gemeldet. Fortschritt und Sicherungspfade werden angezeigt; Versionsanzeigen werden beim Kanalwechsel zurückgesetzt. Keine Änderungen an SavedVariables oder Entwicklerquellen. WoW vor Installation schließen. Windows-Installer erhält Version 2.0.0 und Commit-ID; Live-Abnahme weiterhin erforderlich.

## Historischer Quellstand: APP_VERSION 1.9.0 (unveröffentlicht)

Neue **Projekt → MusicRP-Verwaltung…** im Entwicklereditor: neun Klassen, DE/EN/FR, Grundpools, table.insert-Ergänzungen, Hexer-Bonusmotive und separate nichtmusikalische CreativeVoices. Filter nach AddOn, Sprache, Quellart, Künstler und Freitext (Titel, Schlüssel, Motiv oder Text); Metadaten, Quellzeile, /say-/me-Vorschau, sichtbare Sprachanzahlen und CSV-Export mit Formelpräfix-Neutralisierung. Einzelne vorhandene RP-Textliterale können nach ausdrücklicher Bestätigung direkt geändert werden; exakte Quelldatei-Prüfung, eindeutige Sicherungskopie, atomarer Austausch und Wiederprüfung der Struktur. Platzhalter und Emote-Kennzeichnung bleiben unverändert. Metadaten sind schreibgeschützt. Unbekannte Datenstrukturen sperren die Datei für Änderungen. Keine automatische Übersetzung, kein Erstellen/Löschen von Motiven, keine Lua-Ausführung und keine Live- oder SavedVariables-Änderungen. Nutzer-Installer unverändert.

Reproduzierbarer Quellstand: 13 Dateien, 771 sichtbare Varianten (399 Grundpool, 108 Ergänzungen, 132 Hexer-Bonus, 132 CreativeVoices), je 257 in DE/EN/FR, 16 Künstler und 35 verschiedene Künstler-/Titel-Kombinationen. Zwölf Bonustexte besitzen keine eigene Motivmetadaten-Zuordnung und werden nicht einer fremden Referenz zugeschrieben.

## Historischer Quellstand: APP_VERSION 1.8.0 (unveröffentlicht)

- Neue schreibgeschützte **Projekt → Textqualität / Sprachparität…** für alle geladenen AddOns (inklusive RPChatMod, Rassen-, Ambient- und Erweiterungsquellen). Struktureller DE/EN/FR-Vergleich anhand von Dateiname und Literal-Quellpfad: nicht sichtbare Sprachpools, unterschiedliche Textanzahlen und nicht geladene Sprachen separat. Dubletten im selben Pool, Wiederverwendung über erkannte RP-Schlüssel, sonstige Poolpfade und AddOns getrennt gruppiert; Unicode-NFC und Leerraum normalisiert, Großschreibung, Satzzeichen, Platzhalter und Emote-Sterne unverändert. Filter nach AddOn/Sprache/Befund/Text, Original-Fundstellen samt Textnummer im Pool, direktes Öffnen im Editor und CSV-Export (Formelpräfixe aus untrusted Texten werden neutralisiert). Ungespeicherte Änderungen werden im Snapshot berücksichtigt. Keine automatische Löschung, Übersetzung oder Lua-Ausführung. Strukturelle Befunde sind Prüfhinweise, keine nachgewiesenen Übersetzungsfehler; Gruppen dürfen sich überschneiden. CI testet alle zehn gepinnten AddOn-Quellen.
- Erste reproduzierbare Messung: 11.304 Literalpools / 35.203 Einträge (neun Klassen plus RPChatMod), 74 nicht sichtbare Sprachpool-Gruppen, 565 Anzahlunterschiede, eine Dublettengruppe im selben Pool (JaegerRP enUS Ambient/CAMP), 33 Wiederverwendungen über erkannte RP-Schlüssel, 1.370 sonstige Poolpfad-Gruppen, acht AddOn-übergreifende Gruppen. Die 12 Sprachpool-Gruppen der Klassen allein verteilen sich auf JaegerRP (6), PaladinRP (5), HexerRP (1); 62 zusätzliche Gruppen entfallen auf RPChatMod. Die Zahlen sind keine automatische Fehler- oder Löschliste.

## Historischer Quellstand: APP_VERSION 1.7.0 (unveröffentlicht)

- Neue schreibgeschützte **Projekt → Textinventur…** für alle neun Klassen-AddOns. Übersicht der geladenen Literal-Pools und Einträge je Sprache, Schlüsselklassifizierung und Registry-IDs, sichtbare Textsprachen, nicht geladene bzw. nicht sichtbare Sprachen, Filter nach Klasse/Schlüssel/Kategorie/ID/Registry sowie CSV-Export der gefilterten Schlüssel. Ungespeicherte Textänderungen sind enthalten, ohne Quelldateien zu verändern. Quelltextassoziationen zählen Original-Listen (inklusive Erweiterungen) und keine Lua-Laufzeitpools; fehlende Sichtbarkeit ist ein Prüfhinweis, kein Live-Befund. Die separate Lua-Inventur in RPAddOns bleibt für Laufzeitdaten zuständig. `RECKLESS_SWINGS` (1329555) ist als aktives Talent klassifiziert; RPChatMod 0.7.4, KriegerRP 0.2.1, Registry-Fixture 1.517 IDs / 460 Klassenfamilien. Alle neun gepinnten Klassen in DE/EN/FR als CI-Fixture; keine Chat-, Installations- oder Makroautomatik geändert.

## Historischer Quellstand: APP_VERSION 1.6.1 (unveröffentlicht)

- Ergebnis des Magier-Zauberaudits: `DETECT_MAGIC` und `FROST_BLAST` sind historisch/entfernt; `FELFIRE` und `PORTAL_DALARAN` haben keinen bestätigten Spieler-Lernweg. Diese vier Textschlüssel bleiben sicht- und als „Nur RP kopieren“ verwendbar, /cast-Erstellung und -Export sind gesperrt. `PORTAL`, `TELEPORT` und `CREATE_MANA_GEM` sind Sammelpools; bereits vorhandene manuelle Zuordnungen bleiben kompatibel, konkrete Orts-/Edelsteinzauber sind vorzuziehen. `ARCANE_WRATH` ist ein aktives Talent, `COMPREHEND_SCROLL` eine aktive Hilfsfähigkeit. Kuh-Verwandlung ist im Datensatz, der Lernweg aber noch nicht live bestätigt. Schwein und Schildkröte werden getrennt über die lokale Registry erkannt. Keine automatische Migration von gespeicherten Zuordnungen. CI-Fixtures: RPChatMod 0.7.3 (1.516 IDs) und MagierRP 0.2.1 (61 registrierte Familien mit DE/EN/FR-Basispools). Die Client-Zaubernamen und Ingame-Erlernbarkeit bleiben manuell zu prüfen.

## Historischer Quellstand: APP_VERSION 1.6.0 (unveröffentlicht)

- Gemeinsame, klassenbezogene Schlüsselklassifizierung für Zauber-Manager und spätere Textinventur. Geprüfte Kategorien: registrierter Spielerzauber, aktives Talent, passiv, ausgelöster Effekt, Begleiterfähigkeit, Hilfsaktion, Kompatibilitätsalias, historischer/ungeprüfter Textpool und reine RP-Aktion. Die Oberfläche zeigt Kategorie und Begründung auch ohne lokale Registry. Bestehende Cast-Sperren bleiben aktiv; bestätigte Begleiter-/Erzählaktionen werden zusätzlich aus Cast-Makros ausgeschlossen, bleiben aber als Textschlüssel sichtbar. „Nur RP kopieren“ erzeugt ausschließlich den registrierten Slash-Befehl, ohne Zaubernamen und /cast. Historische und unbekannte manuelle Zuordnungen bleiben mit Prüfhinweis möglich. Bereits gespeicherte Zuordnungen werden nicht umgeschrieben oder gelöscht; blockierte Cast-Exporte melden einen Fehler. Keine neuen IDs, kein Lua-Ausführen, keine WoW-Änderungen. Registry-Fixierung der Editor-CI auf RPChatMod 0.7.2 (1.509 IDs). Windows-GUI und Ingame-Abnahme offen.
- Regressionen für klassenbezogene Kategorien, Aliasauflösung, Registry-Konflikte, RP-only-Kopieren und unveränderte gespeicherte Schlüssel.

## Historischer Quellstand: APP_VERSION 1.5.1 (unveröffentlicht)

- Die im PaladinRP-Laufzeitcode definierten Altbefehle `HAMMER` (Hammer des Zorns, nicht Hammer der Gerechtigkeit) und `JUDGMENT` (Richturteil) werden bei vorhandenen, nichtleeren Basis-Textpools im manuellen Zauber-Manager erkannt. Registry-Filter bleiben kanonisch; Vorschau und Quellansicht verweisen auf den Originalschlüssel. Gespeicherte Altmakros werden unverändert exportiert. Keine neuen IDs, keine doppelten Textpools, keine Änderungen am WoW-Client.
- Regressionen für alle drei Sprachen, falsche Quellen, leere Pools und den kanonischen Registry-Filter. Windows-/Ingame-Abnahme offen.

## Historischer Quellstand: APP_VERSION 1.5.0 (unveröffentlicht)

- Geprüfte Quellpfad-Zuordnungen verbinden Basis- und ausgewählte Erweiterungspools mit RP-Schlüsseln. Suche und Baum zeigen den zugeordneten Schlüssel, der Zauber-Manager zeigt Anzahl und detaillierte Quellpfade. Der vorhandene literale Paladin-Alias Seals.SEAL_OF_WISDOM = Seals.WISDOM wird an der Original-Liste erkannt, getrennt von Blessings.WISDOM. Keine zweite editierbare Alias-Kopie. Druiden-Gestaltentabellen forms werden zusätzlich erkannt. Unbekannte Zuordnungen bleiben reine Quellpools; keine Ausführung von Lua, keine automatische Makrofreigabe durch Erweiterungstexte, keine Änderung an gespeicherten Zuordnungen. Die Zuordnung ist eine konservative Quelltext-Interpretation und kein vollständiges Laufzeitmodell. Windows-GUI und Ingame-Abnahme offen.

## Historischer Quellstand: APP_VERSION 1.4.0 (unveröffentlicht)

- Erweiterungstexte werden als getrennte, bearbeitbare Quellpools angezeigt. Unterstützt sind ausgewählte lokale literale Datentabellen (u. a. individual, remaining, racialHunts, voices, ambientVoices) und eigenständige add/append/extend-Aufrufe mit deklariertem root/locale-Alias. Expansion.lua ist nicht mehr pauschal ausgeschlossen. Filter „Erweiterungen (Quelltext)“; Datei und Quellpfad bleiben sichtbar. Kein Lua wird ausgeführt. Mehrdeutige wiederholte Quellpfade, gemischte Ausdrücke und nicht unterstützte Formen bleiben unberührt. Es gibt keine automatische Zusammenführung mit Basispools, keine vollständige Laufzeitinventur und keine Änderung der Makro-Registry. Sprachvergleich arbeitet mit gleichen Quellpfaden; Übersetzungen sind weiterhin manuell zuzuordnen. Bestehende Sicherungs- und Änderungsprüfungen gelten. Windows-GUI und Ingame-Abnahme offen.

## Historischer Quellstand: APP_VERSION 1.3.0 (unveröffentlicht)

- Lokale, literal geparste SpellRegistry mit Klassenfamilien, Rängen, Varianten, Textsprachen, fehlenden Editor-Pools und optionalem Registry-Filter.
- Manuelle Zuordnungen bleiben kompatibel; ungültige Registry führt zu sichtbarem Hinweis statt automatischer Änderung. Cast-Sperren bleiben aktiv.
- Klassensammlung aus gespeicherten Zuordnungen in getrennten Makroblöcken kopieren. Keine automatischen Zaubernamen oder Client-Aktionen.
- Version und Setup-Vorgabe aktualisiert; Tests einschließlich gepinnter Originalregistry. GUI- und Ingame-Abnahme offen.

## Historischer Quellstand: APP_VERSION 1.2.0 (unveröffentlicht)

- SchurkenRP und SchamanenRP in den vertrauenswürdigen Katalog aufgenommen: Anwenderverwaltung, Erstinstallation, Versionsprüfung und Updates nutzen die bestehende sichere Pipeline.
- Makro-Befehle /srp und /shrp; passive, handwerkliche und nicht eindeutig als Cast bestätigte Schlüssel bleiben manuelle RP-Texte. Dynamische Erkennung und dreisprachige Editierbarkeit mit Offline-Tests abgedeckt.
- Version, Setup-Versionsvorgabe und Handbuch synchronisiert. Installer-Artefakte werden durch den vorhandenen Windows-Workflow neu gebaut; keine automatische Release-Veröffentlichung. Live-Client, Windows-GUI und Registry-ID-Import bleiben offen.

## Historischer Quellstand: APP_VERSION 1.1.0 (unveröffentlicht)

- Konsistente GitHub-Updates: keine Installation mit nicht freigegebenen erforderlichen Runtime-Dateien; neue TOC und Programmdateien bleiben zusammen.
- Lokale SHA-256-Originalreferenz nach erfolgreicher Installation; unveränderte Originaldateien werden beim nächsten bestätigten Update übernommen. Unbekannte oder lokal veränderte Dateien bleiben geschützt.
- Reparatur bei gleicher TOC-Version, lokale Integritätsanzeige, Auswahl aller erforderlichen Dateien, Development als expliziter GUI-Standard. Stable bleibt wählbar.
- Vollständige Sicherung und Rollback inklusive Originalreferenz; SavedVariables unverändert. Keine automatische Textzusammenführung. Neuer Windows-Installer noch nicht gebaut.

## Historischer Quellstand: APP_VERSION 1.0.0

- GitHub-Updates übernehmen nach Vorschau/Bestätigung die vollständige neue AddOn-TOC (Version und Lua-Ladereihenfolge) und passen nur `## Interface:` ans WoW-Profil an. Reine TOC-Updates werden erkannt, selbst wenn alle Lua-Dateien bereits vorhanden sind. Der Schutz bestehender Lua-Dateien und Backup/Rollback bleiben erhalten. Regressionstests für TOC-only-Updates, Datei-/Benutzertextschutz und No-op ergänzt.

- Der Zauber-Manager erkennt nun auch `SlashCmdList.NAME`-Registrierungen (JaegerRP, HexerRP, DruidenRP) neben `SlashCmdList["NAME"]`. Die Prüfung ignoriert Kommentare und Zeichenketten; Regressionstests für beide Schreibweisen ergänzt.

- PriesterRP im vertrauenswürdigen Katalog und Makro-Manager vorbereitet (`PRIEST`, `/prrp`). Der GitHub-Download nutzt das eigenständige Repository `Deathby-Snusnu/PriesterRP`. `LIGHTWELL_RENEW` ist bewusst als nicht direkt wirkbarer Makro-Schlüssel gesperrt.
- UI-Dialoge zeigen mehrzeilige Meldungen wieder mit echten Zeilenumbrüchen: Bestätigung des AddOn-Downloads und Warnungen zu ungültigen Übersetzungen. Ein AST-basierter Regressionstest prüft sichtbare Qt-Texte auf versehentlich verdoppelte Escape-Sequenzen.
- KriegerRP als vertrauenswürdige `WARRIOR`-Klassenquelle `Deathby-Snusnu/KriegerRP` in den AddOn-Katalog aufgenommen.
- Der bestehende geschützte Download-, Prüf- und Bestandschutz-Ablauf gilt nach dem Merge des KriegerRP-Repositories auch für das neue AddOn. Katalog-Regressionstest hinzugefügt.
- Der Makro-Generator lehnt passive oder nicht eigenständig wirkbare KriegerRP-Schlüssel wie `TACTICAL_MASTERY` und `DEVASTATE` ausdrücklich ab.

GitHub veröffentlichte zuletzt `v0.2.2` am 28.10.2026. Der Quellstand
dieses Tags und der veröffentlichte Installer weisen intern noch `0.2.1`
aus. Vorhandene Build-Metadaten und Installer bleiben bis zu einem neuen
Build dem älteren Stand zugeordnet.

- Der mitgelieferte AddOn-Katalog enthält MagierRP neben den sechs bisherigen
  AddOns. Fehlende AddOns werden im Anwenderdialog ausdrücklich ausgewählt.
- Titel und Info-Dialog verwenden dieselbe Quellversion.
- Der Paladin-Zauber-Manager bildet GreaterBlessings-Basisschlüssel auf die
  benötigten `GREATER_`-Aufrufschlüssel ab.
- Die lokale AddOn-Übersicht und Versionsprüfung akzeptieren nur eindeutige
  AddOn-IDs aus dem vertrauenswürdigen Katalog.
- Abweichende bestehende Dateien bleiben beim GitHub-Update standardmäßig
  geschützt und können einzeln zur Ersetzung freigegeben werden.
- Der Zauber-Manager berücksichtigt unterstützte Paladin-Segen, Auren,
  Siegel und Fähigkeiten und bildet große Segen auf passende `GREATER_`-
  Aufrufschlüssel ab. MagierRP ist kein Makro-Manager-Ziel.
- Der EXE-Build ermittelt Version und Commit-ID und verlangt eine
  Git-Arbeitskopie ohne Änderungen an verfolgten Dateien.
- Nach `v0.2.2` wurde MagierRP in den vertrauenswürdigen AddOn-Katalog
  aufgenommen; der AddOn-Generator wurde entfernt und seine Magier-
  Textquellen werden im MagierRP-Projekt gepflegt.
- GitHub-API-Anfragen laufen über einen gemeinsamen Request-Manager mit
  Cache, Warteschlange und Rate-Limit-Wiederholungen.
- README, Handbuch und Feature-Anleitungen an den aktuellen Quellstand
  angepasst; historische Einträge bleiben erhalten.

## [0.2.2] - 2026-10-28

### AddOn-Verwaltung

- Geführte Updates bestehender AddOns mit Vorschau und Bestandsschutz
  ergänzt.

### MagierRP

- MagierRP-Unterstützung mit 28 Zaubern, drei Sprachen und dem Befehl
  `/mrp list` ergänzt.

## [0.2.1] - 2026-10-27

### Windows-Paket

- Windows-Build und Installer verwenden nachvollziehbare Versions- und
  Commit-Metadaten; die Build-Vorbereitung und Installationsprüfung wurden
  erweitert.

## [0.2.0] - 2026-10-26

### AddOn-Verwaltung und Installation

- Anwenderdialog für erkannte WoW-Installationen, lokale AddOn-Versionen,
  Interface-Profile und GitHub-Versionsprüfungen erweitert.
- Unterstützte AddOns werden anhand eines gepflegten Katalogs gefunden und
  mit ihren Anzeigenamen dargestellt; interne AddOn-IDs bleiben für Aktionen
  maßgeblich.
- Öffentliche GitHub-Repositories können ohne Token geprüft und bereitgestellt
  werden; optionale `GH_TOKEN`- und `GITHUB_TOKEN`-Variablen ermöglichen
  authentifizierte Zugriffe.
- Release-Metadaten und Archive öffentlicher Repositories werden direkt über
  HTTPS abgerufen. Dafür sind weder GitHub-CLI noch Konto erforderlich;
  Downloads werden vor der Installationsvorschau temporär bereitgestellt.
- Geprüfte Pakete lassen sich nach Vorschau und ausdrücklicher Bestätigung
  installieren. Vorhandene Dateien bleiben standardmäßig geschützt; Sicherungen
  und Rücknahme bei Installationsfehlern sind Bestandteil des Ablaufs.
- Fehlende bekannte RP-AddOns können gesammelt vorbereitet und nach gemeinsamer
  Vorschau installiert werden.

### Windows-Paket und Batch-Starter

- `build_exe.bat` erstellt mit PyInstaller eine einzelne Windows-EXE samt
  Python, Qt und eingebettetem Handbuch.
- Build-Abhängigkeiten separat in `requirements-build.txt`; Projektdateien
  und Backups bleiben extern bearbeitbar.
- Im vollständigen Entwicklungsprojekt starten die Batch-Starter den
  aktuellen Python-Quellstand. Außerhalb davon bevorzugen sie eine vorhandene
  EXE.

### Dokumentation

- README und Handbuch auf den dokumentierten Anwendungsstand 0.2.0 abgestimmt.
- Projektlokale Installation, pytest-Aufruf, Variantenwahl, Manager-Grenzen,
  Modulaufgaben und getrennte Projektregister dokumentiert.
- Historische Funktionsbeschreibungen von der aktuellen Bedienung getrennt.

## [0.1.16] – Strukturen im Arbeitsassistenten

- Integrierter fünfter Schritt zum Erstellen von Rassen, Klassen und
  RP-Zauberschlüsseln.
- Vorschau, Validierung, Vorabtest auf Dateikopien und ausdrückliche
  Schreibfreigabe.
- Bestehende Schlüsselanlage und Rassen-/Klassenregistrierung wiederverwendet.
- Tests und Dokumentation ergänzt; AddOn-Spielerkennung bleibt unverändert.

## [0.1.15] – Integrierter Arbeitsassistent

- F2 öffnet einen breiten Arbeitsdialog mit Schrittliste links und Editor
  rechts.
- Deutsches Original bearbeiten, Übersetzungen manuell oder mit OpenAI
  vorbereiten und einzeln freigeben.
- Optionale RP-Übersetzung über die OpenAI Responses API mit Schutz für
  Platzhalter und `/me`-Markierungen; API-Schlüssel bleiben im Speicher.
- Gesamtvorschau und Validierung vor dem expliziten Speichern mit Backups.
- Alter Navigations-Wizard bleibt separat erreichbar.
- Tests und Handbuch ergänzt; neue Schlüssel weiterhin über die bestehenden
  Manager.

## [0.1.14] – Geführter Workflow-Assistent

- Optionaler Wizard unter Hilfe → Workflow-Assistent (F2).
- Vier geführte Einstiege: Text bearbeiten, Zauber ergänzen,
  KI-Übersetzung, Projektprüfung.
- Kontextprüfung auf geöffnetes Projekt, gewählten Textpool und
  deDE-Ausgangszeile.
- Keine automatischen Schreibvorgänge oder API-Aufrufe; vorhandene Werkzeuge
  bleiben zuständig.
- Dokumentation und Tests der Voraussetzungen ergänzt.

## [0.1.13] – Klassische Desktopnavigation

- Menüleiste Datei / Bearbeiten / Projekt / Übersetzungen / Ansicht / Hilfe.
- Kompakte Symbolleiste für oft verwendete Aktionen und einheitliche
  Tastenkürzel.
- Dauerhafte Statusfelder für Projekt, Navigationssprache, Textauswahl und
  offene Änderungen.
- Bestehende Bearbeitungsfunktionen erhalten; Workflow-Assistent folgt später.
- Dokumentation entsprechend ergänzt.

## [0.1.12]

- Kontextbezogenes **Schlüssel löschen** mit Vorschau für alle vorhandenen
  Sprachen, Sicherheitsdialog und Backups.
- Entfernt den vollständigen ausgewählten RP-Schlüssel, bewahrt Geschwister-
  und Elternzweige.
- Mehrdateien-Vorabprüfung und Regressionstests für alle fünf
  RP-AddOn-Strukturen.
- Handbuch, README und Tooltips ergänzt.

## [0.1.11]

- `Ambient.lua` und `AmbientRacial.lua` in JaegerRP, PaladinRP und DruidenRP
  ergänzt.
- Die Textverwaltung erkennt diese Tabellen als Textpools; rassenspezifische
  Pools lassen sich nach Textart und Rasse auswählen.
- `*Handlungen*` werden als `/me` ausgegeben.

## [0.1.10]

### Behoben

- Sprachvergleich: Sprachsegment in Lua-Pool-Schlüsseln wird beim Zugriff auf
  DE/EN/FR korrekt angepasst.
- Übersetzungsgruppen erhalten sprachübergreifende IDs; bestehende JSON-IDs
  werden beim Laden migriert.
- Speichern in fremden Sprachspalten verwendet nun den richtigen Lua-Schlüssel.

## [0.1.9] - 2026-10-19

### Geändert

- Sprachvarianten per Dropdown mit Textvorschau statt Zeilennummern wählen.
- Korrektur: Die Sprach-Editoren bearbeiten jetzt tatsächlich die
  ausgewählte Variante.
- Explizite Sprachwahl, Mindestanzahl zwei Sprachen, Konfliktprüfung vor Änderung.
- Hilfe, README und Startskript aktualisiert.

## [0.1.8] - 2026-10-19

### Rassen- und Klassenverwaltung

- Rassen- und Klassen-Manager mit Name, ID, Sprachstil und Projektregister.
- Optionale Lua-Textzweige in vorhandenen `Racial.lua`- und `Classes.lua`-Dateien,
  mit Vorabprüfung und Backups.
- Tooltips, Hilfetexte, Dokumentation und zusätzliche Tests.
- Keine Änderung der AddOn-Laufzeit oder der vom Spiel unterstützten Rassen/Klassen.

### Verbesserte Einrichtung

- `Start.bat` richtet `.venv` bei Bedarf ein, aktiviert sie,
  prüft/installiert `requirements.txt` und startet die Anwendung.
- `start_windows.bat` bleibt als Alias erhalten.
- README und Handbuch um Einrichtung und Fehlersuche erweitert.

## [0.1.7]

### Zauberverwaltung

- Zauber-Manager mit vorhandenen RP-Schlüsseln, Zuordnung lokalisierter
  Zaubernamen und Makro-Vorschau.
- Projektbezogene JSON-Speicherung samt Backup, Hilfetexte und Tests.
- Keine automatische Cast-/Spell-ID-Erkennung oder Änderung an AddOn-Core-Dateien.

## [0.1.6] - 2026-10-19

### Schlüsselanlage

- Dialog zum Anlegen neuer Rassen-, Klassen-, Rassen-Klassen- und allgemeiner
  Text-/Zauberschlüssel.
- Neue Schlüssel in den vorhandenen DE/EN/FR-Lua-Textdateien, mit Prüfung
  gegen doppelte und ungültige Namen.
- Unterstützt direkte Textlisten und `ziel`/`gruppe`-Tabellen anhand des bestehenden Dateischemas.
- Testlauf an temporären Kopien, Sicherungen vor Schreibvorgängen, neu geladene Textpools nach Erstellung.
- Tooltips, README und Handbuch erweitert.

## [0.1.5] - 2026-10-19

### Filter und Dokumentation

- Filter für Textart und Rasse sowie Tooltip-Ergänzungen.
- Anleitung für HexerRP-Rassentexte erweitert.

## [0.1.4] - 2026-10-18

### Übersetzungsgruppen

- Explizite Übersetzungsgruppen für beliebige Zeilenindizes in drei Sprachen.
- Separates, versioniertes JSON-Speicherformat mit optionalem Backup.
- Verknüpfungsanzeige, Zuordnen und Lösen; neue Tooltips und Hilfe.
- Keine automatische Übersetzung oder semantische Vermutung.

## [0.1.3] - 2026-10-18

### Vergleichsansicht

- Bearbeitbarer dreispaltiger Vergleich deDE/enUS/frFR pro Textzeile.
- Integrierte Hilfe mit F1, Menü und Tooltips.
- README aktualisiert und ausführliches HANDBUCH.md ergänzt.
- Keine Veränderung der konservativen Lua-Speicherlogik aus 0.1.2.

## [0.1.2]

### Kompatibilität

- Kompatibilitätsanpassung und Speichern nur bei echten Änderungen.
