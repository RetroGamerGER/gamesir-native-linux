# GameSir Native Linux ALPHA.2 · Compact Control Center and G7 Pro Profiles (Driver -38)

> [!WARNING]
> **G7 Pro 8K — NO REAL HARDWARE TESTS YET.** We have tested the 8K features in this app only in simulations. This applies to every 8K edition, both wired and wireless. The physical tests below used the standard G7 Pro.
>
> **G7 Pro 8K — NOCH AN KEINER ECHTEN 8K-HARDWARE GETESTET.** Wir haben die 8K-Funktionen dieser App bisher ausschließlich simuliert. Das gilt für alle 8K-Editionen, per Kabel und per Funk. Die folgenden Praxistests liefen mit dem normalen G7 Pro.

**[Download ALPHA.2 · AppImage alpha37](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.17/GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage)** · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.17/SHA256SUMS) · CachyOS & Garuda Linux · x86-64

[GitHub release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.17) · [Deutsch](#deutsch) · [Checksums](#checksums) · [Receiver profiles](G7_PRO_VARIANTS.md)

## English

The Control Center now puts live sticks, triggers, buttons and battery on one screen. Open a tile to find its settings and tests. Driver `0.1.0.alpha3-38` gives six standard G7 Pro receiver profiles direct access to controller settings without pausing the driver. Selecting a profile reads it for editing. Use the controller’s profile button to change the active profile.

- **Tested on a red G7 Pro** (`3537:109c`, CachyOS). Alpha37 read 42 settings from profile 1 at 500 Hz. Both sticks, both triggers, the D-pad, stick clicks, all four extra buttons and the live gyro cube responded. An earlier test with the same driver verified a small change to motor intensity and restored the original value.
- **8K preview.** The app uses a separate HID connection. Device detection alone does not confirm compatibility. If you rely on the controller, wait for hardware testing before changing settings. [8K status and limitations](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/G7_PRO_8K.md) · [Issue #3](https://github.com/RetroGamerGER/gamesir-native-linux/issues/3)
- **Update.** Open alpha25, 26, 27, 28, 31, 32 or 33 with automatic updates enabled. For older versions or a first installation, download the [ALPHA AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.17/GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage). Both AppImage files are identical. The older filename and technical tag keep existing updaters working.

**Experimental kernel driver.** Crashes, boot failures and data loss are possible. Use a recoverable test system. Close games, verify the checksum and run the executable AppImage as your normal user. Approve installation in the system dialog only if you trust the bundle. Other programs running as your user can then operate the motors and change supported profiles. Restart if prompted.

## Deutsch

Im Control Center siehst du Sticks, Trigger, Tasten und Akku auf einer Seite. Jede Kachel bündelt die passenden Einstellungen und Tests. Mit Treiber `0.1.0.alpha3-38` kannst du bei sechs Empfängerprofilen des normalen G7 Pro die Controller-Einstellungen direkt bearbeiten, ohne den Treiber zu pausieren. Die App liest das ausgewählte Profil zum Bearbeiten. Das aktive Profil wechselst du mit der Profiltaste am Controller.

- **Am roten G7 Pro getestet** (`3537:109c`, CachyOS). Alpha37 las 42 Einstellungen aus Profil 1 mit 500 Hz. Beide Sticks, beide Trigger, Steuerkreuz, Stick-Klicks, alle vier Zusatztasten und der Gyro-Würfel reagierten. In einem früheren Test mit demselben Treiber haben wir die Motorstärke kurz geändert, zurückgelesen und den ursprünglichen Wert wiederhergestellt.
- **8K-Vorschau.** Die App verwendet einen separaten HID-Zugang. Die Erkennung allein bestätigt keine Kompatibilität. Wenn du auf den Controller angewiesen bist, warte vor Änderungen an den Einstellungen die Hardwaretests ab. [8K-Stand und Grenzen](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/G7_PRO_8K.md) · [Issue #3](https://github.com/RetroGamerGER/gamesir-native-linux/issues/3)
- **Aktualisieren.** Öffne alpha25, 26, 27, 28, 31, 32 oder 33 mit aktivierter Update-Automatik. Bei älteren Versionen oder der ersten Installation genügt die [ALPHA-AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.17/GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage). Beide AppImages sind bytegleich. Der bisherige Dateiname und der technische Tag erhalten den Updateweg für frühere Versionen.

**Experimenteller Kernel-Treiber.** Abstürze, Startprobleme und Datenverlust sind möglich. Nutze ein wiederherstellbares Testsystem. Schließe Spiele, prüfe die Prüfsumme und öffne die ausführbare AppImage als normaler Benutzer. Bestätige die Installation im Systemdialog nur, wenn du dem Paket vertraust. Programme deines Kontos können dann die Motoren ansteuern und unterstützte Profile ändern. Starte neu, falls die App dazu auffordert.

## Sources · Quellen

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/tree/bd4ce40cc1e08b8f8ed93bab28bc591cabdf7285) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/tree/6d3ea3b757ba3d6fc77ef50c81a7b8c53e8746c7) · [Setup](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/DESKTOP_SETUP.md) · [Build guide](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/COMPACT_REBUILD.md)

## Checksums

Check the AppImage before running it. Run the command in the download directory and compare the entire digest with the first row of a trusted copy of this guide.

Prüfe die AppImage vor dem Start. Führe diesen Befehl im Downloadordner aus und vergleiche die vollständige Prüfsumme mit der ersten Zeile einer vertrauenswürdigen Kopie dieser Anleitung.

```sh
sha256sum GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage
```

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-ALPHA-0.1.0.alpha37-x86_64.AppImage` | `088ebd562db17ce431d533901ef37281c422ac450c4daebc7a563cb89dd535f0` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha37-x86_64.AppImage` | `088ebd562db17ce431d533901ef37281c422ac450c4daebc7a563cb89dd535f0` |
| `gamesir-native-dkms-0.1.0.alpha3-38-x86_64.pkg.tar.gz` | `cd9435c173dc110d30c51187a508c6f30ec900a033c17d94ec8084e43646fece` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha37-Corresponding-Sources.tar.zst` | `f1f5e0f2db9de7e4f1b46925821864f2cc3cb06ef0a3f177399c44354615842e` |
| `BUILD_INPUTS.json` | `a12461a50e423b504b0af84e5af6dc0c572a1c98ab24d82a6dc1d1f4c7f1d662` |
| `DISTRIBUTION_LOCK.json` | `5fbab37454c6502877e943df00f59711ac0835da852558d23476398ed567675a` |
| `RELEASE_NOTES.md` | `ecdc1d46d1407dffb154c3716ae2778d01041ab2255c24bc9e3389c5ac4025a2` |
| `SHA256SUMS` | `0dde7a5d4c6238825b4dddd12d6ece5e731ef1a3daf79615ec92ab18d79531ff` |

## Update catalog · Update-Katalog

Revision 16 of the [signed catalog](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/updates/compact.json) expires on **27 January 2027 at 21:09:16 UTC**. The app verifies the catalog and the download. Kernel module signing uses a separate trust chain. The source archive includes the documentation from the build. Follow the [current setup guide](DESKTOP_SETUP.md) for ALPHA.2.

Revision 16 ist bis zum **27. Januar 2027 um 22:09:16 Uhr MEZ** gültig. Die App prüft die Katalogsignatur und die heruntergeladene AppImage. Die Signatur des Kernelmoduls ist davon unabhängig. Im Quellarchiv liegt die Dokumentation vom Zeitpunkt des Builds. Für ALPHA.2 gilt die [aktuelle Anleitung](DESKTOP_SETUP.md#bedienung).
