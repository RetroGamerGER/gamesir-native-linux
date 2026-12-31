# GameSir Native Linux

[English](README.md) | [Downloads](#downloads) | [Einrichtung](#einrichtung) | [Kompatibilität](#was-wurde-geprüft) | [Fehler melden](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new/choose)

**ALPHA.4** · Control Center alpha47 · Treiber `0.1.0.alpha3-44` · CachyOS und Garuda Linux (x86-64)

> [!WARNING]
> **G7 Pro 8K – die App benötigt XInput über USB-Kabel oder 2,4-GHz-Funk.**
> Bei `3537:10b8` zeigt die App, wie du den Modus wechselst. Die Phantom Blade Zero haben wir über Funk im XInput-Modus (`0928`) mit alpha45 und `-43` getestet. Die 8K-Tests für alpha46 und `-44` wurden simuliert. Für die anderen sechs 8K-Editionen stehen Hardwaretests noch aus.

Der unabhängige Linux-Treiber unterstützt den GameSir G7 Pro über seinen 2,4-GHz-Empfänger und den G7 Pro 8K über USB oder Funk. Im Control Center siehst du die Eingaben live, kannst Firmwareversionen ablesen und Profile bearbeiten.

**Neu in ALPHA.4** · Nach einem Firmwarewechsel konnten L4, R4, L5 und R5 in Steam Input fehlen. Die optionale Steam-Integration berücksichtigt jetzt bei allen 20 bekannten Empfängerkennungen des klassischen G7 Pro die USB-Version. Treiber `-44` und die Unterstützung für den G7 Pro 8K bleiben unverändert.

![G7 Pro mit Live-Anzeige, Profilauswahl und vollständiger unterer Bedienleiste](docs/images/gamesir-alpha3-dashboard.png)

*ALPHA.3 (alpha46) mit simulierten Eingaben des G7 Pro.* [Aufnahmen vom roten G7 Pro](docs/SHOWCASE.md)

> **Experimenteller Kerneltreiber.** Verwende ein wiederherstellbares Testsystem und halte eine Tastatur bereit. Abstürze, Startprobleme und Datenverlust sind möglich. Nicht für produktionskritische Systeme.

## Controller testen

- **G7 Pro** · Klicke auf die Tastenleiste für den Eingabetest. Unter **Sticks** findest du die Kalibrierung, unter **Vibration** den Einzeltest der vier Motoren. Unter **Tasten** kannst du L4, R4, L5 und R5 über Steam Input belegen. UPower/KDE zeigt Akku und Ladestatus an.
- **Profile** · Bei [sechs Empfängerkennungen](docs/G7_PRO_SETTINGS.md) liest die App das aktive Profil ohne Pause. Wähle Profil 1 bis 4 zum Bearbeiten. Das Spielprofil wechselst du mit der Profiltaste am Controller.
- **Gyro** · Der Würfel bewegt sich mit dem G7 Pro. **Zentrieren** setzt nur die Ansicht zurück. Die Anzeige kann mit der Zeit abweichen. [Steam Input und Eden](docs/SDL_EDEN_GYRO.md)
- **G7 Pro 8K** · Die experimentelle [8K-Ansicht](docs/G7_PRO_8K.md) liest das aktive Profil und die Eingaben automatisch aus. Der native Treiber liefert Gyrodaten und vier Zusatztasten auch bei geschlossener App. Je nach Modell kannst du bis zu 8.000 Hz auswählen. Die tatsächliche Rate ist unbestätigt. Die Stick-Kalibrierung ist nur beim normalen G7 Pro verfügbar.

## Downloads

| Version | Control Center | Treiber |
| --- | --- | --- |
| [ALPHA.4](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.19) | alpha47 | `0.1.0.alpha3-44` |

**[ALPHA-AppImage herunterladen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.19/GameSir-Control-Center-ALPHA-0.1.0.alpha47-x86_64.AppImage)** · [Prüfsummen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.19/SHA256SUMS) · [Versionsverlauf](https://github.com/RetroGamerGER/gamesir-native-linux/releases)

AppImage SHA-256 · `57b89dca9b89e64b18a2776c38562e6dff59f4f6dbc6513302cc16349a170c9f`

Eine AppImage genügt. Sie enthält den Treiber und die Kalibrierungshilfe. Die bytegleiche Datei mit PRE-ALPHA im Namen und der technische Release-Tag halten ältere Updater kompatibel.

[Download prüfen und Versionshinweise lesen](docs/RELEASE_ALPHA_4.md#deutsch).

## Einrichtung

**G7 Pro 8K** · Schließe Spiele und Controller-Programme. Nimm den 8K von der Ladestation, verbinde nur diesen Controller und starte die geprüfte AppImage als normaler Benutzer.

- Nur wenn die App `10b8` anzeigt, halte **Ansicht + Menü** gleichzeitig zwei Sekunden gedrückt und lasse beide los. Die M-Taste bleibt frei.
- Wähle bei Aufforderung **USB einrichten** oder **Zugriff erlauben**. Stecke danach das Kabel oder den Empfänger einmal neu ein.
- Für Gyro und Zusatztasten bei geschlossener App installiere den Treiber über **Treiber & G7 Pro**. Für ein ausstehendes Treiberupdate wähle **Treiber verwalten** → **Reparieren**. [Einrichtung und Zugriffsrechte für den 8K](docs/G7_PRO_8K.md)

**Normaler G7 Pro**

1. Schließe Spiele und andere Controller-Programme. Verlasse den Gaming Mode und nutze den lokalen Wayland- oder X11-Desktop.
2. Prüfe die AppImage-Prüfsumme, erlaube die Ausführung in den Dateieigenschaften und starte sie als normaler Benutzer.
3. Bestätige die Installation des Treibers und der Kalibrierungshilfe im Systemdialog. Programme deines Kontos können dann alle vier Motoren ansteuern und unterstützte Controllerprofile lesen und ändern. Starte bei Aufforderung neu.
4. Stecke einen 2,4-GHz-Empfänger ein, schalte den Controller ein und prüfe Sticks und Akkuanzeige.

Der Treiber läuft nach dem Schließen des Control Centers weiter. [Einrichtung, Systemanforderungen und Hilfe](docs/DESKTOP_SETUP.md#bedienung)

Ab alpha25 prüft die App beim Start standardmäßig den signierten Update-Katalog (ALPHA.4 · Revision 18). Unter **Updates prüfen** kannst du **Beim Start automatisch aktualisieren** ein- oder ausschalten. Bei älteren Versionen musst du die [AppImage einmal manuell ersetzen](docs/COMPACT_UPDATES.md#deutsch). [Was passiert mit meinem Menüeintrag?](docs/COMPACT_UPDATES.md#was-passiert-mit-meinem-menüeintrag)

**Steam Input** · Wenn du die [Steam-Integration](docs/STEAM_INTEGRATION.md) bereits nutzt, bestätige ihr Update auf `0.1.0.alpha3-4`. Erscheint kein Dialog, prüfe **Treiber verwalten → Reparieren**. Melde dich ab und wieder an oder starte die Gamescope-Sitzung neu. Drücke danach im Steam-Eingabetest jede Zusatztaste einzeln. Eine deaktivierte Integration bleibt ausgeschaltet.

### Empfängerstatus

Unter **Treiber verwalten** findest du **Pausieren**, **Reparieren** und **Deinstallieren**. Ist GameSir bei `109c/xpad` oder `106b/xpad` pausiert, wähle vor einem Update oder einer Reparatur **Fortsetzen**.

**Pausieren** übergibt den Empfänger an `xpad`. Die USB-Kennung kann dabei gleich bleiben. Die Pause bleibt auch nach einem Neustart bestehen. Mit **Fortsetzen** wechselst du zurück zu GameSir. Bei unklarem Status wähle **Status prüfen** und lass die gespeicherten Zustandsdateien unverändert. [Empfängerstatus und Wiederherstellung](docs/DESKTOP_SETUP.md#empf%C3%A4ngerstatus)

Um den Treiber zu entfernen, wähle **Deinstallieren**, bevor du die AppImage löschst. Bei `109c` und `106b` muss die Rückkehr zu `100a/xpad` bestätigt oder der Empfänger abgezogen sein. [Vollständige Entfernung](docs/INSTALLATION.md#7-complete-removal)

## Was wurde geprüft?

Der Treiber erkennt 20 Funkempfängerprofile für den G7 Pro. Für die vier Editionen in der Tabelle liegen Hardwaretests vor. Die übrigen 16 Profile wurden bisher nur in Simulationen geprüft. Die App kennzeichnet sie als **Testphase**. [Alle Modelle und USB-Kennungen](docs/G7_PRO_VARIANTS.md)

| Edition | Empfänger-ID | Stand der Hardwaretests |
| --- | --- | --- |
| Standard | `3537:109c` | Roter G7 Pro mit alpha46 und `-44`. Alle vier Profile ausgelesen, Eingaben, Gyro und Akku geprüft, jeden Motor einzeln gespürt. Nach Speichern und Zurückstellen einer Einstellung stimmten alle 991 Profilbytes mit den Ausgangswerten überein. |
| Dragon’s Dogma 2 | `3537:106b` | [Unabhängiger Hardwarebericht](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2#issuecomment-8064232639) mit `-36`. Übergabe an `106b/xpad` und Fortsetzen ohne Abziehen. Alle vier Motoren wurden zuvor getestet. |
| Sunset BLVD | `3537:0924` | Update und Messwerte für Sticks, Trigger, Gyro und Akku geprüft. Voller Ausschlag, Motoren und Kalibrierung noch offen. |
| Zenless Zone Zero | `3537:105e` | Bisher nur teilweise am Gerät getestet. Für die experimentelle Triggerkalibrierung steht der Hardwaretest unter Linux noch aus. |

White und T4 Kaleid teilen die USB-Kennung `3537:1004`. Der Treiber prüft zusätzlich Produktname und Schnittstellen. Falls White nach dem Pausieren keine Eingaben liefert, wähle **Fortsetzen**. Der separate USB-Kabelzugang für Profile des normalen G7 Pro ist bisher nur simuliert. Bluetooth wird nicht unterstützt.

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

