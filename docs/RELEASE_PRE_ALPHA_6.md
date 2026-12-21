# PRE-ALPHA.6 · Control Center alpha18 and driver -25

[Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.6) · [Setup and recovery](DESKTOP_SETUP.md)

This experimental release targets experienced testers with a GameSir G7 Pro,
its 2.4 GHz receiver and an x86-64 CachyOS or Garuda Linux desktop. Have a
recovery path available. A kernel fault can cause a freeze or boot failure.

## Check the download

Download the AppImage from the project release. The driver and calibration
helper are included. Before running it, open a terminal in the download
folder and run this read-only check.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha18-x86_64.AppImage
```

The result must match the full AppImage digest in the table below. Stop if
it differs. A checksum detects changes to the file. For your first download,
confirm the project and digest through a source you already trust. The
[in-app signature check](COMPACT_UPDATES.md) verifies update information
after launch. It cannot authenticate the app you just opened.

After checking the file, make it executable in the file manager and open it
as your desktop user. The system can request authorization for driver setup.
If you are upgrading from alpha2, download alpha18 once to use the new key.
A working installation may stay in place.

## Deutsch

[Dateien und Versionshinweise](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.6) · [Einrichtung und Hilfe](DESKTOP_SETUP.md#bedienung)

Diese experimentelle Version ist für erfahrene Tester gedacht. Ein
Treiberfehler kann den Rechner blockieren oder den Systemstart verhindern.
Verwende ein Testsystem, das du wiederherstellen kannst.

Lade die AppImage aus der Veröffentlichung dieses Projekts herunter.
Treiber und Kalibrierungshilfe sind bereits enthalten. Öffne im
Download-Ordner ein Terminal und prüfe vor dem ersten Start die Datei.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha18-x86_64.AppImage
```

Vergleiche das Ergebnis vollständig mit der ersten Zeile der Tabelle.
Bei Abweichungen lass die Datei geschlossen. Eine Prüfsumme erkennt
Veränderungen. Bestätige für den ersten Start die Herkunft und den Wert
über eine Quelle, der du bereits vertraust. Die [Signaturprüfung in der
App](COMPACT_UPDATES.md#deutsch) greift erst nach dem Öffnen.

Mach die geprüfte AppImage in den Dateieigenschaften ausführbar und öffne
sie als normaler Benutzer. Gib dein Passwort nur in der Systemabfrage ein.
Für den Wechsel von alpha2 lädst du alpha18 wegen des neuen Schlüssels
einmal direkt herunter. Eine bestehende Installation kann bleiben.

## SHA-256

| File / Datei | SHA-256 |
| --- | --- |
| AppImage alpha18 | `fc8d4893b92f4632db1c429dcdbfdc4da1dd4d3aa8629b6980d11f561fe2b2c4` |
| DKMS -25 | `7e092a7fc6b196ccb538365dce45e8fe1cb38f45a7af8cd29d914ee3333255d3` |
| Corresponding Sources | `4e7eb2a458954cfe2390099bccbd924b0a789e8c2dd04b3974f68cbdfe0c6d5b` |

[SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.6/SHA256SUMS) ·
[Build instructions](COMPACT_REBUILD.md) · [Test coverage](RELEASE_AUDIT.md)

The [tagged source snapshot](https://github.com/RetroGamerGER/gamesir-native-linux/tree/9807bdd91588d2158b1cfa67c6b6a25065cdb480)
predates the publication links and catalog. Use the **Corresponding-Sources.tar.zst**
release asset for the complete build kit including runtime sources and notices.
GitHub's automatic source archives cover the Git tree only.
