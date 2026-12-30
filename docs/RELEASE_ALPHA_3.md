# GameSir Native Linux ALPHA.3 · G7 Pro 8K Gyro and Controller Profiles (Driver -44)

> [!IMPORTANT]
> **G7 Pro 8K requires XInput for GameSir features.** For the 10b8 USB ID, follow the illustrated mode guide. Hold View and Menu together for two seconds, then release both. Check the detected mode before doing this again.
>
> **Der G7 Pro 8K braucht für die GameSir-Funktionen XInput.** Bei der USB-Kennung 10b8 zeigt die App die Tastenkombination im Bild. Halte Ansicht und Menü gemeinsam zwei Sekunden gedrückt und lasse beide los. Prüfe danach zuerst den erkannten Modus.

**[Download ALPHA.3 · AppImage alpha46](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.18/GameSir-Control-Center-ALPHA-0.1.0.alpha46-x86_64.AppImage)** · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.18/SHA256SUMS) · CachyOS & Garuda Linux · x86-64

[GitHub release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.18) · [Deutsch](#deutsch) · [Checksums](#checksums) · [Receiver profiles](G7_PRO_VARIANTS.md)

## English

- **G7 Pro 8K** now has native motion and extra buttons with the app closed. The app reads available profiles and live input automatically and includes a 3D gyro cube. The Phantom Blade Zero was tested on real hardware during development, including Steam and Eden with the app closed on driver -39 and a wireless XInput test on -43. Other 8K editions remain experimental. [Setup and limitations](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/G7_PRO_8K.md)
- **Standard G7 Pro** shows controller and receiver firmware when available. Edit stick and trigger curves, D-pad options, vibration modes and gyro mapping. Experimental trigger calibration is limited to the ZZZ receiver (105e). The app does not flash firmware.
- **Interface** keeps the bottom controls visible after an 8K setup. The switch to the 8K is now in the header. Background status checks no longer routinely disable the controls.
- **Hardware results** on the red G7 Pro (109c) with -44 include all 21 buttons and directions, both sticks and triggers, motion, all four motors and a verified profile change and restore. One read of profile 3 timed out. All four profiles were readable on the next pass. Unrecognized settings stay protected.

[Download the AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.18/GameSir-Control-Center-ALPHA-0.1.0.alpha46-x86_64.AppImage) · [Setup and recovery](DESKTOP_SETUP.md)

## Deutsch

- **G7 Pro 8K** liefert Gyro und Zusatztasten auch bei geschlossener App. Die App liest verfügbare Profile und Live-Eingaben automatisch und zeigt den Gyro als 3D-Würfel. Die Phantom Blade Zero wurde während der Entwicklung an echter Hardware geprüft, unter anderem in Steam und Eden bei geschlossener App mit -39 und per Funk in XInput mit -43. Die übrigen 8K-Editionen bleiben experimentell. [Einrichtung und Grenzen](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/G7_PRO_8K.md)
- **Normaler G7 Pro** zeigt die Firmware von Controller und Empfänger an, sofern verfügbar. Neu sind weitere Einstellungen für Stick- und Triggerkurven, Steuerkreuz, Vibration und Gyro-Belegung. Die experimentelle Triggerkalibrierung ist auf den ZZZ-Empfänger (105e) beschränkt. Die App installiert keine Firmware.
- **Oberfläche** zeigt die unteren Buttons auch nach einer 8K-Einrichtung vollständig. Der Wechsel zum 8K sitzt in der Kopfzeile. Die regelmäßige Statusabfrage sperrt die Bedienung nicht mehr bei jeder Prüfung.
- **Praxistest** am roten G7 Pro (109c) mit -44 bestätigte alle 21 Tasten und Richtungen, Sticks, Trigger, Bewegung, vier Motoren sowie das Speichern und Wiederherstellen eines Profilwerts. Beim Lesen von Profil 3 gab es einmal eine Zeitüberschreitung. Danach ließen sich alle vier Profile auslesen. Unbekannte Einstellungen bleiben geschützt.

[AppImage herunterladen](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.18/GameSir-Control-Center-ALPHA-0.1.0.alpha46-x86_64.AppImage) · [Einrichtung und Wiederherstellung](DESKTOP_SETUP.md#bedienung)

## Update

**EN** · Open a published version from alpha25 onwards with automatic updates enabled. For older versions or a first installation, download the ALPHA AppImage. The PRE-ALPHA file is identical and keeps older updaters working. For a pending 8K driver update check **Driver & G7 Pro → Manage driver → Repair**. Close games, verify the download and run as a normal user. This experimental kernel driver can cause crashes, boot problems or data loss. Use a recoverable system and restart if prompted.

**DE** · Starte eine veröffentlichte Version ab alpha25 mit aktivierter Update-Automatik. Bei älteren Versionen oder der Erstinstallation lade die ALPHA-AppImage herunter. Die identische PRE-ALPHA-Datei erhält den bisherigen Updateweg. Bei ausstehendem 8K-Treiberupdate prüfe **Treiber & G7 Pro → Treiber verwalten → Reparieren**. Schließe Spiele, prüfe den Download und starte die App als normaler Benutzer. Der experimentelle Kerneltreiber kann Abstürze, Startprobleme oder Datenverlust verursachen. Sorge für eine Wiederherstellungsmöglichkeit und starte bei Aufforderung neu.

## Sources · Quellen

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/tree/9a10cef7a621b0aae6bea8716f99c979d9fab1f0) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/tree/de5bdf7abb1b41aef082005770698f463d8d4fe9) · [Build guide](COMPACT_REBUILD.md) · [Test results](RELEASE_AUDIT.md)

