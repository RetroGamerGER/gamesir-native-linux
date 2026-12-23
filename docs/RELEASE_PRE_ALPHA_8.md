# GameSir Native Linux PRE-ALPHA.8 · G7 Pro Family Support (Driver -28)

[Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha21** includes driver `0.1.0.alpha3-28` and the calibration
helper for x86-64 CachyOS and Garuda Linux desktops. This experimental
driver can cause freezes, boot failures and data loss. Use a test system
you can recover.

The standard G7 Pro (`109c`), Zenless Zone Zero (`105e`) and Dragon’s Dogma 2
(`106b`) now share guided stick calibration and four motor controls over
2.4 GHz. Thanks to [tit4nnub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
for the Dragon’s Dogma 2 patch and USB captures. Tests of these features
on `106b` used simulated devices. Issue #2 remains open for hardware testing.

## Download and verify

1. Download the [alpha21 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.8/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21-x86_64.AppImage).
   Keep your existing driver installed. The [update check](COMPACT_UPDATES.md)
   reports new versions. You replace the AppImage yourself.
2. Run the command below in the download folder. Compare the full result
   with the AppImage row in the [checksum table](#checksums). Stop if they
   differ. For a first download, confirm the origin and digest through a
   source you already trust.
3. Close games and controller tools. Leave the receiver plugged in. Make
   the verified file executable and open it as your normal desktop user.
   Enter your password only in the system dialog. If your menu still opens
   an older copy, point its shortcut to alpha21. The app grants programs
   on your account access to all four motors. Calibration starts only
   when you request it.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21-x86_64.AppImage
```

On CachyOS, the update from `-26` to `-28` worked without a reboot.
The standard receiver stayed plugged in and idle. After a later reboot, all
50 readings included stick, trigger and gyro data. An active wireless
connection during that upgrade and a fresh Garuda installation still
need hardware testing. [Test details](RELEASE_AUDIT.md)

## Deutsch

[Dateien und Versionshinweise](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.8) · [Einrichtung und Hilfe](DESKTOP_SETUP.md#bedienung)

**Control Center alpha21** enthält den Treiber `0.1.0.alpha3-28` und die
Kalibrierungshilfe für CachyOS und Garuda Linux auf x86-64. Der experimentelle
Treiber kann Abstürze, Startprobleme und Datenverlust verursachen. Verwende
ein Testsystem, das du wiederherstellen kannst.

Die geführte Stick-Kalibrierung und die vier Vibrationsmotoren sind über
2,4-GHz-Funk für den G7 Pro (`109c`), die Zenless Zone Zero Edition (`105e`)
und die Dragon’s Dogma 2 Edition (`106b`) verfügbar. Danke an
[tit4nnub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
für den Patch und die USB-Mitschnitte. Bei `106b` wurden diese Funktionen
mit simulierten Geräten geprüft. Issue #2 bleibt bis zum Hardwaretest offen.

1. Lade die [AppImage alpha21](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.8/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21-x86_64.AppImage)
   herunter. Lass den Treiber installiert. Die [Update-Prüfung](COMPACT_UPDATES.md#deutsch)
   zeigt neue Versionen an. Die AppImage selbst tauschst du aus.
2. Führe im Download-Ordner den folgenden Befehl aus. Vergleiche das
   vollständige Ergebnis mit der AppImage-Zeile in der [Tabelle](#checksums).
   Bei Abweichungen lass die Datei geschlossen. Bestätige beim ersten
   Download Herkunft und Prüfsumme über eine bereits vertraute Quelle.
3. Schließe Spiele und Controller-Programme. Lass den Empfänger eingesteckt.
   Mach die geprüfte AppImage ausführbar und öffne sie als normaler Benutzer.
   Gib dein Passwort nur im Systemdialog ein. Falls das Startmenü die alte
   App öffnet, ändere die Verknüpfung auf alpha21. Programme deines
   Kontos erhalten Zugriff auf die vier Motoren. Die Kalibrierung
   startest du separat.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21-x86_64.AppImage
```

Auf CachyOS gelang das Update von `-26` auf `-28` ohne Neustart. Der
Standardempfänger blieb eingesteckt und war im Ruhemodus. Nach einem
späteren Neustart lieferten alle 50 Abfragen Stick-, Trigger- und Gyrodaten.
Ein Update mit aktiver Funkverbindung und die Neuinstallation auf Garuda
müssen noch am Gerät geprüft werden. [Testdetails](RELEASE_AUDIT.md)

<a id="checksums"></a>

## SHA-256 · Prüfsummen

[Signed update catalog · Signierter Update-Katalog](../updates/compact.json) · Revision 7

The last row gives the checksum of the six-file list itself.

Die letzte Zeile zeigt die Prüfsumme der Liste mit den sechs Dateien.

[Build source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/b2a806691bbbdbcbedac9c021eb4630d842b3c36) · [Build instructions](COMPACT_REBUILD.md) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.8/SHA256SUMS)

Use the **Corresponding-Sources.tar.zst** download for the complete build kit.

Das Archiv **Corresponding-Sources.tar.zst** enthält alle zugehörigen
Quellen und Bauanleitungen.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21-x86_64.AppImage` | `0d577f0599f423150c896cd7ce68c7c06dfd06bfff0b719ee3cb7c8eb0a9a1f0` |
| `gamesir-native-dkms-0.1.0.alpha3-28-x86_64.pkg.tar.gz` | `a6905f2aa786fcb42fa9f08a47cc489ab4bf9def0ab5deddd31fb8d8844f9639` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21-Corresponding-Sources.tar.zst` | `05e337024ff857235732b8e74d9f1fefd9c267f232d4d0e8823179340c32d892` |
| `BUILD_INPUTS.json` | `cd5b810f63d82e26a2abbd7fdebfd33dbe5a1e980df9d250840c07347af1aae2` |
| `DISTRIBUTION_LOCK.json` | `78e613ae3d1c201d49338cfa56515da50fda283176779e561419cbd8407cd1a4` |
| `RELEASE_NOTES.md` | `086f3d335553f8ec3702c4cecce3f3f8c3e1c8994a107f41e995ac5321091592` |
| `SHA256SUMS` | `30164f40de883296f3f1512da5b01caf230d4659566137c8fc9ad28d4e0163ef` |
