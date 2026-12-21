# GameSir Native Linux

> ⚠️ **PRE-ALPHA – experimentelle Software für erfahrene Linux-Nutzer.**
> Der Treiber kann Abstürze, Startprobleme und Datenverlust verursachen.
> Verwende ein Testsystem, das du wiederherstellen kannst.

[English](README.md) · **Deutsch**　|　[Downloads](#downloads) · [Einrichtung](#einrichtung) · [Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

Mit dem **GameSir G7 Pro** und seinem **2,4-GHz-USB-Empfänger** kannst du
unter Linux alle vier Zusatztasten getrennt nutzen, den Akkustand ablesen
und Bewegungssensoren und Vibration ausprobieren.

Das neue **GameSir Control Center** für CachyOS und Garuda Linux zeigt dir
beide Sticks live an. Im selben Fenster kannst du den Treiber einrichten,
die Tasten und Motoren testen oder die Kalibrierung starten.

![Vorschau der deutschen App mit Akkustand, beiden Stickpositionen, Funktionstests und Treiberverwaltung](docs/images/gamesir-alpha17-de.png)

*So sieht alpha17 mit simulierten Eingaben aus. Diese AppImage gibt es noch nicht auf GitHub.*

## Downloads

| Was suchst du? | Wo findest du es? |
| --- | --- |
| Den aktuellen öffentlichen Treiber `-20.1` | [PRE-ALPHA.5](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.5) · [Manuelle Installation und Prüfung](docs/INSTALLATION.md) |
| Die abgebildete App mit Treiber `-25` | [Vorschau und Anleitung](docs/DESKTOP_SETUP.md) · Noch kein öffentlicher Download |
| Die ältere Garuda-App `alpha2` | [Archiv von PRE-ALPHA.4](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.4) · Die signierte Paketliste ist abgelaufen. |

**Du nutzt noch alpha2?** Mit der abgelaufenen Liste kann die App keine
Pakete mehr installieren. Eine funktionierende Installation kannst du behalten.
Die neue App bekommt einen eigenen Schlüssel für Updates. Sobald sie erscheint,
lädst du die AppImage einmal direkt aus der neuen GitHub-Veröffentlichung.
[Mehr zum Wechsel](docs/COMPACT_UPDATES.md#deutsch)

## Einrichtung

Diese Schritte gelten für die **kompakte Vorschau**. Für den veröffentlichten
Treiber gilt die [manuelle Anleitung](docs/INSTALLATION.md).

1. Schließe Spiele und andere Controller-Programme. Mach die AppImage ausführbar
   und öffne sie als normaler Benutzer auf dem Desktop.
2. Fehlt der Treiber und sind alle Voraussetzungen erfüllt, erscheint die
   Systemabfrage. Gib dein Passwort nur dort ein. Die App richtet auch die
   Kalibrierungshilfe ein und erlaubt Programmen deines Kontos den Zugriff
   auf die vier Vibrationsmotoren.
3. Stecke den Empfänger ein und schalte den Controller ein. Bewege beide
   Sticks und prüfe die Anzeige. Du kannst die App danach schließen.
   Der Treiber läuft weiter.

| Dein Treiber | Beim Öffnen der Vorschau |
| --- | --- |
| Öffentliche `-20.1` | Wenn alle Prüfungen bestanden sind, kannst du über **Reparieren** den Wechsel prüfen und bestätigen. |
| Geprüfte lokale `-23` oder `-24` | Die App bietet das Update auf `-25` automatisch an. Du kannst abbrechen. |
| Aktuelle `-25` | Du kannst Eingaben testen, den Treiber pausieren, **Reparieren** oder **Deinstallieren** wählen. Das Löschen der AppImage entfernt den Treiber nicht. |

**Der Empfänger kann beim Update eingesteckt bleiben.** Kann der alte Treiber
ihn nicht freigeben, bereitet die App das Update für den nächsten Systemstart vor.
Du bestimmst selbst, wann du neu startest. [Ablauf und Hilfe bei Problemen](docs/DESKTOP_SETUP.md)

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
| G7 Pro mit 2,4-GHz-Empfänger | Hauptgerät der Entwicklung. Kabel und Bluetooth sind noch nicht bestätigt. |
| G7 Pro Zenless Zone Zero Edition | Experimentell, bisher nur teilweise am Gerät getestet. |
| CachyOS-Desktop, x86-64 | Wechsel von `-24` auf `-25` mit eingestecktem Empfänger, einem Neustart und anschließender Live-Prüfung. |
| Garuda-Linux-Desktop, x86-64 | Die kompakte Vorschau hat isolierte Tests bestanden. Eine Neuinstallation auf echter Hardware steht noch aus. |
| Gamescope und Gaming Mode | Richte den Treiber auf dem Desktop ein. Die [Gamescope-Anbindung](docs/STEAM_GAMESCOPE.md) ist optional. |

Nach längeren Funkpausen oder erneutem Verbinden können Eingaben ausfallen.
Firmware-Updates sind in der Vorschau nicht enthalten.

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
für die Akkuanzeige.

[GPL-2.0-only](COPYING) · [Hinweise zu Fremdsoftware](docs/LICENSING.md) ·
[Linux-UAPI-Ausnahme](LICENSES/exceptions/Linux-syscall-note)
