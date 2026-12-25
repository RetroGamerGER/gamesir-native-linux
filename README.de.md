# GameSir Native Linux

[English](README.md) | [Downloads](#downloads) | [Einrichtung](#einrichtung) | [Kompatibilität](#was-wurde-geprüft) | [Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

Unabhängiger Linux-Kerneltreiber mit grafischem Control Center für den GameSir G7 Pro über seinen 2,4-GHz-USB-Empfänger.

**ALPHA.1** · Control Center alpha33 · Treiber `0.1.0.alpha3-37`  
Die App richtet den Treiber unter CachyOS und Garuda Linux (x86-64) ein.

![GameSir Control Center mit verbundenem G7 Pro, Akku und aktivem Treiber unter CachyOS](docs/images/gamesir-alpha1-dashboard.png)

*Echte Aufnahme unter CachyOS mit einem G7 Pro (Standard) und Treiber `-37`. Die App ist auf Englisch eingestellt.*

[Weitere Screenshots](docs/SHOWCASE.md)

> **Experimenteller Kerneltreiber.** Verwende ein wiederherstellbares Testsystem und halte eine Tastatur bereit. Abstürze, Startprobleme und Datenverlust sind möglich. Nicht für produktionskritische Systeme.

## Controller testen

- Vier separat nutzbare Zusatztasten (L4, R4, L5, R5), belegbar in Steam Input
- Gyrodaten für unterstützte Anwendungen, darunter Steam Input und Eden
- Akkustand und Ladezustand über UPower/KDE
- Live-Anzeige für Sticks, Trigger und Tasten sowie geführte Stick-Kalibrierung
- Beide Griff- und beide Triggermotoren einzeln testen
- Grafische Installation, signierte Updates, Reparatur, Pausieren/Fortsetzen und Deinstallation

Bei **Gyro testen** dreht sich ein Würfel mit dem Controller. **Zentrieren** setzt nur die Ansicht zurück. Die Anzeige ist experimentell und kann mit der Zeit abweichen. Trigger-Effekte hängen vom Spiel ab. [Einrichtung und Testgrenzen](docs/DESKTOP_SETUP.md#bedienung) · [Steam Input und Eden](docs/SDL_EDEN_GYRO.md)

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

Ab alpha25 prüft die App beim Start standardmäßig den signierten Update-Katalog. Unter **Updates prüfen** kannst du **Beim Start automatisch aktualisieren** ein- oder ausschalten. Bei älteren Versionen musst du die [AppImage einmal manuell ersetzen](docs/COMPACT_UPDATES.md#deutsch). [Was passiert mit meinem Menüeintrag?](docs/COMPACT_UPDATES.md#was-passiert-mit-meinem-menüeintrag)

### Empfängerstatus

Ist GameSir bei `109c/xpad` oder `106b/xpad` pausiert, wähle vor einem Update oder einer Reparatur **Fortsetzen**.

**Pausieren** übergibt den Empfänger an `xpad`. Die USB-Kennung kann dabei gleich bleiben. Die Pause bleibt auch nach einem Neustart bestehen. Mit **Fortsetzen** wechselst du zurück zu GameSir. Bei unklarem Status wähle **Status prüfen** und lass die gespeicherten Zustandsdateien unverändert. [Empfängerstatus und Wiederherstellung](docs/DESKTOP_SETUP.md#empf%C3%A4ngerstatus)

Wähle **Deinstallieren** in der App, um den Treiber zu entfernen. Wenn du nur die AppImage löschst, bleibt er installiert. Bei `109c` und `106b` muss die Rückkehr zu `100a/xpad` bestätigt oder der Empfänger abgezogen sein. [Vollständige Entfernung](docs/INSTALLATION.md#7-complete-removal)

## Was wurde geprüft?

ALPHA.1 erkennt 20 G7-Pro-Empfängerprofile. Die vier bisherigen Profile stehen in der Tabelle. Die 16 neuen Profile haben wir bisher nur in Simulationen geprüft. Die App kennzeichnet sie als **Testphase**. [Alle Modelle und USB-Kennungen](docs/G7_PRO_VARIANTS.md)

| Edition | Empfänger-ID | Stand der Hardwaretests |
| --- | --- | --- |
| Standard | `3537:109c` | Eingaben, Gyro, Akku, Pausieren und Fortsetzen getestet. Update von `-36` auf `-37` ohne Neustart mit eingestecktem Empfänger. |
| Dragon’s Dogma 2 | `3537:106b` | [Unabhängiger Hardwarebericht](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639) mit `-36`. Übergabe an `106b/xpad` und Fortsetzen ohne Abziehen. Alle vier Motoren wurden zuvor getestet. |
| Sunset BLVD | `3537:0924` | Update und Messwerte für Sticks, Trigger, Gyro und Akku geprüft. Voller Ausschlag, Motoren und Kalibrierung noch offen. |
| Zenless Zone Zero | `3537:105e` | Bisher nur teilweise am Gerät getestet. |

White und T4 Kaleid teilen die USB-Kennung `3537:1004`. Der Treiber prüft zusätzlich Produktname und Schnittstellen. Falls White nach dem Pausieren keine Eingaben liefert, wähle **Fortsetzen**. Kabel, Bluetooth, 8K und Championship sind nicht Teil der Tests.

CachyOS ist die primäre Hardware-Testplattform. Für Garuda gibt es isolierte Installationstests. Eine frische Installation auf echter Hardware steht noch aus. Andere Distributionen, einschließlich Bazzite und SteamOS, werden vom Installer derzeit nicht unterstützt. Lange Funkpausen, erneutes Verbinden und vollständiger Standby mit Aufwachen bleiben offene Tests. Firmware-Updates sind nicht verfügbar.

[Testberichte und bekannte Grenzen](docs/RELEASE_AUDIT.md) · [Nächste Schritte](docs/ROADMAP.md)

## Hilfe und Mitarbeit

**Funktioniert deine Edition?** [Melde deinen Test](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml) mit Edition, USB-Kennung und den getesteten Funktionen. Bei Profilen in der Testphase führt **GitHub öffnen** zum selben Formular. **USB-Diagnose kopieren** legt bei unbekannten Geräten eine Übersicht in der Zwischenablage ab. Du entscheidest, was du veröffentlichst.

[Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose) kannst du auf Deutsch oder Englisch. Ergänze Distribution, Kernel, App- und Treiberversion sowie den Fehlerablauf. Entferne persönliche Angaben und Seriennummern.

[Architektur](docs/ARCHITECTURE.md) · [Tests](docs/TESTING.md) · [Wiederherstellung](docs/INSTALLATION.md#6-release-ownership-and-recover-safely) · [Anleitung zum Nachbauen](docs/COMPACT_REBUILD.md) · [Wartungsplan und Sicherheitsmeldungen](MAINTENANCE.md)

## Entwicklung und Verantwortung

Ich wollte meinen G7 Pro unter Linux genauso selbstverständlich benutzen wie vorher unter Windows, einschließlich der vier Zusatztasten in Steam Input und Gyro in Eden.

Ich bin [RetroGamerGER](https://github.com/RetroGamerGER). Ich habe den Treiber vollständig mit KI entwickelt. ChatGPT, Codex und Astra unterstützen mich bei Programmierung, Fehlersuche und Tests. Dot hilft mir, Issues und Pull Requests zu verfolgen. Ich teste selbst an echten Controllern, prüfe die Änderungen und trage die Verantwortung für Signaturen und Veröffentlichungen.

Ich nutze den Treiber selbst und möchte das Projekt langfristig pflegen. Mein Ziel ist wartbare, native Unterstützung, die perspektivisch für eine Aufnahme in den Linux-Kernel infrage kommt.

## Dank und Lizenz

Danke an die unabhängigen Projekte [Deadband](https://github.com/broroeror/gamesir-linux-tools)
und [g7ctl](https://github.com/questionablesyntax/g7ctl) für die technischen
Grundlagen und an [Micael Dias](https://github.com/RetroGamerGER/gamesir-native-linux/pull/1)
für die Akkuanzeige. Danke an [tit4nnub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
für den Patch und die USB-Mitschnitte der Dragon’s Dogma 2 Edition.

[GPL-2.0-only](COPYING) · [Hinweise zu Fremdsoftware](docs/LICENSING.md) ·
[Linux-UAPI-Ausnahme](LICENSES/exceptions/Linux-syscall-note)

