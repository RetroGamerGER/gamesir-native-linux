# GameSir Native Linux PRE-ALPHA.13 · Automatic Menu Updates (Driver -32)

[English](#english) · [Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.13) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha28 · CachyOS and Garuda Linux · x86-64**

## English

After a verified update starts successfully, your GameSir menu entry opens the new version directly. The app keeps one working predecessor. If alpha26 already started alpha27 on your PC, updating to alpha28 keeps alpha27. A direct jump from alpha25 keeps alpha25.

This works with a verified original AppImage in `~/Applications` and the standard GameSir menu entry. The app uses the fixed name `GameSir-Control-Center.AppImage`. Custom commands and unrelated files stay untouched. An interrupted switch may temporarily leave extra copies. Reopen GameSir after restoring write access or freeing disk space.

- **Using alpha25, alpha26 or alpha27?** Open the app with automatic updates enabled or choose **Check for updates**. You can skip intermediate versions.
- **New installation or an older starter?** Download the [alpha28 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.13/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha28-x86_64.AppImage), verify its SHA-256 using a trusted copy of the release guide, make it executable and open it as your normal user. Point any existing shortcut at that file.

The driver matches PRE-ALPHA.12. A working `-32` needs no reinstall. Before driver setup, close games and controller tools. Setup needs system authorization and grants programs on your account access to all four motors. Restart if prompted. This experimental kernel driver can cause crashes, boot failures and data loss. Use a recoverable test system.

## Deutsch

Nach dem erfolgreichen Start eines geprüften Updates öffnet das GameSir-Menü direkt die neue Version. Eine funktionierende Vorgängerversion bleibt erhalten. Hat der Starter alpha26 schon alpha27 aktiviert, bleibt beim Wechsel auf alpha28 die alpha27 erhalten. Beim direkten Sprung von alpha25 bleibt die alpha25.

Das funktioniert mit einer überprüfbaren Originaldatei unter `~/Applications` und dem normalen GameSir-Menüeintrag. Die App verwendet den festen Namen `GameSir-Control-Center.AppImage`. Eigene Startbefehle und fremde Dateien bleiben unangetastet. Bei einer Unterbrechung können vorübergehend weitere Kopien bleiben. Öffne GameSir erneut, sobald wieder Schreibzugriff oder Platz auf der SSD verfügbar ist.

- **Du verwendest alpha25, alpha26 oder alpha27?** Öffne die App mit aktivierter Update-Automatik oder wähle **Updates prüfen**. Du kannst Zwischenversionen überspringen.
- **Erstinstallation oder älterer Starter?** Lade die [AppImage alpha28](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.13/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha28-x86_64.AppImage) herunter und vergleiche die SHA-256-Prüfsumme mit einer vertrauenswürdigen Kopie der Anleitung. Mache die Datei ausführbar und öffne sie als normaler Benutzer. Passe einen vorhandenen Menüeintrag an.

Der Treiber ist identisch mit PRE-ALPHA.12. Eine funktionierende `-32` braucht keine Neuinstallation. Schließe vor der Treibereinrichtung Spiele und Controller-Programme. Bestätige die Einrichtung im Systemdialog. Programme deines Kontos erhalten dabei Zugriff auf alle vier Motoren. Starte neu, falls die App dazu auffordert. Der experimentelle Kernel-Treiber kann Abstürze, Startprobleme und Datenverlust verursachen. Verwende ein Testsystem, das du wiederherstellen kannst.

## Checksums

Run this command in the download folder. Compare the entire result with the first row below using a trusted copy of this guide. If it differs, do not open the file.

Führe diesen Befehl im Downloadordner aus. Vergleiche den vollständigen Wert mit der ersten Zeile der Tabelle in einer vertrauenswürdigen Kopie dieser Anleitung. Öffne die Datei nur bei Übereinstimmung.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha28-x86_64.AppImage
```

[Signed catalog · Signierter Katalog](../updates/compact.json) · Revision 12 · 23 January 2027 at 11:21:59 UTC

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/0e141179b40a73d3648783e5debaab9627097959) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/974482e3312d4d2809c7d660c314e16a4d052427) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.13/SHA256SUMS)

Use the [public build guide](COMPACT_REBUILD.md) with the corresponding source archive.
The snapshot retains the instructions for the original local build. The last row
covers the checksum list itself.

Verwende zum Nachbauen die [öffentliche Anleitung](COMPACT_REBUILD.md) mit dem
Quellarchiv. Die mitgelieferte Anleitung beschreibt den lokalen Teststand.
Die letzte Zeile enthält die Prüfsumme der Liste selbst.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha28-x86_64.AppImage` | `33e97f4c7d40b0a87ea80be0277ba7b322efa74a5603e132bb6d2d5e7d95b7f8` |
| `gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz` | `8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha28-Corresponding-Sources.tar.zst` | `59e2fa9a9dadb66e2310aaa485ba3f00523701b900731251f81168cf26ece28f` |
| `BUILD_INPUTS.json` | `9ad24d60009d6d8763c5999cd96a2a14b931112bbb24e4fdb261cb99c22a0a56` |
| `DISTRIBUTION_LOCK.json` | `2fdb7429857295f50e1035312c42c8338916b8399226acaad70f76c6085ea849` |
| `RELEASE_NOTES.md` | `007f8a2bed457716a4712e2cc2e052f9ec49a97c2aa6d104ae35338f4a7a3544` |
| `SHA256SUMS` | `90492e223ff1fb3a0b3971c40793568b61907485b16de594291d7aefa896cc69` |
