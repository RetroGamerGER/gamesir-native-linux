# GameSir Native Linux PRE-ALPHA.10 · Automatic Updates & Receiver Status (Driver -31)

[English](#english) · [Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.10) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha25 · Driver 0.1.0.alpha3-31 · CachyOS and Garuda Linux · x86-64**

## English

**Experimental kernel driver.** A crash or boot failure can cause data loss. Use a test system you can recover.

### Install or upgrade

1. **Coming from alpha23 or earlier?** Download [alpha25 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.10/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25-x86_64.AppImage) once and update your menu shortcut. Compare the SHA-256 with the [checksums](#checksums) from a trusted copy. The driver and calibration helper are included.
2. Close games and controller tools. Keep the receiver plugged in. Make the file executable and open it as your normal desktop user. Confirm driver setup in the system prompt. The controller may disconnect briefly. Restart if prompted. Programs on your account gain access to all four motors. Calibration starts separately.
3. Starting with alpha25, the app checks the signed GitHub catalog at launch and automatically downloads and opens a verified newer version when available. The original launcher stays in place. You can disable automatic checks under **Check for updates**. A manual check can still download and open an update. Driver changes require system authorization.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25-x86_64.AppImage
```

### Receiver status

The app distinguishes a saved pause, waiting for the controller and an unsuccessful return to the stock driver. A saved pause survives reboot. Turn the controller on if the receiver is waiting. Resume only if you want to reactivate the driver. Driver `-31` can end a specific already timed-out handover sooner while preserving the failure and the block.

On CachyOS the standard receiver (`3537:109c`) stayed plugged in during the upgrade from `-30` without a reboot. During a later reboot the service stopped in 1.25 s. All 50 input checks passed after startup. The failure path and the handoff to a future app were simulated. The [106b hardware reports](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2) cover `-30`. A fresh Garuda hardware installation remains unverified.

## Deutsch

**Experimenteller Kernel-Treiber.** Abstürze, Startprobleme und Datenverlust sind möglich. Verwende ein Testsystem, das du wiederherstellen kannst.

1. **Von alpha23 oder älter kommend** lädst du die [AppImage alpha25](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.10/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25-x86_64.AppImage) einmal selbst herunter und passt deinen Menüeintrag an. Vergleiche die SHA-256-Prüfsumme mit einer vertrauenswürdigen Kopie der [Prüfsummen](#checksums). Treiber und Kalibrierungshilfe sind enthalten.
2. Schließe Spiele und Controller-Programme. Lass den Empfänger eingesteckt. Mache die Datei ausführbar und öffne sie als normaler Benutzer. Bestätige die Einrichtung im Systemdialog. Die Verbindung kann kurz aussetzen. Starte neu, falls die App dazu auffordert. Programme deines Kontos erhalten Zugriff auf alle vier Motoren. Die Kalibrierung startest du separat.
3. Ab alpha25 prüft die App beim Start den signierten GitHub-Katalog. Sie lädt eine verfügbare neuere Version automatisch herunter und öffnet sie nach der Prüfung. Der ursprüngliche Starter bleibt erhalten. Unter **Updates prüfen** kannst du die Automatik abschalten. Die manuelle Suche kann weiterhin Updates laden und öffnen. Änderungen am Treiber erfordern die Freigabe über den Systemdialog.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25-x86_64.AppImage
```

Die App zeigt an, ob der Treiber pausiert ist, der Empfänger auf den Controller wartet oder die Rückgabe an den Standardtreiber fehlgeschlagen ist. Eine Pause bleibt beim Neustart erhalten. Wenn der Empfänger wartet, schalte den Controller ein. Setze den Treiber nur fort, wenn du ihn wieder nutzen möchtest. Bei einer bestimmten bereits abgelaufenen Rückgabe kann `-31` den Dienst schneller beenden. Fehlermeldung und Sperre bleiben erhalten.

Auf CachyOS blieb der Standardempfänger beim Update von `-30` eingesteckt. Das Update gelang ohne Neustart. Beim späteren Neustart stoppte der Dienst in 1,25 s. Danach waren alle 50 Eingabeprüfungen erfolgreich. Der Fehlerfall und der Wechsel auf eine künftige App-Version wurden simuliert. Die Hardwareberichte für `106b` beziehen sich auf `-30`. Eine Neuinstallation auf echter Garuda-Hardware steht noch aus.

[More about automatic updates · Automatische Updates](COMPACT_UPDATES.md) · [Test details · Testdetails](RELEASE_AUDIT.md)

<a id="checksums"></a>

## SHA-256 · Prüfsummen

[Signed update catalog · Signierter Update-Katalog](../updates/compact.json) · Revision 9

[Build source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/c289ee9c22f0b65916e716f64304162d5d99f73d) · [Build instructions](COMPACT_REBUILD.md) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.10/SHA256SUMS)

Use **Corresponding-Sources.tar.zst** with the [alpha25 build guide](COMPACT_REBUILD.md).
The source archive preserves the tested snapshot, including the previous
guide for alpha23. The last row gives the checksum of the six-file list itself.

Zum Nachbauen der alpha25 verwende **Corresponding-Sources.tar.zst** und die
[aktualisierte Anleitung](COMPACT_REBUILD.md). Im Quellarchiv liegt noch die
Anleitung für alpha23. Die letzte Zeile zeigt die Prüfsumme der Liste selbst.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25-x86_64.AppImage` | `79061c1a2bf3562db38237576ef70dc487b6d546b6c29c4450126c014f99e788` |
| `gamesir-native-dkms-0.1.0.alpha3-31-x86_64.pkg.tar.gz` | `a73c16486a7de582364e87645a25e65310b037b3d200a48cdc673285f6f60fd7` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25-Corresponding-Sources.tar.zst` | `e2e0381e55f93f6eb5f06aa1ac97788a7dcf8fa87588a7a4a6dece357dc29136` |
| `BUILD_INPUTS.json` | `2c16c93109cd976bfac774ca2934a7ad12de9ecde244e07623de91e11367390a` |
| `DISTRIBUTION_LOCK.json` | `a9b8cf128a892819b7587e06e9908526a0124f838cef5c1f180be292346b62a0` |
| `RELEASE_NOTES.md` | `99212d8635512c89b3541af01155023bdeccf6df0afc065aa62b303d99654b4b` |
| `SHA256SUMS` | `a3c2f42fb644860492a340da1501ac77a40d4d251799700982debba691dbdc68` |
