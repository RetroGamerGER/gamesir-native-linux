# GameSir Native Linux PRE-ALPHA.12 · Automatic AppImage Cleanup (Driver -32)

[English](#english) · [Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.12) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha27 · CachyOS and Garuda Linux · x86-64**

## English

After a new version starts successfully, the updater keeps the current download and the last working version. It removes older downloads only when it can verify their signed records and file contents. Your menu launcher, manual downloads and files without a verifiable record stay in place.

A cancelled update, a failed launch or a full disk leaves the working copies intact. The app can reuse a complete download on retry. We tested these failures in isolated folders. The driver package is identical to PRE-ALPHA.11. If you already have `-32`, this update only changes the app.

- **Using alpha25 or alpha26?** Open the app with automatic updates enabled or choose **Check for updates**. Keep your existing launcher.
- **New installation or an older starter?** Download the [alpha27 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.12/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha27-x86_64.AppImage), check its SHA-256 against a trusted copy, make it executable and open it as your normal user. Update any existing menu shortcut.

Before installing or updating the driver, close games and controller tools. Setup needs system authorization and grants programs on your account access to all four motors. Restart if prompted. This experimental kernel driver can cause crashes, boot failures and data loss. Use a recoverable test system.

## Deutsch

Nach dem erfolgreichen Start einer neuen Version behält die App den aktuellen Download und die letzte funktionierende Version. Sie entfernt ältere Downloads nur, wenn der signierte Beleg und der Dateiinhalt übereinstimmen. Dein Starter im Anwendungsmenü, manuelle Downloads und Dateien ohne prüfbaren Beleg bleiben erhalten.

Bei Abbruch, fehlgeschlagenem Start oder voller SSD bleiben die funktionierenden Kopien erhalten. Einen vollständigen Download kann die App beim nächsten Versuch wiederverwenden. Wir haben diese Fehler in getrennten Testordnern nachgestellt. Das Treiberpaket ist identisch mit PRE-ALPHA.11. Wenn du bereits `-32` hast, wird nur die App aktualisiert.

- **Du verwendest alpha25 oder alpha26?** Öffne die App mit aktivierter Update-Automatik oder wähle **Updates prüfen**. Dein bisheriger Starter kann bleiben.
- **Erstinstallation oder älterer Starter?** Lade die [AppImage alpha27](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.12/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha27-x86_64.AppImage) herunter. Vergleiche die SHA-256-Prüfsumme mit einer vertrauenswürdigen Kopie, mache die Datei ausführbar und öffne sie als normaler Benutzer. Passe einen vorhandenen Menüeintrag an.

Schließe vor einer Treiberinstallation oder einem Treiberupdate Spiele und Controller-Programme. Die Einrichtung erfordert die Bestätigung im Systemdialog und gibt Programmen deines Kontos Zugriff auf alle vier Motoren. Starte neu, falls die App dazu auffordert. Der experimentelle Kernel-Treiber kann Abstürze, Startprobleme und Datenverlust verursachen. Verwende ein Testsystem, das du wiederherstellen kannst.

## Checksums

Run this command in the download folder. Compare the entire result with the first row below using a trusted copy of this guide. If it differs, do not open the file.

Führe diesen Befehl im Downloadordner aus. Vergleiche den vollständigen Wert mit der ersten Zeile der Tabelle in einer vertrauenswürdigen Kopie dieser Anleitung. Öffne die Datei nur bei Übereinstimmung.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha27-x86_64.AppImage
```

[Signed catalog · Signierter Katalog](../updates/compact.json) · Revision 11 · 23 January 2027 at 09:57:14 UTC

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/11f297ff524b35677cdc5f00be882fe6449147a3) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/974482e3312d4d2809c7d660c314e16a4d052427) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.12/SHA256SUMS)

Use the [public build guide](COMPACT_REBUILD.md) with the corresponding source archive.
The snapshot retains the instructions for the original local build. The last row
covers the checksum list itself.

Verwende zum Nachbauen die [öffentliche Anleitung](COMPACT_REBUILD.md) mit dem
Quellarchiv. Die mitgelieferte Anleitung beschreibt den lokalen Teststand.
Die letzte Zeile enthält die Prüfsumme der Liste selbst.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha27-x86_64.AppImage` | `0f9d91bc7249f69c8d59fb1981b70e2792f55ef7df9b82733ebd795e93399081` |
| `gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz` | `8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha27-Corresponding-Sources.tar.zst` | `04dd6da35ca34037426d7b13b9f982866dad8ab2efb7728c71696f1bbcd3883f` |
| `BUILD_INPUTS.json` | `599f3011086130138c30d33950090b9e5e3ee7a6fbd5eed059e7298d306d6850` |
| `DISTRIBUTION_LOCK.json` | `c9dc5d355216e622d243b0a3a87661cde1b7fe3d11a59cfbb2a807e3a9004584` |
| `RELEASE_NOTES.md` | `99ae67e953e5b8e119e006a18cb63602e5f225133dc987f5f9976af82622a27b` |
| `SHA256SUMS` | `ba02a1402e56c090f9e8f017fabd044aba18e68c2408407611dfcdd31ebb18e4` |
