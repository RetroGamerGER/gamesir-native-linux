# GameSir Native Linux ALPHA.1 · 20 G7 Pro Receiver Profiles (Driver -37)

**[Download ALPHA.1 · AppImage alpha33](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/GameSir-Control-Center-ALPHA-0.1.0.alpha33-x86_64.AppImage)** · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/SHA256SUMS) · CachyOS & Garuda Linux · x86-64

[GitHub release](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.16) · [Deutsch](#deutsch) · [Verification](#checksums) · [Receiver profiles](G7_PRO_VARIANTS.md)

## English

[Get the AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/GameSir-Control-Center-ALPHA-0.1.0.alpha33-x86_64.AppImage) and verify its checksum before launching it. On a first installation, mark the file executable in its properties. If GameSir is paused with the Xbox driver active, choose **Resume** before updating.

Our first ALPHA brings the G7 Pro family to **20 supported 2.4 GHz receiver profiles**. Driver `0.1.0.alpha3-37` adds 16 experimental profiles to Standard, Zenless Zone Zero, Dragon’s Dogma 2 and Sunset BLVD. The new profiles have been tested in simulation. The app shows the receiver profile and offers stick calibration, vibration, gyro and input tests.

- On a red G7 Pro (`3537:109c`) under CachyOS, the switch from `-36` to `-37` worked with the receiver plugged in and no reboot. We read 100 valid samples after reconnection. This hardware test used the earlier alpha33 interface with the identical driver package.
- White shares USB ID `3537:1004` with the T4 Kaleid. The driver also checks the product name and USB interfaces. Check actual input after pausing on White.
- **Does your edition work?** [Tell us your edition, USB ID and which features you tried](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml). The app opens the form on request. Leave out personal data and serial numbers.

**Updating** · With automatic updates enabled, open alpha25, 26, 27, 28, 31 or 32. For an older version or a first installation, download the ALPHA file above. Both AppImages are identical. The old filename and technical tag let earlier updaters find this release. You only need one file.

**Experimental kernel driver.** Crashes, boot failures and data loss are possible. Use a recoverable test system. Close games, verify the checksum and run the executable AppImage as your normal user. Approve the driver installation in the system dialog. Programs running as your user can then control all four motors. Restart if prompted.

## Deutsch

Prüfe vor dem Start die Prüfsumme der AppImage und mache sie in den Dateieigenschaften ausführbar. Falls du GameSir pausiert hast und der Xbox-Treiber aktiv ist, wähle vor dem Update **Fortsetzen**.

Unsere erste ALPHA unterstützt **20 Empfängerprofile für den G7 Pro im 2,4-GHz-Modus**. Treiber `0.1.0.alpha3-37` ergänzt Standard, Zenless Zone Zero, Dragon’s Dogma 2 und Sunset BLVD um 16 experimentelle Profile. Für diese neuen Profile liegen bislang Simulationen vor. Die App zeigt das erkannte Profil und bietet Stick-Kalibrierung, Vibration, Gyro- und Eingabetests an.

- Am roten G7 Pro (`3537:109c`) unter CachyOS gelang das Update von `-36` auf `-37` mit eingestecktem Empfänger ohne Neustart. Danach waren alle 100 Messungen gültig. Für den Hardwaretest haben wir die frühere alpha33-Oberfläche mit demselben Treiberpaket verwendet.
- White und T4 Kaleid teilen die USB-ID `3537:1004`. Der Treiber prüft deshalb auch Produktname und USB-Schnittstellen. Prüfe bei White nach dem Pausieren die tatsächlichen Eingaben.
- **Funktioniert deine Edition?** [Bestätige bitte die Edition, USB-ID und getesteten Funktionen auf GitHub](https://github.com/RetroGamerGER/gamesir-native-linux/issues/new?template=controller.yml). Die App öffnet das Formular auf Wunsch. Lass persönliche Daten und Seriennummern weg.

**Aktualisieren** · Öffne alpha25, 26, 27, 28, 31 oder 32 mit aktivierter Update-Automatik. Bei einer älteren Version oder der ersten Installation genügt die [ALPHA-AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.16/GameSir-Control-Center-ALPHA-0.1.0.alpha33-x86_64.AppImage). Die beiden AppImages sind bytegleich. Den bisherigen Dateinamen und den technischen Tag brauchen die älteren Updater. Du brauchst nur eine Datei.

**Experimenteller Kernel-Treiber.** Abstürze, Startprobleme und Datenverlust sind möglich. Nutze ein wiederherstellbares Testsystem. Schließe Spiele, prüfe die Prüfsumme und öffne die ausführbare AppImage als normaler Benutzer. Bestätige die Installation im Systemdialog. Programme deines Kontos erhalten dabei Zugriff auf alle vier Motoren. Starte neu, falls die App dazu auffordert.

## Sources · Quellen

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/tree/42e25b8d8d236ab2e249e522a544c816093798e1) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/tree/1c5b2d9ae08cdeeed1d0a1c6c353274d661c04b2) · [Build guide](https://github.com/RetroGamerGER/gamesir-native-linux/blob/main/docs/COMPACT_REBUILD.md)

**AppImage SHA-256** `0fa6f6cf23d02415e40eec254d9ef86fd8af155c745d9410c3b1c5803949869e`

## Checksums

In the download directory, run the command below and compare the entire result with the first row in a trusted copy of this guide. If it differs, do not open the file.

Führe den Befehl im Downloadordner aus und vergleiche die vollständige Prüfsumme mit der ersten Zeile einer vertrauenswürdigen Kopie dieser Anleitung. Öffne die Datei nur bei Übereinstimmung.

```sh
sha256sum GameSir-Control-Center-ALPHA-0.1.0.alpha33-x86_64.AppImage
```

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-ALPHA-0.1.0.alpha33-x86_64.AppImage` | `0fa6f6cf23d02415e40eec254d9ef86fd8af155c745d9410c3b1c5803949869e` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha33-x86_64.AppImage` | `0fa6f6cf23d02415e40eec254d9ef86fd8af155c745d9410c3b1c5803949869e` |
| `gamesir-native-dkms-0.1.0.alpha3-37-x86_64.pkg.tar.gz` | `85dcfa812356b0da5e5c5612a70e26a045c367c2115c403249c49035a271c4f6` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha33-Corresponding-Sources.tar.zst` | `276e87f4d36f9ddcc6b4b4f87cc873e57c15c38871b7e2ff75da46b96f7fbdaa` |
| `BUILD_INPUTS.json` | `332afa4a6e7a07f77875469582befce79cb7fb69519a1b9e0cf27de4c52b43a9` |
| `DISTRIBUTION_LOCK.json` | `71b8f146b6a0e7f7940029507c721ff20292c197d0f5ca96b21fc98b4ef02c19` |
| `RELEASE_NOTES.md` | `df71fc29c0db1d9ab881d9325d9bf96c18e6a0bd799a8a635d5b927d777664bb` |
| `SHA256SUMS` | `712a383471047bca0387147286e8da411a6b48194397f2896f3645c723972cc9` |

## Update catalog · Update-Katalog

Revision 15 of the [signed compact catalog](https://github.com/RetroGamerGER/gamesir-native-linux/blob/0e6f798310643444776948ce2c251f258244b687/updates/compact.json) expires on **24 January 2027 at 15:12:47 UTC**. The embedded updater verifies the signature and the AppImage digest. The public verification key is pinned in the app. Kernel module signing uses a separate trust chain.

Revision 15 ist bis zum **24. Januar 2027 um 16:12:47 Uhr MEZ** gültig. Die App prüft die Katalogsignatur und die Prüfsumme der AppImage. Die Signatur des Kernelmoduls ist davon unabhängig. [Weitere Hinweise zu Updates](COMPACT_UPDATES.md#deutsch)
