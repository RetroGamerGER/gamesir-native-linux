# GameSir Native Linux

[English](README.md) | [Downloads](#downloads) | [Einrichtung](#einrichtung) | [Kompatibilität](#was-wurde-geprüft) | [Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

Unabhängiger Linux-Kerneltreiber mit grafischem Control Center für den GameSir G7 Pro über seinen 2,4-GHz-USB-Empfänger.

**ALPHA.1** · Control Center alpha33 · Treiber `0.1.0.alpha3-37`  
Installer: CachyOS und Garuda Linux (x86-64).

![GameSir Control Center mit verbundenem G7 Pro, Akku und aktivem Treiber unter CachyOS](docs/images/gamesir-alpha1-dashboard.png)

*Aufnahme eines echten Standard-G7-Pro mit Treiber -37; englische Oberfläche, keine Simulation.*

[40-Sekunden-Demo am echten Gerät (MP4)](docs/media/gamesir-alpha1-demo.mp4) · [Screenshots](docs/SHOWCASE.md)

> **Experimenteller Kerneltreiber.** Verwende ein wiederherstellbares Testsystem und halte eine Tastatur bereit. Abstürze, Startprobleme und Datenverlust sind möglich. Nicht für produktionskritische Systeme.

## Controller testen

- Vier separat nutzbare Zusatztasten (L4, R4, L5, R5), belegbar in Steam Input
- Gyrodaten für unterstützte Anwendungen, darunter Steam Input und Eden
- Akkustand und Ladezustand über UPower/KDE
- Live-Anzeige für Sticks, Trigger und Tasten; geführte Stick-Kalibrierung
- Beide Griff- und beide Triggermotoren einzeln testen
- Grafische Installation, signierte Updates, Reparatur, Pausieren/Fortsetzen und Deinstallation

Trigger-Effekte im Spiel hängen vom jeweiligen Titel ab. Die Gyro-Visualisierung ist experimentell. [Einrichtung und Testgrenzen](docs/DESKTOP_SETUP.md) · [Steam Input und Eden](docs/SDL_EDEN_GYRO.md)

## Downloads

| Version | Control Center | Treiber |
| --- | --- | --- |
| [ALPHA.1](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.16) | alpha33 | `0.1.0.alpha3-37` |

**[ALPHA-AppImage herunterladen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/GameSir-Control-Center-ALPHA-0.1.0.alpha33-x86_64.AppImage)** · [Prüfsummen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/SHA256SUMS) · [Versionsverlauf](https://github.com/RetroGamerGER/gamesir-native-linux/releases)

Eine AppImage genügt. Sie enthält den Treiber und die Kalibrierungshilfe. Die bytegleiche Datei mit PRE-ALPHA im Namen und der technische Release-Tag halten ältere Updater kompatibel.

[Download prüfen und Versionshinweise lesen](docs/RELEASE_ALPHA_1.md#deutsch).

## Einrichtung

1. Schließe Spiele und andere Controller-Programme. Verlasse den Gaming Mode und nutze den lokalen Wayland- oder X11-Desktop.
2. Prüfe die AppImage-Prüfsumme, erlaube die Ausführung in den Dateieigenschaften und starte sie als normaler Benutzer.
3. Prüfe die Systemabfrage. Sie betrifft den Treiber, die Kalibrierungshilfe und den Zugriff von Programmen deines Kontos auf alle vier Motoren. Starte bei Aufforderung neu.
4. Stecke einen 2,4-GHz-Empfänger ein, schalte den Controller ein und prüfe Sticks und Akkuanzeige.

Der Treiber läuft nach dem Schließen des Control Centers weiter. [Einrichtung, Systemanforderungen und Hilfe](docs/DESKTOP_SETUP.md#bedienung)

Ab alpha25 sind signierte AppImage-Updates direkt in der App verfügbar. Ältere Versionen brauchen einmalig einen manuellen AppImage-Wechsel. [Update-Anleitung](docs/COMPACT_UPDATES.md#deutsch). Bei pausiertem Treiber unter `109c/xpad` oder `106b/xpad` vor Update oder Reparatur **Fortsetzen** wählen.

### Empfängerstatus

**Pausieren** übergibt den Empfänger an xpad, **Fortsetzen** wechselt zurück zum nativen Treiber. Dabei muss die USB-Kennung nicht zu `100a` wechseln. Falls die Rückgabe scheitert, folge den Hinweisen der App und lösche keine Zustandsdateien. [Wiederherstellung](docs/DESKTOP_SETUP.md#empf%C3%A4ngerstatus).

Zum Entfernen **Deinstallieren** in der App wählen. Die AppImage zu löschen entfernt den Treiber nicht. Bei `109c` und `106b` muss die Rückkehr zu `100a/xpad` bestätigt oder der Empfänger abgezogen sein. [Vollständige Entfernung](docs/INSTALLATION.md#7-complete-removal)

## Was wurde geprüft?

ALPHA.1 erkennt 20 G7-Pro-Empfängerprofile. Vier wurden bereits vorher unterstützt, 16 neue Profile wurden bislang nur simuliert getestet. In der App sind diese als **Testphase** gekennzeichnet. [Alle Modelle und USB-Kennungen](docs/G7_PRO_VARIANTS.md)

| Edition | Empfänger-ID | Stand der Hardwaretests |
| --- | --- | --- |
| Standard | `3537:109c` | Hauptgerät der Entwicklung; Eingaben, Gyro, Akku, Pausieren/Fortsetzen und Update getestet |
| Dragon’s Dogma 2 | `3537:106b` | [Unabhängiger Hardwarebericht](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639): direkte xpad-Übergabe und Fortsetzen ohne Abziehen mit -36; zuvor alle vier Motoren |
| Sunset BLVD | `3537:0924` | Live-Update sowie Stick-, Trigger-, Gyro- und Akkuwerte; voller Ausschlag, Motoren und Kalibrierung noch offen |
| Zenless Zone Zero | `3537:105e` | Begrenzte Hardwaretests, experimentell |

White und T4 Kaleid teilen die USB-Kennung `3537:1004`; der Treiber prüft zusätzlich Produktname und Schnittstellen. Falls White nach dem Pausieren keine Eingaben liefert, wähle **Fortsetzen**. Kabel, Bluetooth, 8K und Championship sind nicht Teil der Tests.

CachyOS ist die primäre Hardware-Testplattform. Für Garuda gibt es isolierte Installationstests; eine frische Installation auf echter Hardware steht noch aus. Andere Distributionen, einschließlich Bazzite und SteamOS, werden vom Installer derzeit nicht unterstützt. Lange Funkpausen, erneutes Verbinden und vollständiger Standby mit Aufwachen bleiben offene Tests. Firmware-Updates sind nicht verfügbar.

[Testberichte und bekannte Grenzen](docs/RELEASE_AUDIT.md) · [Nächste Schritte](docs/ROADMAP.md)

## Hilfe und Mitarbeit

[Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose) oder [Empfängertest melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml), auf Deutsch oder Englisch. Nenne Edition, USB-Kennung, Distribution/Kernel, App- und Treiberversion sowie den Fehlerablauf. Entferne persönliche Angaben und Seriennummern.

[Architektur](docs/ARCHITECTURE.md) · [Tests](docs/TESTING.md) · [Wiederherstellung](docs/INSTALLATION.md#6-release-ownership-and-recover-safely) · [Anleitung zum Nachbauen](docs/COMPACT_REBUILD.md) · [Wartungsplan und Sicherheitsmeldungen](MAINTENANCE.md)

## Entwicklung und Verantwortung

Ich wollte meinen G7 Pro unter Linux genauso selbstverständlich benutzen wie vorher unter Windows, einschließlich der vier Zusatztasten in Steam Input und Gyro in Eden.

Ich bin [RetroGamerGER](https://github.com/RetroGamerGER). Ich habe den Treiber vollständig mit KI entwickelt. ChatGPT und Codex unterstützen mich bei Programmierung und Fehlersuche. Dot betreut Issues und Pull Requests. Ich teste selbst an echten Controllern, prüfe die Änderungen und trage die Verantwortung für Signaturen und Veröffentlichungen.

Ich nutze den Treiber selbst und möchte das Projekt langfristig pflegen. Mein Ziel ist wartbare, native Unterstützung, die perspektivisch für eine Aufnahme in den Linux-Kernel infrage kommt.

## Dank und Lizenz

Danke an die unabhängigen Projekte [Deadband](https://github.com/broroeror/gamesir-linux-tools)
und [g7ctl](https://github.com/questionablesyntax/g7ctl) für die technischen
Grundlagen und an [Micael Dias](https://github.com/RetroGamerGER/gamesir-native-linux/pull/1)
für die Akkuanzeige. Danke an [tit4nnub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
für den Patch und die USB-Mitschnitte der Dragon’s Dogma 2 Edition.

[GPL-2.0-only](COPYING) · [Hinweise zu Fremdsoftware](docs/LICENSING.md) ·
[Linux-UAPI-Ausnahme](LICENSES/exceptions/Linux-syscall-note)

