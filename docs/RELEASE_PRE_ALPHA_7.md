# GameSir Native Linux PRE-ALPHA.7 · Shutdown & Reboot Fix (Driver -26)

[Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha19** includes driver `0.1.0.alpha3-26` for x86-64
CachyOS and Garuda Linux desktops. This experimental driver can cause
freezes, boot failures and data loss. Use a test system you can recover.

## What changed

With a standard G7 Pro receiver (`3537:109c`) connected, the GameSir
service could hold up shutdown for about 75 seconds. During a system
shutdown or reboot, the service now checks that the session on that
specific receiver has ended. Manual stops and uninstalling still require
the usual device return checks. [Hardware and simulated tests](RELEASE_AUDIT.md)

**Using alpha18?** Download alpha19 directly. The signed update check
reports versions. It cannot replace your AppImage. Keep driver `-25`
installed and leave the receiver plugged in. Close games and controller
tools before opening alpha19. After verification, the app offers the
update. The connection may drop briefly. Restart only if requested.

## Check the download

Download the AppImage and [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.7/SHA256SUMS)
from the same release. Open a terminal in the download directory and run
the following command. It checks the AppImage only.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha19-x86_64.AppImage
```

Compare the complete result with the AppImage entry in `SHA256SUMS`.
Stop if it differs. For a first download, confirm the origin and digest
through a source you already trust. Checksums alone cannot authenticate
the publisher. The [in-app check](COMPACT_UPDATES.md) verifies update
information after launch.

Make the verified file executable and open it as your normal desktop
user. Only enter your password in the system prompt. The AppImage also
includes the calibration helper. Skip the standalone driver package
when using the AppImage.

## Deutsch

[Dateien und Versionshinweise](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7) · [Einrichtung und Hilfe](DESKTOP_SETUP.md#bedienung)

**Control Center alpha19** enthält Treiber `-26` für CachyOS und Garuda
Linux auf x86-64. Der experimentelle Treiber kann Abstürze, Startprobleme
und Datenverlust verursachen. Verwende ein Testsystem mit einer
Wiederherstellungsmöglichkeit.

Mit eingestecktem Standardempfänger des G7 Pro (`3537:109c`) konnte der
Dienst das Herunterfahren um rund 75 Sekunden verzögern. Beim Ausschalten
und Neustarten des Rechners prüft er jetzt, ob die Sitzung auf genau
diesem Empfänger beendet wurde. Beim manuellen Stopp und bei der
Deinstallation prüft er wie bisher die Rückgabe des Geräts.

**Du nutzt schon alpha18?** Lade alpha19 direkt herunter. Die
[Update-Prüfung](COMPACT_UPDATES.md#deutsch) zeigt Versionsinformationen
an. Die AppImage selbst tauschst du durch den neuen Download aus.
Lass Treiber `-25` installiert und den Empfänger eingesteckt.

Lade die AppImage und [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.7/SHA256SUMS)
aus derselben Veröffentlichung herunter. Prüfe die Datei im Download-Ordner.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha19-x86_64.AppImage
```

Vergleiche das vollständige Ergebnis mit dem Eintrag für die AppImage in
`SHA256SUMS`. Bei Abweichungen lass die Datei geschlossen. Bestätige für
den ersten Download die Herkunft und den Wert über eine Quelle, der du
bereits vertraust. Eine Prüfsumme allein belegt die Herkunft nicht.

Schließe Spiele und Controller-Programme. Mach die geprüfte AppImage
ausführbar und öffne sie als normaler Benutzer. Nach erfolgreicher Prüfung
bietet die App das Update an. Gib dein Passwort nur in der Systemabfrage
ein. Die Verbindung kann kurz aussetzen. Einen angeforderten Neustart
führst du selbst aus. Die AppImage enthält auch die Kalibrierungshilfe.
Eine separate Treiberinstallation entfällt.

## Sources and verification

[Build instructions](COMPACT_REBUILD.md) · [Test coverage](RELEASE_AUDIT.md) ·
[Release files](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.7)

Use the **Corresponding-Sources.tar.zst** asset for the complete build kit
with the exact driver inputs, runtime sources and notices. GitHub's automatic
source archives cover the Git tree only.

## SHA-256 · Prüfsummen

The tag points to the exact build source. The [signed catalog](../updates/compact.json)
and [public download record](evidence/PRE_ALPHA7_PUBLICATION_20261223.json)
are on `main`.

[Build source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/a547faf136bd88fd25cedc2e7197f429cc4a537a) · [All checksums](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.7/SHA256SUMS)

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha19-x86_64.AppImage` | `b11fb05627ece6a9f64accab2fe7310471e2080b12b4bb38b8f4278e59e71677` |
| `gamesir-native-dkms-0.1.0.alpha3-26-x86_64.pkg.tar.gz` | `6d425c2723e526a62548eaec406c52ea4fa02069689f20e35ae0fcb18e9f8183` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha19-Corresponding-Sources.tar.zst` | `c568d735bee3a169d94d08920e3700b9bfa7092e158f99d78bc3d0607d14884f` |
