# Persönliche Ambient-/MusicRP-Kompatibilität (RPTextStudio 2.5.0)

Diese Seite dokumentiert die geprüfte Runtime-Baseline unabhängig vom zentralen GitHub-Issue.
Die Kategorien im Editor sind eine bewusst versionierte Auswahlhilfe für die neun
Klassen-AddOns, keine dynamische Auswertung oder Ausführung fremder Lua-Dateien im
installierten Editor. Sie werden gegen echte Lua-Runtimes in CI getestet.

| Klasse | Geprüfte Version und Commit | Ambient-Auswahlpfad | MusicRP-Auswahlpfad |
| --- | --- | --- | --- |
| JaegerRP | [0.7.6 · 11a6434fdb23](https://github.com/Deathby-Snusnu/JaegerRP/commit/11a6434fdb235a0cf9d10e49f10d242407541119) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/JaegerRP/blob/11a6434fdb235a0cf9d10e49f10d242407541119/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/JaegerRP/blob/11a6434fdb235a0cf9d10e49f10d242407541119/music/MusicRP.lua) |
| PaladinRP | [0.9.6 · 00d6573381d1](https://github.com/Deathby-Snusnu/PaladinRP/commit/00d6573381d1e8068b4c40e56bf2498bca74d8d8) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/PaladinRP/blob/00d6573381d1e8068b4c40e56bf2498bca74d8d8/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/PaladinRP/blob/00d6573381d1e8068b4c40e56bf2498bca74d8d8/music/MusicRP.lua) |
| DruidenRP | [0.5.7 · 297ae5162117](https://github.com/Deathby-Snusnu/DruidenRP/commit/297ae51621171d861815f553a477953bffd9d785) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/DruidenRP/blob/297ae51621171d861815f553a477953bffd9d785/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/DruidenRP/blob/297ae51621171d861815f553a477953bffd9d785/music/MusicRP.lua) |
| HexerRP | [0.7.6 · ee371cbcf6e4](https://github.com/Deathby-Snusnu/HexerRP/commit/ee371cbcf6e40ad33c22b4e0fc63f523fc5c3a10) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/HexerRP/blob/ee371cbcf6e40ad33c22b4e0fc63f523fc5c3a10/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/HexerRP/blob/ee371cbcf6e40ad33c22b4e0fc63f523fc5c3a10/music/MusicRP.lua) |
| MagierRP | [0.2.7 · d5f25e36c2b6](https://github.com/Deathby-Snusnu/MagierRP/commit/d5f25e36c2b63c9c969d22880df04c997df19995) | [core/Ambient.lua](https://github.com/Deathby-Snusnu/MagierRP/blob/d5f25e36c2b63c9c969d22880df04c997df19995/core/Ambient.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/MagierRP/blob/d5f25e36c2b63c9c969d22880df04c997df19995/music/MusicRP.lua) |
| KriegerRP | [0.2.7 · 38457e854734](https://github.com/Deathby-Snusnu/KriegerRP/commit/38457e8547341fd8c2fea84d6274bc15dd5c197c) | [core/Text.lua](https://github.com/Deathby-Snusnu/KriegerRP/blob/38457e8547341fd8c2fea84d6274bc15dd5c197c/core/Text.lua) | [core/Music.lua](https://github.com/Deathby-Snusnu/KriegerRP/blob/38457e8547341fd8c2fea84d6274bc15dd5c197c/core/Music.lua) |
| PriesterRP | [0.2.7 · cf13110e9023](https://github.com/Deathby-Snusnu/PriesterRP/commit/cf13110e902350e617ca0b028e82c091097d328e) | [core/Text.lua](https://github.com/Deathby-Snusnu/PriesterRP/blob/cf13110e902350e617ca0b028e82c091097d328e/core/Text.lua) | [music/MusicRP.lua](https://github.com/Deathby-Snusnu/PriesterRP/blob/cf13110e902350e617ca0b028e82c091097d328e/music/MusicRP.lua) |
| SchurkenRP | [0.2.6 · 8cd81c6b6f1f](https://github.com/Deathby-Snusnu/SchurkenRP/commit/8cd81c6b6f1ffadabc1ab02921ea2e43b1bdaa76) | [core/Text.lua](https://github.com/Deathby-Snusnu/SchurkenRP/blob/8cd81c6b6f1ffadabc1ab02921ea2e43b1bdaa76/core/Text.lua) | [core/Music.lua](https://github.com/Deathby-Snusnu/SchurkenRP/blob/8cd81c6b6f1ffadabc1ab02921ea2e43b1bdaa76/core/Music.lua) |
| SchamanenRP | [0.2.6 · 07c4e7dde6ce](https://github.com/Deathby-Snusnu/SchamanenRP/commit/07c4e7dde6ce7c242eab2ce9564a27661c13b9ff) | [core/Text.lua](https://github.com/Deathby-Snusnu/SchamanenRP/blob/07c4e7dde6ce7c242eab2ce9564a27661c13b9ff/core/Text.lua) | [core/Music.lua](https://github.com/Deathby-Snusnu/SchamanenRP/blob/07c4e7dde6ce7c242eab2ce9564a27661c13b9ff/core/Music.lua) |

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

## Persönliche Textpriorität

Die gepinnten Hauptbranch-Revisionen enthalten jetzt auch persönliche
Textpriorität (0–100 je Charakter und AddOn). Der upstream-Vertragstest prüft
zusätzlich die gewichtete Wahl, Rückfälle und unveränderte MusicRP-Gates.
RPChatMod 0.7.9 unterstützt die Priorität für normale RP-Texte; es besitzt
keinen Klassen-Ambient-/MusicRP-Pfad und wird in seiner eigenen CI geprüft.
Die Priorität gilt stufenbezogen und ist keine garantierte Gesamt-Ausgabequote.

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
