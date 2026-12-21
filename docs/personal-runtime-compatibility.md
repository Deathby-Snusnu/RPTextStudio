# Persönliche Ambient-/MusicRP-Kompatibilität (RPTextStudio 2.4.0)

Diese Seite dokumentiert die geprüfte Runtime-Baseline unabhängig vom zentralen GitHub-Issue.
Die Kategorien im Editor sind eine bewusst versionierte Auswahlhilfe für die neun
Klassen-AddOns, keine dynamische Auswertung oder Ausführung fremder Lua-Dateien im
installierten Editor. Sie werden gegen echte Lua-Runtimes in CI getestet.

| Klasse | Geprüfte Version und Commit | Ambient-Auswahlpfad | MusicRP-Auswahlpfad |
| --- | --- | --- | --- |
| JaegerRP | [0.7.5 · 8324dd03190f](https://github.com/Deathby-Snusnu/JaegerRP/commit/8324dd03190f17d5911114dc68035481fdddfe44) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/JaegerRP/blob/8324dd03190f17d5911114dc68035481fdddfe44/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/JaegerRP/blob/8324dd03190f17d5911114dc68035481fdddfe44/music/MusicRP.lua) |
| PaladinRP | [0.9.5 · 8c1b76ea964f](https://github.com/Deathby-Snusnu/PaladinRP/commit/8c1b76ea964f8ee41e588eae339c183c9857b027) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/PaladinRP/blob/8c1b76ea964f8ee41e588eae339c183c9857b027/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/PaladinRP/blob/8c1b76ea964f8ee41e588eae339c183c9857b027/music/MusicRP.lua) |
| DruidenRP | [0.5.6 · 56f57f4fed54](https://github.com/Deathby-Snusnu/DruidenRP/commit/56f57f4fed543f40216a307a07eac6b1610346bd) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/DruidenRP/blob/56f57f4fed543f40216a307a07eac6b1610346bd/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/DruidenRP/blob/56f57f4fed543f40216a307a07eac6b1610346bd/music/MusicRP.lua) |
| HexerRP | [0.7.5 · 731798f7cb6c](https://github.com/Deathby-Snusnu/HexerRP/commit/731798f7cb6c185ff0bed13a6a17464e4e7014e1) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/HexerRP/blob/731798f7cb6c185ff0bed13a6a17464e4e7014e1/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/HexerRP/blob/731798f7cb6c185ff0bed13a6a17464e4e7014e1/music/MusicRP.lua) |
| MagierRP | [0.2.6 · f09e468dba05](https://github.com/Deathby-Snusnu/MagierRP/commit/f09e468dba05a4ca57c8a5f67a2c1a1ac076e1e3) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/MagierRP/blob/f09e468dba05a4ca57c8a5f67a2c1a1ac076e1e3/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/MagierRP/blob/f09e468dba05a4ca57c8a5f67a2c1a1ac076e1e3/music/MusicRP.lua) |
| KriegerRP | [0.2.6 · 0767dd363312](https://github.com/Deathby-Snusnu/KriegerRP/commit/0767dd36331299d9d4583a37190a8de4afa391a8) | [core/Text.lua](https://github.com/Deathby-Snusnu/KriegerRP/blob/0767dd36331299d9d4583a37190a8de4afa391a8/core/Text.lua) | [core/Music.lua](https://github.com/Deathby-Snusnu/KriegerRP/blob/0767dd36331299d9d4583a37190a8de4afa391a8/core/Music.lua) |
| PriesterRP | [0.2.6 · 89af79554513](https://github.com/Deathby-Snusnu/PriesterRP/commit/89af79554513647e69f3a44dfcc9bae2a729769a) | [core/Text.lua](https://github.com/Deathby-Snusnu/PriesterRP/blob/89af79554513647e69f3a44dfcc9bae2a729769a/core/Text.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/PriesterRP/blob/89af79554513647e69f3a44dfcc9bae2a729769a/music/MusicRP.lua) |
| SchurkenRP | [0.2.5 · 7457e17e2f65](https://github.com/Deathby-Snusnu/SchurkenRP/commit/7457e17e2f653f4446a84554b434a8f2bfe83ec5) | [core/Text.lua](https://github.com/Deathby-Snusnu/SchurkenRP/blob/7457e17e2f653f4446a84554b434a8f2bfe83ec5/core/Text.lua) | [core/Music.lua](https://github.com/Deathby-Snusnu/SchurkenRP/blob/7457e17e2f653f4446a84554b434a8f2bfe83ec5/core/Music.lua) |
| SchamanenRP | [0.2.5 · 6a66b32ab85c](https://github.com/Deathby-Snusnu/SchamanenRP/commit/6a66b32ab85c0394d9cca1750ba17871f027e66f) | [core/Text.lua](https://github.com/Deathby-Snusnu/SchamanenRP/blob/6a66b32ab85c0394d9cca1750ba17871f027e66f/core/Text.lua) | [core/Music.lua](https://github.com/Deathby-Snusnu/SchamanenRP/blob/6a66b32ab85c0394d9cca1750ba17871f027e66f/core/Music.lua) |

## Aus dem Runtime-Code abgeleiteter Vertrag

| AddOn | Zusätzlich zu AMBIENT_DEFAULT geplante Kategorien |
| --- | --- |
| JaegerRP | PET, WEAPON, TRACKING, CAMP, WILDERNESS, WEATHER, PROVISIONS, TROPHY, BOW, FIREARM, WATCH, TRAVEL |
| PaladinRP | PRAYER, OATH, REFLECTION, VIGIL, BLESSING |
| DruidenRP | NATURE, BALANCE, DREAM, SHAPESHIFT, SPIRITS |
| HexerRP | MURMUR, DISTURBED, OUTBURST, DEMONIC_WHISPER, DEMONIC_SAY, DEMONIC_YELL |
| MagierRP, KriegerRP, PriesterRP, SchurkenRP, SchamanenRP | Keine zusätzlichen geplanten Kategorien |

- Ambient ruft den persönlichen Selektor ohne Ziel auf. Nur HexerRP reicht den
  über `GetDemonName()` aufgelösten Begleiter weiter. Daher sind alle Ambient-Pools
  zielunabhängig; `%p` ist für HexerRP bei vorhandenem Dämon möglich.
- Bei den acht übrigen MusicRP-Selektoren lautet der Aufruf
  `GetLocalizedPersonalText("MUSIC_" .. key)`; es wird weder Ziel noch Begleiter
  übergeben. HexerRP übergibt zusätzlich Ziel und Dämon, wie in den oben verlinkten
  Quelldateien zu sehen ist. Fehlende Namen führen bei ziel-/begleitergebundenen
  Zeilen zum Standard-Fallback. Gruppenkontexte bleiben im Editor zielunabhängig.
- HexerRP verwendet die allgemeine Ambient-Auswahl nicht als Rückfall für
  `DEMONIC_*`; die expliziten Kategorien und deren Kanalwahl bleiben getrennt.
- Die Regeln gelten für die automatische Sonderauswahl dieser Baseline. Andere
  Eingabe-/Aufrufpfade, alte Klassenstände und zukünftige Versionen sind damit
  nicht pauschal bestätigt; insbesondere bleibt die echte WoW-Client-Abnahme offen.
- `RPChatMod` besitzt in diesem Umfang keinen Klassen-Ambient-/MusicRP-Selektor.

## Reproduzierbarer Test

Der Workflow `Personal runtime compatibility` checkt jede der neun Klassen
in der oben dokumentierten Revision aus. Er verifiziert den Commit und führt
den Python-Treiber `tests/check_personal_runtime.py` mit Lua 5.4 aus.
Der Treiber übernimmt die angebotenen Schlüssel und die Editor-Validierung
aus dem aktuellen Python-Code. Der Lua-Probe beobachtet die echten
`QueueAmbient`-/`FlushPendingAmbient`-/Textselektor-Aufrufe über alle 100
Zufallswerte unter WoW-API-Mocks und vergleicht die beobachteten Kategorien,
Platzhalterentscheidung und Standard-Rückfälle. Er prüft für HexerRP
zusätzlich die tatsächliche Zaubertext-Auswahl mit Ziel und Dämon,
fehlende/geheime Namen sowie die Kanalparameter der expliziten dämonischen
Kategorien. Der simulierte Ausgabeweg sendet keinen echten Chattext.
Danach läuft der upstream-eigene `tests/test_personal_locale.lua`.

Beispiel mit lokalem, verifiziertem Checkout:

```sh
python tests/check_personal_runtime.py --addon HexerRP --runtime /pfad/zu/HexerRP
```

Der explizite Test schlägt bei fehlendem Checkout oder Lua fehl, statt die
Kompatibilität stillschweigend anzunehmen. Bei Änderungen der Klassen-Runtimes
müssen die dokumentierten Referenzen, Workflow-Pins und ggf. die Auswahlregeln
gemeinsam aktualisiert und erneut geprüft werden. Der Test ersetzt keine
menschliche Abnahme im tatsächlichen Spielclient.