## Checksums

Before running the AppImage, use the following command in your download directory. Compare the entire result with the first row of a trusted copy of this guide.

Prüfe die AppImage vor dem Start im Downloadordner. Vergleiche die vollständige Prüfsumme mit der ersten Zeile einer vertrauenswürdigen Kopie dieser Anleitung.

```sh
sha256sum GameSir-Control-Center-ALPHA-0.1.0.alpha46-x86_64.AppImage
```

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-ALPHA-0.1.0.alpha46-x86_64.AppImage` | `6b33c51b40d16ce564851689b10844ab6b80e28ed1d8856f55db668a2f24130d` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha46-x86_64.AppImage` | `6b33c51b40d16ce564851689b10844ab6b80e28ed1d8856f55db668a2f24130d` |
| `gamesir-native-dkms-0.1.0.alpha3-44-x86_64.pkg.tar.gz` | `ad5d25aa791903d3ab8af84b3605a82a7b0ee73ac53bffa80648482b91efd76f` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha46-Corresponding-Sources.tar.zst` | `bf357f9a3c0f04523301ce495b3d29694efb2854ef61dd89c07837c4ee5900f1` |
| `BUILD_INPUTS.json` | `95ba0a98dae683a4d393dc50968917dcac2cdb14267e88e171055a0298872e9a` |
| `DISTRIBUTION_LOCK.json` | `8b512bde858fb5acafdcf4530d75f5daf3c8ca45550988e262fbe7f703ded31e` |
| `RELEASE_NOTES.md` | `a78c84cf182c9baead7fa93f7527c07653637f106299193389638d939a235990` |
| `SHA256SUMS` | `f06300fec18b3b62e99d8f4eb5434fda8bc74184e42728163b6ea2001235946a` |

## Update catalog · Update-Katalog

Revision 17 of the [signed catalog](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/updates/compact.json) expires on **29 January 2027 at 20:34:17 UTC**. The app verifies the catalog and download. Kernel module signing uses a separate trust chain. The source archive includes the documentation from the build. Follow the [current setup guide](DESKTOP_SETUP.md) for ALPHA.3.

Revision 17 ist bis zum **29. Januar 2027 um 21:34:17 Uhr MEZ** gültig. Die App prüft die Katalogsignatur und die heruntergeladene AppImage. Die Signatur des Kernelmoduls ist davon unabhängig. Im Quellarchiv liegt die Dokumentation vom Zeitpunkt des Builds. Für ALPHA.3 gilt die [aktuelle Anleitung](DESKTOP_SETUP.md#bedienung).
