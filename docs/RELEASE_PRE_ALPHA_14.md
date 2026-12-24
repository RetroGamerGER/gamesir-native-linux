# GameSir Native Linux PRE-ALPHA.14 · Direct xpad Handoff (Driver -35)

[English](#english) · [Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.14) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha31 · CachyOS and Garuda Linux · x86-64**

## English

**Pause** can now hand the G7 Pro receiver directly to Linux’s Xbox driver, `xpad`, even when its USB ID stays at `109c` or `106b`. Close games and controller tools first. The Control Center checks who owns the receiver and displays the result. Choose **Resume** to return to GameSir.

- One red G7 Pro (`109c`) on CachyOS switched to xpad in 1.24 seconds and back in 1.01 seconds with the receiver plugged in. Both sticks, both triggers, the D-pad and face buttons worked under xpad. Stick clicks were not recorded. All 1,300 native readings after resume succeeded.
- Dragon’s Dogma 2 (`106b`) remains a preview. The new handoff on that edition, ZZZ and Sunset BLVD was tested in simulation. [Optional hardware comparison](https://github.com/RetroGamerGER/gamesir-native-linux/blob/d49aa86f67a2e21f8dac0aa12d1d2d95d0eceb3d/docs/106B_RETURN_COMPARISON.md)
- For `109c` and `106b`, resume before updating or repairing the driver after a direct handoff. Uninstall still requires confirmed `100a/xpad` or a verified unplugged receiver. If a handoff fails, follow the app’s status and recovery instructions. Keep the saved state intact.

**Updating from alpha25 through alpha28?** Open the app with automatic updates enabled or choose **Check for updates**. For a first installation or older launcher, download just the [alpha31 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.14/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha31-x86_64.AppImage), verify its SHA-256, make it executable and open it as your normal user. Driver setup requires system authorization and grants programs on your account access to all four motors. Restart if prompted. This experimental kernel driver can cause crashes, boot failures and data loss. Use a recoverable test system.

## Deutsch

Mit **Pausieren** kann der G7 Pro jetzt direkt an den Linux-Xbox-Treiber `xpad` wechseln, auch wenn der Empfänger seine USB-Kennung `109c` oder `106b` behält. Schließe vorher Spiele und Controller-Programme. Die App prüft, welcher Treiber den Empfänger übernommen hat, und zeigt das Ergebnis an. Mit **Fortsetzen** wechselst du zurück zu GameSir.

- Beim roten G7 Pro (`109c`) unter CachyOS dauerte der Wechsel zu xpad 1,24 Sekunden und die Rückkehr 1,01 Sekunden. Der Empfänger blieb eingesteckt. Beide Sticks, beide Trigger, das Steuerkreuz und die Aktionstasten lieferten Eingaben. Stick-Klicks wurden nicht erfasst. Nach der Rückkehr gelangen alle 1.300 Abfragen.
- Die Dragon’s Dogma 2 Edition (`106b`) bleibt in der Testphase. Die Übergabe mit dem neuen Treiber haben wir bei dieser Edition, ZZZ und Sunset BLVD simuliert. [Anleitung zum freiwilligen Vergleichstest](https://github.com/RetroGamerGER/gamesir-native-linux/blob/d49aa86f67a2e21f8dac0aa12d1d2d95d0eceb3d/docs/106B_RETURN_COMPARISON.md)
- Bei `109c` und `106b` nach einer direkten Übergabe vor Treiberupdate oder Reparatur zuerst **Fortsetzen** wählen. Die Deinstallation setzt weiterhin bestätigtes `100a/xpad` oder einen nachweislich abgezogenen Empfänger voraus. Falls die Übergabe scheitert, folge den Hinweisen der App und behalte den gespeicherten Zustand bei.

**Du nutzt alpha25 bis alpha28?** Öffne die App mit aktivierter Update-Automatik oder wähle **Updates prüfen**. Für eine Erstinstallation oder einen älteren Starter reicht die [AppImage alpha31](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.14/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha31-x86_64.AppImage). Prüfe die SHA-256-Summe, mache die Datei ausführbar und öffne sie als normaler Benutzer. Bestätige die Treibereinrichtung im Systemdialog. Programme deines Kontos erhalten dabei Zugriff auf alle vier Motoren. Starte neu, falls die App dazu auffordert. Der experimentelle Kernel-Treiber kann Abstürze, Startprobleme und Datenverlust verursachen. Verwende ein Testsystem, das du wiederherstellen kannst.

## Checksums

Run this command in the download folder. Compare the entire result with the first row below using a trusted copy of this guide. If it differs, do not open the file.

Führe diesen Befehl im Downloadordner aus. Vergleiche den vollständigen Wert mit der ersten Zeile der Tabelle in einer vertrauenswürdigen Kopie dieser Anleitung. Öffne die Datei nur bei Übereinstimmung.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha31-x86_64.AppImage
```

[Signed catalog · Signierter Katalog](../updates/compact.json) · Revision 13 · 23 January 2027 at 14:55:33 UTC

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/d49aa86f67a2e21f8dac0aa12d1d2d95d0eceb3d) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/738272e5786e7b0c58d91d9ad70ca2eda719ec92) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.14/SHA256SUMS)

Use the [public build guide](COMPACT_REBUILD.md) with the corresponding source archive.
The source kit includes the previous alpha28 guide. The last row
covers the checksum list itself.

Verwende zum Nachbauen die [öffentliche Anleitung](COMPACT_REBUILD.md) mit dem
Quellarchiv. Die mitgelieferte Anleitung beschreibt noch alpha28.
Die letzte Zeile enthält die Prüfsumme der Liste selbst.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha31-x86_64.AppImage` | `b1a9fedadf164b54153628516c142db3d62b99fe1ea1d5dfa0787059c4844ffe` |
| `gamesir-native-dkms-0.1.0.alpha3-35-x86_64.pkg.tar.gz` | `acd1cd405cdc03d4d4800faf73823b48e9d1095275f2640054043459b2368f99` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha31-Corresponding-Sources.tar.zst` | `2cdd274dce0b3e5d48b311e4e140d108330414e7c2b4d322678b398f2dbd89ed` |
| `BUILD_INPUTS.json` | `f514141cb373c10f8b04d98768b2aa03a909f398cadc5141f6c25b754d40c9a2` |
| `DISTRIBUTION_LOCK.json` | `1b8755ea0e6c186c4874eeca6855d8d90057be6803d0b6d7b6568c98e3a25f80` |
| `RELEASE_NOTES.md` | `85f515b1e09f63470fb5caa04ab1ff310f50d12da3b78335eaa01fa3c4da4f08` |
| `SHA256SUMS` | `dded38f177b60b7ef36573573c836b39840e9bd82f54f2fab2d37590c44e9f6f` |
