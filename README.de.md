# GameSir Native Linux

> ⚠️ **PRE-ALPHA – experimentelle Software für erfahrene Linux-Nutzer.**
> Der Treiber kann Abstürze, Startprobleme und Datenverlust verursachen.
> Verwende ein Testsystem, das du wiederherstellen kannst.

[English](README.md) · **Deutsch**　|　[Downloads](#downloads) · [Einrichtung](#einrichtung) · [Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

Mit dem **GameSir G7 Pro** und seinem **2,4-GHz-USB-Empfänger** kannst du
unter Linux alle vier Zusatztasten getrennt nutzen, den Akkustand ablesen
und Bewegungssensoren und Vibration ausprobieren.

Das **GameSir Control Center** für CachyOS und Garuda Linux zeigt dir
beide Sticks live an. Im selben Fenster kannst du den Treiber einrichten,
die Tasten und Motoren testen oder die Kalibrierung starten.

![Vorschau der deutschen App mit Akkustand, beiden Stickpositionen, Funktionstests und Treiberverwaltung](docs/images/gamesir-alpha17-de.png)

*Die Abbildung zeigt die Oberfläche von alpha17 mit simulierten Eingaben.*

## Downloads

**[AppImage alpha32 herunterladen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.15/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32-x86_64.AppImage)** · [Prüfsummen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.15/SHA256SUMS) · [Alle Dateien und Versionshinweise](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.15)

Für **CachyOS und Garuda Linux auf x86-64**. Die AppImage enthält Treiber `-36`.
Prüfe vor dem ersten Start den [SHA-256-Wert](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_15.md#deutsch).

**Neu in alpha32** · Nach einem abgebrochenen Standby konnte der
GameSir-Dienst das Ausschalten oder den Neustart um 75 Sekunden verzögern.
Treiber `-36` erkennt jetzt, wenn der Empfänger am selben Anschluss von
`109c` auf `0575` gewechselt hat. Beim [Neustart mit dem roten G7 Pro](#was-wurde-geprüft)
stoppte der Dienst in rund einer Sekunde.

Nach dem erfolgreichen Start eines geprüften Updates öffnet ein unterstützter
Menüeintrag die aktuelle Version direkt über `~/Applications/GameSir-Control-Center.AppImage`.
Im Update-Ordner bleibt die letzte funktionierende Version erhalten.
[Welche Menüeinträge werden unterstützt?](docs/COMPACT_UPDATES.md#was-passiert-mit-meinem-menüeintrag)

| Version | Anleitung und ältere Downloads |
| --- | --- |
| Control Center alpha32 mit Treiber `-36` | [PRE-ALPHA.15](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.15) · [Einrichtung und Hilfe](docs/DESKTOP_SETUP.md#bedienung) |
| Control Center alpha31 mit Treiber `-35` | [PRE-ALPHA.14](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.14) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_14.md#deutsch) |
| Control Center alpha28 mit Treiber `-32` | [PRE-ALPHA.13](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.13) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_13.md#deutsch) |
| Control Center alpha27 mit Treiber `-32` | [PRE-ALPHA.12](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.12) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_12.md#deutsch) |
| Control Center alpha26 mit Treiber `-32` | [PRE-ALPHA.11](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.11) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_11.md#deutsch) |
| Control Center alpha25 mit Treiber `-31` | [PRE-ALPHA.10](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.10) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_10.md#deutsch) |
| Control Center alpha23 mit Treiber `-30` | [PRE-ALPHA.9](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.9) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_9.md#deutsch) |
| Control Center alpha21 mit Treiber `-28` | [PRE-ALPHA.8](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_8.md#deutsch) |
| Control Center alpha19 mit Treiber `-26` | [PRE-ALPHA.7](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md#deutsch) |
| Control Center alpha18 mit Treiber `-25` | [PRE-ALPHA.6](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.6) · [Frühere Version](docs/RELEASE_PRE_ALPHA_6.md#deutsch) |
| Älterer Treiber `-20.1` | [PRE-ALPHA.5](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.5) · [Manuelle Installation und Prüfung](docs/INSTALLATION.md) |
| Ältere Garuda-App `alpha2` | [PRE-ALPHA.4](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.4) · Die signierte Paketliste ist abgelaufen. |

**Du nutzt alpha25, alpha26, alpha27, alpha28 oder alpha31?** Öffne GameSir wie gewohnt.
Du kannst direkt zu alpha32 wechseln, auch wenn du eine Version
übersprungen hast. Standardmäßig prüft die App beim Start den signierten
Katalog und öffnet das Update nach der Prüfung automatisch. Du kannst
den Download abbrechen. Unter **Updates prüfen** kannst du das Update
auch manuell starten oder **Beim Start automatisch aktualisieren** abschalten.

**Du nutzt alpha24 oder eine ältere AppImage?** Schließe ein laufendes Update
zuerst ab. Lass den Treiber installiert und den Empfänger eingesteckt.
Lade alpha32 einmal selbst herunter, prüfe die Datei, lege sie in
`~/Applications` ab und passe den Menüeintrag an. Mit dem Wechsel von
alpha2 erhältst du auch den neuen [Schlüssel für Updates](docs/COMPACT_UPDATES.md#deutsch).

## Einrichtung

1. Schließe Spiele und andere Controller-Programme. Mach die AppImage ausführbar
   und öffne sie als normaler Benutzer auf dem Desktop.
2. Bei der Erstinstallation oder einem Treiberupdate erscheint die
   Systemabfrage. Gib dein Passwort nur dort ein. Die App richtet auch die
   Kalibrierungshilfe ein und erlaubt Programmen deines Kontos den Zugriff
   auf die vier Vibrationsmotoren.
3. Stecke bei der Erstinstallation den Empfänger ein. Schalte den Controller
   ein, bewege beide Sticks und prüfe die Anzeige. Du kannst die App danach
   schließen. Der Treiber läuft weiter.

| Dein Treiber | Beim Öffnen von alpha32 |
| --- | --- |
| Öffentliche `-20.1` | Falls **Reparieren** verfügbar ist, prüfe und bestätige den Wechsel. Der vollständige Test am Gerät steht noch aus. |
| Geprüfte lokale `-23` oder `-24` | Die App bietet `-36` automatisch an. Bei Bedarf bereitet sie das Update für den nächsten Systemstart vor. |
| Geprüfte Versionen `-25` bis `-30` | Die App bietet `-36` automatisch an. Die Verbindung kann kurz aussetzen. |
| Geprüfte `-31`, `-32` oder lokale `-33` und `-34` | Bestätige das Update auf `-36`. Die App aktualisiert bei Bedarf die Kalibrierungshilfe und eine vorhandene Steam-Integration. |
| Geprüfte `-35` | Bestätige das Update auf `-36`. Ist GameSir bei `109c/xpad` oder `106b/xpad` pausiert, wähle zuerst **Fortsetzen**. Öffne dann die App erneut oder wähle **Reparieren**. |
| Aktuelle `-36` | Teste Eingaben, pausiere den Treiber oder wähle **Reparieren** oder **Deinstallieren**. |

**Der Empfänger kann beim Update eingesteckt bleiben.** Einen angeforderten
Neustart führst du selbst aus. Melde dich nach einer Änderung der
Steam-Belegung einmal ab und wieder an. [Ablauf und Hilfe bei Problemen](docs/DESKTOP_SETUP.md)

### Empfängerstatus

Mit **Pausieren** übergibst du den Empfänger an den Xbox-Treiber `xpad`.
Er kann dabei seine USB-Kennung behalten. Mit **Fortsetzen** wechselst
du zurück zu GameSir.

- **Warte auf Controller** · Die App hat den Empfänger erkannt. Schalte den Controller ein.
- **Pausiert** · Die Pause bleibt nach einem Neustart erhalten. Wähle zum Spielen **Fortsetzen**.
- **Rückgabe läuft** · Der Dienst prüft die Rückkehr zum Standardtreiber. Lass den Empfänger eingesteckt.
- **Xbox-Treiber aktiv** oder **xpad aktiv · Testphase** · Prüfe die Eingaben. Bei `109c/xpad` und `106b/xpad` wähle vor einem Treiberupdate oder einer Reparatur **Fortsetzen**. Zum Deinstallieren muss die App bei diesen beiden Varianten **Xbox-Modus bestätigt** (`100a/xpad`) oder **Empfänger entfernt** anzeigen.
- **Xbox-Modus ausstehend** · Falls **GameSir wieder verbinden** angeboten wird, kannst du mit eingestecktem Empfänger zu GameSir zurückkehren. [Hinweise zur Wiederherstellung](docs/DESKTOP_SETUP.md#empfängerstatus)
- **Rückgabe fehlgeschlagen** · Die Rückkehr zum Standardtreiber ist unbestätigt. Folge den Hinweisen in der App und wähle **Status prüfen**. Ziehe den betroffenen Empfänger nur ab, wenn die App dich dazu auffordert. Lösche keine Zustandsdateien.
- **Empfängerstatus unklar** · Wähle **Status prüfen**. Änderungen bleiben bis zur Klärung gesperrt.

## Controller testen

- **Eingaben und Sticks** · Prüfe Tasten, Steuerkreuz, Trigger und beide Sticks.
  Die Live-Anzeige ändert keine Einstellungen. Die geführte Kalibrierung
  startest du ausdrücklich und bestätigst sie separat.
- **Zusatztasten** · Prüfe L4, R4, L5 und R5 einzeln. Öffne aus der App die
  Steam-Bibliothek und lege die Belegung pro Spiel in Steam Input fest.
- **Vibration** · Teste die beiden Griffe und beide Trigger einzeln.
  [Trigger-Effekte](docs/TRIGGER_BRIDGE.md) hängen vom jeweiligen Spiel ab.
- **Gyro testen** · Drehe den Controller und beobachte den Würfel.
  **Zentrieren** setzt nur die Ansicht zurück. Die Skalierung ist experimentell.
  [Steam Input oder Eden](docs/SDL_EDEN_GYRO.md) können Gyrodaten nutzen,
  auch wenn Steam null anzeigt.

## Was wurde geprüft?

| Gerät oder System | Stand der Tests |
| --- | --- |
| G7 Pro Sunset BLVD (`0924`) | Alle 50 Abfragen lieferten gültige Stick-, Trigger- und Gyrowerte. Die App zeigte den Akkustand an. |
| G7 Pro mit 2,4-GHz-Empfänger (`109c`) | Hauptgerät der Entwicklung. Kabel und Bluetooth sind noch nicht bestätigt. |
| G7 Pro Zenless Zone Zero Edition (`105e`) | Experimentell, bisher nur teilweise am Gerät getestet. |
| G7 Pro Dragon’s Dogma 2 Edition (`106b`) | M1 und Share sind getrennt. [Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2) ist geschlossen. Mit `-30` bestätigte tit4nnub am Gerät [den Dienstneustart und alle vier Motoren](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8008822967). [Die Rückgabe an den Standardtreiber kann noch scheitern](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8013802431). Für `-32` gibt es inzwischen einen [Hardwarebericht zum Dienststopp und zur Rückgabe](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8032370321). Der Test mit `-31`, die direkte Übergabe mit `-35` und die Stick-Kalibrierung wurden für diese Edition simuliert. |
| CachyOS 7.4.0-2, x86-64 | Beim Update mit alpha26 von `-31` auf `-32` wechselte der eingesteckte Sunset-Empfänger ohne Neustart von `xpad` zu `gs_native`. |
| Garuda-Linux-Desktop, x86-64 | Bisher nur isolierte Prüfungen. Eine Neuinstallation auf echter Hardware steht noch aus. |
| Gamescope und Gaming Mode | Richte den Treiber auf dem Desktop ein. Die [Gamescope-Anbindung](docs/STEAM_GAMESCOPE.md) ist optional. |

**Roter G7 Pro (`109c`) nach abgebrochenem Standby** · Auf CachyOS 7.4.0-4
blieb der Empfänger eingesteckt, der Controller war aus. Nach einem
USB-Reset meldete sich der Empfänger als `0575/usbhid`. Mit `-35` endete der
Dienst beim Ausschalten nach 75,195 s mit einem Fehler. Mit `-36` stoppte
er beim Neustart nach 1,046 s erfolgreich. Gemessen wurde jeweils nur der
Dienststopp. Was den Standby unterbrochen hat, ist weiterhin offen.

**Roter G7 Pro (`109c`) mit `-35`** · Auf CachyOS 7.4.0-4 gelang das Update
von `-34` mit eingestecktem Empfänger ohne Neustart. Im anschließenden
Test dauerte die Übergabe an `xpad` 1,24 s und der Wechsel zurück zu
GameSir 1,01 s. Beide Sticks, Trigger, das Steuerkreuz und Tasten lieferten
unter `xpad` Eingaben. Stick-Klicks wurden nicht erfasst. Zurück bei GameSir
waren alle 1.300 Abfragen in 65 Sekunden gültig. Für ZZZ, Sunset BLVD und
Dragon’s Dogma 2 haben wir diesen Wechsel mit `-35` simuliert.

**Sunset BLVD** · Die Sticks blieben während der Messung in derselben
Position. Der volle Bewegungsbereich, die Ausrichtung der Sensorachsen
und die Belegung der Zusatztasten sind am Gerät noch zu prüfen.
Stick-Kalibrierung, die vier Vibrationsmotoren und der Dienstneustart
wurden für diese Edition bisher nur simuliert. Auch den Dienstneustart
mit der ZZZ-Edition haben wir simuliert. [Testdetails](docs/RELEASE_AUDIT.md)

**Standardempfänger (`109c`) mit `-31`** · Beim PC-Neustart stoppte der Dienst
in 1,25 s, während der Empfänger auf den Controller wartete. 1,13 s nach
dem Erscheinen von `109c` waren Eingaben möglich.

Nach längeren Funkpausen oder erneutem Verbinden können Eingaben ausfallen.
Alpha32 unterstützt keine Firmware-Updates.

## Hilfe und Mitarbeit

[Wiederherstellung](docs/INSTALLATION.md#6-release-ownership-and-recover-safely) ·
[Vollständige Entfernung](docs/INSTALLATION.md#7-complete-removal) ·
[Tests](docs/TESTING.md) · [Ergebnisse](docs/RELEASE_AUDIT.md) · [Nächste Schritte](docs/ROADMAP.md) ·
[Wartungsplan und Sicherheitsmeldungen](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/MAINTENANCE.md)

[Fehlerberichte](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)
sind auf Deutsch und Englisch willkommen. Bitte nenne Modell, Distribution und
die angezeigte Version. Entferne persönliche Angaben aus Bildern und Protokollen.

## Dank und Lizenz

Danke an die unabhängigen Projekte [Deadband](https://github.com/broroeror/gamesir-linux-tools)
und [g7ctl](https://github.com/questionablesyntax/g7ctl) für die technischen
Grundlagen und an [Micael Dias](https://github.com/RetroGamerGER/gamesir-native-linux/pull/1)
für die Akkuanzeige. Danke an [tit4nnub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
für den Patch und die USB-Mitschnitte der Dragon’s Dogma 2 Edition.

[GPL-2.0-only](COPYING) · [Hinweise zu Fremdsoftware](docs/LICENSING.md) ·
[Linux-UAPI-Ausnahme](LICENSES/exceptions/Linux-syscall-note)
