# GameSir Native Linux PRE-ALPHA.11 · G7 Pro Sunset BLVD (Driver -32)

[English](#english) · [Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.11) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha26 · CachyOS and Garuda Linux · x86-64**

## English

The G7 Pro Sunset BLVD joins the supported family. Its 2.4 GHz receiver (`3537:0924`) keeps its USB identity when the native driver takes over from the Xbox driver. The app offers live sticks and triggers, battery status, the gyro cube, extra buttons, Steam Input, Gamescope, guided stick calibration and four motor controls. Motion needs the enabled sensor profile. The separate `1022` HID mode is unchanged.

On CachyOS, the upgrade from `-31` to `-32` worked with the Sunset receiver plugged in. No reboot was needed. All 50 checks returned valid axis and gyro readings. Battery status was available. Full travel, button mapping, physical motor response and calibration still need hardware verification. Restart recovery for Sunset and ZZZ was tested with simulated devices. It preserves intentional pauses and requires a verified return of the same receiver. A fresh Garuda installation remains untested on hardware.

- **Already on alpha25?** Open it with automatic updates enabled or choose **Check for updates**. You can keep your current launcher. Approve the driver upgrade in the system prompt.
- **New installation or an older starter?** Download the [alpha26 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.11/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha26-x86_64.AppImage), verify it against a trusted copy of the checksums, make it executable and open it as your normal user. The driver and calibration helper are included. Point any existing menu shortcut at the new file.

Close games and controller tools first. The connection may drop briefly. Restart if prompted. Setup grants programs on your account access to all four motors. Calibration starts separately. This experimental kernel driver can cause crashes, boot failures and data loss. Use a recoverable test system.

## Deutsch

Die G7 Pro Sunset BLVD wird jetzt unterstützt. Ihr 2,4-GHz-Empfänger (`3537:0924`) behält beim Wechsel vom Xbox-Treiber zum GameSir-Treiber seine USB-Kennung. Die App bietet Live-Anzeigen für Sticks und Trigger, Akkustand, Gyrowürfel, Zusatztasten, Steam Input, Gamescope, geführte Stick-Kalibrierung und vier Motoren. Für den Gyro muss das Bewegungsprofil aktiv sein. Der separate HID-Modus `1022` bleibt unverändert.

Unter CachyOS gelang das Update von `-31` auf `-32` mit eingestecktem Sunset-Empfänger ohne Neustart. Alle 50 Abfragen lieferten gültige Achsen- und Gyrowerte. Der Akku war auslesbar. Volle Ausschläge, Tastenbelegung, fühlbare Vibration und Kalibrierung müssen noch am Gerät geprüft werden. Die Wiederverbindung nach einem Dienstneustart wurde für Sunset und ZZZ simuliert. Sie setzt eine bestätigte Rückgabe desselben Empfängers voraus. Eine bewusste Pause bleibt erhalten. Eine Neuinstallation auf echter Garuda-Hardware steht noch aus.

- **Du verwendest alpha25?** Öffne die App mit aktivierter Update-Automatik oder wähle **Updates prüfen**. Dein bisheriger Starter kann bleiben. Bestätige das Treiberupdate im Systemdialog.
- **Erstinstallation oder älterer Starter?** Lade die [AppImage alpha26](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.11/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha26-x86_64.AppImage) herunter. Vergleiche die Prüfsumme mit einer vertrauenswürdigen Kopie, mache die Datei ausführbar und öffne sie als normaler Benutzer. Treiber und Kalibrierungshilfe sind enthalten. Passe einen vorhandenen Menüeintrag an.

Schließe vorher Spiele und Controller-Programme. Die Verbindung kann kurz aussetzen. Starte neu, falls die App dazu auffordert. Programme deines Kontos erhalten Zugriff auf alle vier Motoren. Die Kalibrierung startest du separat. Der experimentelle Kernel-Treiber kann Abstürze, Startprobleme und Datenverlust verursachen. Verwende ein Testsystem, das du wiederherstellen kannst.

## Checksums

[Signed catalog · Signierter Katalog](../updates/compact.json) · Revision 10 · 23 January 2027 at 08:23:31 UTC

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/912d73c80e911a9a4672057935c128107925748e) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/974482e3312d4d2809c7d660c314e16a4d052427) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.11/SHA256SUMS)

Use the [public build guide](COMPACT_REBUILD.md) with the corresponding source archive.
The snapshot retains the instructions for the original local build. The last row
covers the checksum list itself.

Verwende zum Nachbauen die [öffentliche Anleitung](COMPACT_REBUILD.md) mit dem
Quellarchiv. Die mitgelieferte Anleitung beschreibt den lokalen Teststand.
Die letzte Zeile enthält die Prüfsumme der Liste selbst.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha26-x86_64.AppImage` | `463045ffffd8b59a4cd9e4d5a5c34cfef0b4a56e7ed49359d7c50f49889a5c96` |
| `gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz` | `8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha26-Corresponding-Sources.tar.zst` | `c457c1500f76db153a45f82c1ebce2ef0450d1eeb970093501386686028cb0c3` |
| `BUILD_INPUTS.json` | `432ba7dd005fcef87dc9bf2ee600b9886a68b98b9b2d728590a5d06ca337f118` |
| `DISTRIBUTION_LOCK.json` | `818b2768d63d3f938d1cdebba34568440cda842f62e26e9e8854efd092daa45e` |
| `RELEASE_NOTES.md` | `756d42265f98d89d40013fadfe4b7a2c198f3a38547845e2e3a494fb915a52cf` |
| `SHA256SUMS` | `922bdcc80b793d9d70638466e972bc363f56cd9e90a378aaff2d4c21b7b19c15` |
