# GameSir Native Linux PRE-ALPHA.9 · Live Gyro Cube & Receiver Recovery (Driver -30)

[Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.9) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha23** includes driver `0.1.0.alpha3-30` and the calibration
helper for x86-64 CachyOS and Garuda Linux desktops. This experimental
driver can cause freezes, boot failures and data loss. Use a test system
you can recover.

Open **Test gyro** to see a cube turn with the controller. **Recenter**
resets only the view. Rotation is relative, the scale is experimental
and the display can drift. The standard G7 Pro receiver can now reconnect
after a service restart when the handover and the USB interface are verified.

## Download and verify

1. Download the [alpha23 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.9/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage).
   Keep your existing driver installed. The [update check](COMPACT_UPDATES.md)
   reports new versions. You replace the AppImage yourself.
2. Run the command below in the download folder. Compare the full result
   with the AppImage row in the [checksum table](#checksums). Stop if they
   differ. For a first download, confirm the origin and digest through a
   source you already trust.
3. Close games and controller tools. Leave the receiver plugged in. Make
   the verified file executable and open it as your normal desktop user.
   Enter your password only in the system dialog. If your menu still opens
   an older copy, point its shortcut to alpha23. The app grants programs
   on your account access to all four motors. Calibration starts only
   when you request it.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage
```

On CachyOS, the active standard receiver (`3537:109c`) stayed plugged in
during the upgrade from the local `-29` build. After a separate service
restart, the gap between valid sensor readings was 2.564 s. During a
later PC reboot the service stopped in 1.28 s. After startup and
controller power-on all 100 input checks passed.

The direct upgrade from `-28`, a previously blocked session at shutdown
and the `106b` service restart were simulated. A fresh Garuda installation
and [Dragon’s Dogma 2 recovery](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
still need hardware tests. [Test details](RELEASE_AUDIT.md)

## Deutsch

[Dateien und Versionshinweise](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.9) · [Einrichtung und Hilfe](DESKTOP_SETUP.md#bedienung)

**Control Center alpha23** enthält den Treiber `0.1.0.alpha3-30` und die
Kalibrierungshilfe für CachyOS und Garuda Linux auf x86-64. Der experimentelle
Treiber kann Abstürze, Startprobleme und Datenverlust verursachen. Verwende
ein Testsystem, das du wiederherstellen kannst.

Unter **Gyro testen** dreht sich ein Würfel mit dem Controller. **Zentrieren**
setzt nur die Ansicht zurück. Die Anzeige ist relativ und kann mit der Zeit
abweichen. Die Skalierung ist experimentell. Nach einem Dienstneustart kann
der Treiber den Standardempfänger wieder übernehmen, wenn die Übergabe und
die USB-Schnittstelle eindeutig bestätigt sind.

1. Lade die [AppImage alpha23](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.9/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage)
   herunter. Lass den Treiber installiert. Die [Update-Prüfung](COMPACT_UPDATES.md#deutsch)
   zeigt neue Versionen an. Die AppImage selbst tauschst du aus.
2. Führe im Download-Ordner den folgenden Befehl aus. Vergleiche das
   vollständige Ergebnis mit der AppImage-Zeile in der [Tabelle](#checksums).
   Bei Abweichungen lass die Datei geschlossen. Bestätige beim ersten
   Download Herkunft und Prüfsumme über eine bereits vertraute Quelle.
3. Schließe Spiele und Controller-Programme. Lass den Empfänger eingesteckt.
   Mach die geprüfte AppImage ausführbar und öffne sie als normaler Benutzer.
   Gib dein Passwort nur im Systemdialog ein. Falls das Startmenü die alte
   App öffnet, ändere die Verknüpfung auf alpha23. Programme deines
   Kontos erhalten Zugriff auf die vier Motoren. Die Kalibrierung
   startest du separat.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage
```

Auf CachyOS blieb der aktive Standardempfänger (`3537:109c`) beim Wechsel von
der lokalen `-29` eingesteckt. Bei einem zusätzlichen Dienstneustart lagen
2,564 s zwischen den gültigen Sensormessungen. Beim späteren PC-Neustart
stoppte der Dienst in 1,28 s. Nach dem Hochfahren und Einschalten des
Controllers waren alle 100 Eingabeprüfungen erfolgreich.

Der direkte Wechsel von `-28`, eine bereits gesperrte Sitzung beim Herunterfahren
und der Dienstneustart mit `106b` wurden simuliert. Die Neuinstallation auf
Garuda und der Test der Dragon’s Dogma 2 Edition aus
[Issue #2](https://github.com/RetroGamerGER/gamesir-native-linux/issues/2)
stehen am Gerät noch aus. [Testdetails](RELEASE_AUDIT.md)

<a id="checksums"></a>

## SHA-256 · Prüfsummen

[Signed update catalog · Signierter Update-Katalog](../updates/compact.json) · Revision 8

The last row gives the checksum of the six-file list itself.

Die letzte Zeile zeigt die Prüfsumme der Liste mit den sechs Dateien.

[Build source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/3eba7d2c035cf8a09f163e5f7fa28e88ebb37944) · [Build instructions](COMPACT_REBUILD.md) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.9/SHA256SUMS)

Use **Corresponding-Sources.tar.zst** with the [alpha23 build guide](COMPACT_REBUILD.md).
The source archive preserves the tested snapshot, including the previous
guide for alpha21.

Zum Nachbauen der alpha23 verwende **Corresponding-Sources.tar.zst** und die
[aktualisierte Anleitung](COMPACT_REBUILD.md). Im unveränderten Quellarchiv
liegt noch die Anleitung für alpha21.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-x86_64.AppImage` | `bcc8b4f12673e3cce48a98362e6f4e19986a1f9ad2636cb19c81335bea5b7a21` |
| `gamesir-native-dkms-0.1.0.alpha3-30-x86_64.pkg.tar.gz` | `adaad8ae510a9ba01273fae42f0bd60690ba1d25c8a0d1dc6d7e81377a1b2aff` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23-Corresponding-Sources.tar.zst` | `688c4c21b2d97924ec2feed9d79c58b1e5aa6d42301b7d840145f862759e233d` |
| `BUILD_INPUTS.json` | `5a6e13d5caf86084fabc5a592eb5cb6dcba8ae9d2bcefe039de2a02b27b9db55` |
| `DISTRIBUTION_LOCK.json` | `b083e5432be84fec4933c85bd2164cb019530956a993ea509ba3ad5f1332ab19` |
| `RELEASE_NOTES.md` | `a5e729bc509e25f4b440b32a6016d6a48e76e635f4250c8e95979cc63b154e3a` |
| `SHA256SUMS` | `819bfbaec53c09ae1d8a2ac655aafb5b36aa8759ee6603e0ae0f4a9f02b6c718` |
