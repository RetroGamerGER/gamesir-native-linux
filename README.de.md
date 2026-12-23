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

**[AppImage alpha21 herunterladen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.8/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21-x86_64.AppImage)** · [Prüfsummen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.8/SHA256SUMS) · [Alle Dateien und Versionshinweise](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8)

Für **CachyOS und Garuda Linux auf x86-64**. Der Treiber `-28` ist in der AppImage
enthalten. Du brauchst für die Einrichtung nur diese eine Datei. Prüfe vor dem
ersten Start den [SHA-256-Wert](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_8.md#deutsch).

| Version | Anleitung und ältere Downloads |
| --- | --- |
| Control Center alpha21 mit Treiber `-28` | [PRE-ALPHA.8](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8) · [Einrichtung und Hilfe](docs/DESKTOP_SETUP.md) |
| Control Center alpha19 mit Treiber `-26` | [PRE-ALPHA.7](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7) · [Frühere Version](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/RELEASE_PRE_ALPHA_7.md#deutsch) |
| Control Center alpha18 mit Treiber `-25` | [PRE-ALPHA.6](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.6) · [Frühere Version](docs/RELEASE_PRE_ALPHA_6.md#deutsch) |
| Älterer Treiber `-20.1` | [PRE-ALPHA.5](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.5) · [Manuelle Installation und Prüfung](docs/INSTALLATION.md) |
| Ältere Garuda-App `alpha2` | [PRE-ALPHA.4](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.4) · Die signierte Paketliste ist abgelaufen. |

**Du nutzt alpha18 oder alpha19?** Lass den Treiber installiert und lade
alpha21 herunter. **Updates prüfen** zeigt verfügbare Versionen an.
Wenn dein Startmenü die alte App öffnet, ersetze dort die AppImage.
Die Schaltfläche **Deinstallieren** in der App entfernt den Treiber.

**Du nutzt noch alpha2?** Mit alpha21 wechselst du auf den neuen
Schlüssel für Updates. Eine funktionierende
Installation kannst du behalten. [Mehr zum Wechsel](docs/COMPACT_UPDATES.md#deutsch)

## Einrichtung

1. Schließe Spiele und andere Controller-Programme. Mach die AppImage ausführbar
   und öffne sie als normaler Benutzer auf dem Desktop.
2. Fehlt der Treiber und sind alle Voraussetzungen erfüllt, erscheint die
   Systemabfrage. Gib dein Passwort nur dort ein. Die App richtet auch die
   Kalibrierungshilfe ein und erlaubt Programmen deines Kontos den Zugriff
   auf die vier Vibrationsmotoren.
3. Stecke den Empfänger ein und schalte den Controller ein. Bewege beide
   Sticks und prüfe die Anzeige. Du kannst die App danach schließen.
   Der Treiber läuft weiter.

| Dein Treiber | Beim Öffnen von alpha21 |
| --- | --- |
| Öffentliche `-20.1` | Wenn alle Prüfungen bestanden sind, kannst du über **Reparieren** den Wechsel prüfen und bestätigen. |
| Geprüfte lokale `-23` oder `-24` | Die App bietet `-28` automatisch an. Bei Bedarf bereitet sie das Update für den nächsten Systemstart vor. |
| Geprüfte `-25`, `-26` oder lokale `-27` | Die App bietet `-28` automatisch an. Die Verbindung kann kurz aussetzen. |
| Aktuelle `-28` | Teste Eingaben, pausiere den Treiber oder wähle **Reparieren** oder **Deinstallieren**. |

**Der Empfänger kann beim Update eingesteckt bleiben.** Einen angeforderten
Neustart führst du selbst aus. Melde dich nach einer Änderung der
Steam-Belegung einmal ab und wieder an. [Ablauf und Hilfe bei Problemen](docs/DESKTOP_SETUP.md)

## Controller testen

- **Eingaben und Sticks** · Prüfe Tasten, Steuerkreuz, Trigger und beide Sticks.
  Die Live-Anzeige ändert keine Einstellungen. Die geführte Kalibrierung
  startest du ausdrücklich und bestätigst sie separat.
- **Zusatztasten** · Prüfe L4, R4, L5 und R5 einzeln. Öffne aus der App die
  Steam-Bibliothek und lege die Belegung pro Spiel in Steam Input fest.
- **Vibration** · Teste die beiden Griffe und beide Trigger einzeln.
  [Trigger-Effekte](docs/TRIGGER_BRIDGE.md) hängen vom jeweiligen Spiel ab.
- **Gyro** · Probiere die Bewegungssteuerung in [Steam Input oder Eden](docs/SDL_EDEN_GYRO.md)
  aus. Die Skala ist noch nicht kalibriert. Steam kann trotz funktionierender
  Bewegung im Spiel null anzeigen.

## Was wurde geprüft?

| Gerät oder System | Stand der Tests |
| --- | --- |
| G7 Pro mit 2,4-GHz-Empfänger (`109c`) | Hauptgerät der Entwicklung. Kabel und Bluetooth sind noch nicht bestätigt. |
| G7 Pro Zenless Zone Zero Edition (`105e`) | Experimentell, bisher nur teilweise am Gerät getestet. |
| G7 Pro Dragon’s Dogma 2 Edition (`106b`) | Testweise Unterstützung für 2,4-GHz-Funk. M1 und Share sind getrennt. Kalibrierung und vier Motoren wurden mit simulierten Geräten geprüft. Die Abnahme am Gerät steht aus. [Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2) bleibt offen. |
| CachyOS-Desktop, x86-64 | Wechsel von `-26` auf `-28` ohne Neustart mit eingestecktem Standardempfänger im Ruhemodus. Nach dem späteren Neustart lieferten alle 50 Abfragen Stick-, Trigger- und Gyrodaten. [Testdetails](docs/RELEASE_AUDIT.md) |
| Garuda-Linux-Desktop, x86-64 | Bisher nur isolierte Prüfungen. Eine Neuinstallation auf echter Hardware steht noch aus. |
| Gamescope und Gaming Mode | Richte den Treiber auf dem Desktop ein. Die [Gamescope-Anbindung](docs/STEAM_GAMESCOPE.md) ist optional. |

Nach längeren Funkpausen oder erneutem Verbinden können Eingaben ausfallen.
Alpha21 unterstützt keine Firmware-Updates.

## Hilfe und Mitarbeit

[Wiederherstellung](docs/INSTALLATION.md#6-release-ownership-and-recover-safely) ·
[Vollständige Entfernung](docs/INSTALLATION.md#7-complete-removal) ·
[Tests](docs/TESTING.md) · [Ergebnisse](docs/RELEASE_AUDIT.md) · [Nächste Schritte](docs/ROADMAP.md)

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
