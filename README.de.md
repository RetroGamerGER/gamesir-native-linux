# GameSir Native Linux

[English](README.md) | [Downloads](#downloads) | [Einrichtung](#einrichtung) | [Kompatibilität](#was-wurde-geprüft) | [Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

**ALPHA.2** · Control Center alpha37 · Treiber `0.1.0.alpha3-38` · CachyOS und Garuda Linux (x86-64)

> [!WARNING]
> **G7 Pro 8K – die App wurde noch an keiner echten 8K-Hardware getestet.**
> Wir haben die 8K-Funktionen für alle Editionen ausschließlich simuliert, sowohl per USB-Kabel als auch per 2,4-GHz-Funk. Der Hardwaretest mit dem roten G7 Pro gilt nur für das Standardmodell.

Der unabhängige Linux-Treiber verbindet den GameSir G7 Pro über seinen 2,4-GHz-Empfänger. Im Control Center siehst du die Eingaben live und kannst Controllerprofile bearbeiten.

![GameSir Control Center mit verbundenem G7 Pro, Profil 1, Abfragerate und Akkustand](docs/images/gamesir-alpha2-dashboard.png)

*Aufnahme mit dem roten G7 Pro unter CachyOS.* [Weitere Screenshots](docs/SHOWCASE.md)

> **Experimenteller Kerneltreiber.** Verwende ein wiederherstellbares Testsystem und halte eine Tastatur bereit. Abstürze, Startprobleme und Datenverlust sind möglich. Nicht für produktionskritische Systeme.

## Controller testen

- **G7 Pro** · Klicke auf die Tastenleiste für den Eingabetest. Unter **Sticks** findest du die Kalibrierung, unter **Vibration** den Einzeltest der vier Motoren. Unter **Zusatztasten** kannst du L4, R4, L5 und R5 über Steam Input belegen. UPower/KDE zeigt Akku und Ladestatus an.
- **Profile** · Bei [sechs Empfängerkennungen](docs/G7_PRO_SETTINGS.md) liest die App das aktive Profil ohne Pause. Wähle Profil 1 bis 4 zum Bearbeiten. Das Spielprofil wechselst du mit der Profiltaste am Controller.
- **Gyro** · Der Würfel bewegt sich mit dem G7 Pro. **Zentrieren** setzt nur die Ansicht zurück. Die Anzeige kann mit der Zeit abweichen. [Steam Input und Eden](docs/SDL_EDEN_GYRO.md)
- **G7 Pro 8K** · Die experimentelle [8K-Ansicht](docs/G7_PRO_8K.md) nutzt einen eigenen HID-Zugang. Je nach Kennung bietet sie Profile und Abfrageraten bis 8.000 Hz an. Die tatsächliche Rate ist unbestätigt. Live-Gyro und Stick-Kalibrierung stehen beim 8K noch aus.

## Downloads

| Version | Control Center | Treiber |
| --- | --- | --- |
| [ALPHA.2](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.17) | alpha37 | `0.1.0.alpha3-38` |

**[ALPHA-AppImage herunterladen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.17/GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage)** · [Prüfsummen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.17/SHA256SUMS) · [Versionsverlauf](https://github.com/RetroGamerGER/gamesir-native-linux/releases)

AppImage SHA-256 · `088ebd562db17ce431d533901ef37281c422ac450c4daebc7a563cb89dd535f0`

Eine AppImage genügt. Sie enthält den Treiber und die Kalibrierungshilfe. Die bytegleiche Datei mit PRE-ALPHA im Namen und der technische Release-Tag halten ältere Updater kompatibel.

[Download prüfen und Versionshinweise lesen](docs/RELEASE_ALPHA_2.md#deutsch).

## Einrichtung

**G7 Pro 8K** · Verbinde nur den 8K, nimm ihn von der Ladestation und starte dann die App. Folge dem [8K-Leitfaden](docs/G7_PRO_8K.md). Die folgenden Installationsschritte gelten für den normalen G7 Pro.

1. Schließe Spiele und andere Controller-Programme. Verlasse den Gaming Mode und nutze den lokalen Wayland- oder X11-Desktop.
2. Prüfe die AppImage-Prüfsumme, erlaube die Ausführung in den Dateieigenschaften und starte sie als normaler Benutzer.
3. Bestätige die Installation des Treibers und der Kalibrierungshilfe im Systemdialog. Programme deines Kontos können dann alle vier Motoren ansteuern und unterstützte Controllerprofile lesen und ändern. Starte bei Aufforderung neu.
4. Stecke einen 2,4-GHz-Empfänger ein, schalte den Controller ein und prüfe Sticks und Akkuanzeige.

Der Treiber läuft nach dem Schließen des Control Centers weiter. [Einrichtung, Systemanforderungen und Hilfe](docs/DESKTOP_SETUP.md#bedienung)

Ab alpha25 prüft die App beim Start standardmäßig den signierten Update-Katalog (ALPHA.2 · Revision 16). Unter **Updates prüfen** kannst du **Beim Start automatisch aktualisieren** ein- oder ausschalten. Bei älteren Versionen musst du die [AppImage einmal manuell ersetzen](docs/COMPACT_UPDATES.md#deutsch). [Was passiert mit meinem Menüeintrag?](docs/COMPACT_UPDATES.md#was-passiert-mit-meinem-menüeintrag)

### Empfängerstatus

Unter **Treiber verwalten** findest du **Pausieren**, **Reparieren** und **Deinstallieren**. Ist GameSir bei `109c/xpad` oder `106b/xpad` pausiert, wähle vor einem Update oder einer Reparatur **Fortsetzen**.

**Pausieren** übergibt den Empfänger an `xpad`. Die USB-Kennung kann dabei gleich bleiben. Die Pause bleibt auch nach einem Neustart bestehen. Mit **Fortsetzen** wechselst du zurück zu GameSir. Bei unklarem Status wähle **Status prüfen** und lass die gespeicherten Zustandsdateien unverändert. [Empfängerstatus und Wiederherstellung](docs/DESKTOP_SETUP.md#empf%C3%A4ngerstatus)

Um den Treiber zu entfernen, wähle **Deinstallieren**, bevor du die AppImage löschst. Bei `109c` und `106b` muss die Rückkehr zu `100a/xpad` bestätigt oder der Empfänger abgezogen sein. [Vollständige Entfernung](docs/INSTALLATION.md#7-complete-removal)

## Was wurde geprüft?

Der Treiber erkennt 20 Funkempfängerprofile für den G7 Pro. Für die vier Editionen in der Tabelle liegen Hardwaretests vor. Die übrigen 16 Profile wurden bisher nur in Simulationen geprüft. Die App kennzeichnet sie als **Testphase**. [Alle Modelle und USB-Kennungen](docs/G7_PRO_VARIANTS.md)

| Edition | Empfänger-ID | Stand der Hardwaretests |
| --- | --- | --- |
| Standard | `3537:109c` | Roter G7 Pro mit alpha37 und `-38`. Profil 1 mit 42 Werten gelesen, Sticks, Trigger, Zusatztasten, Gyro und Akku geprüft. |
| Dragon’s Dogma 2 | `3537:106b` | [Unabhängiger Hardwarebericht](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639) mit `-36`. Übergabe an `106b/xpad` und Fortsetzen ohne Abziehen. Alle vier Motoren wurden zuvor getestet. |
| Sunset BLVD | `3537:0924` | Update und Messwerte für Sticks, Trigger, Gyro und Akku geprüft. Voller Ausschlag, Motoren und Kalibrierung noch offen. |
| Zenless Zone Zero | `3537:105e` | Bisher nur teilweise am Gerät getestet. |

White und T4 Kaleid teilen die USB-Kennung `3537:1004`. Der Treiber prüft zusätzlich Produktname und Schnittstellen. Falls White nach dem Pausieren keine Eingaben liefert, wähle **Fortsetzen**. Der separate USB-Kabelzugang für Profile ist bisher nur simuliert. Bluetooth wird nicht unterstützt.

CachyOS ist die primäre Hardware-Testplattform. Für Garuda gibt es isolierte Installationstests. Eine frische Installation auf echter Hardware steht noch aus. Andere Distributionen, einschließlich Bazzite und SteamOS, werden vom Installer derzeit nicht unterstützt. Lange Funkpausen, erneutes Verbinden und vollständiger Standby mit Aufwachen bleiben offene Tests. Firmware-Updates sind nicht verfügbar.

[Testberichte und bekannte Grenzen](docs/RELEASE_AUDIT.md) · [Nächste Schritte](docs/ROADMAP.md)

## Hilfe und Mitarbeit

**Funktioniert deine Edition?** [Melde deinen Test](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml) mit Edition, USB-Kennung und den getesteten Funktionen. Bei Profilen in der Testphase führt **GitHub öffnen** zum selben Formular. **Diagnose kopieren** legt bei unbekannten Geräten eine Übersicht in der Zwischenablage ab. Du entscheidest, was du veröffentlichst.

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

