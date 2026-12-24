# GameSir Native Linux PRE-ALPHA.15 · Shutdown Fix After Suspend (Driver -36)

[English](#english) · [Deutsch](#deutsch) · [Release files and notes](https://github.com/RetroGamerGER/gamesir-native-linux/releases/tag/v0.1.0-pre-alpha.15) · [Setup and recovery](DESKTOP_SETUP.md)

**Control Center alpha32 · Driver 0.1.0.alpha3-36 · CachyOS and Garuda Linux · x86-64**

## English

After an interrupted suspend, a G7 Pro receiver can reappear as `0575/usbhid` on the same USB port. Driver `-36` fixes a 75-second delay when shutting down or restarting the PC after this change from `109c`.

- On a red G7 Pro with its receiver plugged into a CachyOS PC, the service took **75.195 s** to stop and failed during power-off with `-35`. We reproduced the same receiver change with `-36`. The service stopped successfully in **1.046 s** during reboot. These times measure the GameSir service alone.
- Full suspend and additional interrupted suspend tests ran in a virtual machine with a simulated receiver. The cause of the wake signal on the physical PC remains open.
- During system shutdown the service verifies the replacement twice and leaves the new USB device alone. Pause, repair and uninstall still require their usual checks. This change does not establish a return to Xbox mode.

**Update** · In alpha25, alpha26, alpha27, alpha28 or alpha31, open GameSir with automatic updates enabled or choose **Check for updates**. If you paused the driver for direct xpad use, choose **Resume** first. For older versions or a first installation, download the [alpha32 AppImage](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.15/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32-x86_64.AppImage), verify its SHA-256, allow execution and open it as your normal user. Close games first. Driver setup requires system authorization and allows programs on your account to control all four motors. Restart if prompted.

**Experimental kernel driver.** Crashes, boot failures and data loss are possible. Use a test system you can recover.

## Deutsch

Nach einem abgebrochenen Standby kann sich der G7-Pro-Empfänger am selben USB-Anschluss als `0575/usbhid` melden. Treiber `-36` behebt die 75 Sekunden Wartezeit, die nach diesem Wechsel von `109c` beim Ausschalten oder Neustarten auftreten konnten.

- Am roten G7 Pro unter CachyOS blieb der Empfänger eingesteckt. Mit `-35` endete der Dienst beim Ausschalten nach **75,195 s** mit einem Fehler. Mit `-36` konnten wir den gleichen Empfängerwechsel auslösen. Beim Neustart stoppte der Dienst nach **1,046 s** erfolgreich. Die Zeiten beziehen sich nur auf den GameSir-Dienst.
- Vollständige und weitere abgebrochene Standby-Vorgänge haben wir in einer virtuellen Maschine mit simuliertem Empfänger geprüft. Was den echten PC geweckt hat, ist weiterhin offen.
- Beim Herunterfahren prüft der Dienst den Gerätewechsel zweimal. Er sendet keine USB-Befehle an das neue Gerät. Die Prüfungen für Pause, Reparatur und Deinstallation bleiben bestehen. Die Rückkehr in den Xbox-Modus ist damit weiterhin unbestätigt.

**Update** · Öffne in alpha25, alpha26, alpha27, alpha28 oder alpha31 die App mit aktivierter Update-Automatik oder wähle **Updates prüfen**. Hast du für die direkte Übergabe an xpad pausiert, wähle zuerst **Fortsetzen**. Bei älteren Versionen oder einer Erstinstallation genügt die [AppImage alpha32](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.15/GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32-x86_64.AppImage). Prüfe die SHA-256-Summe, erlaube die Ausführung und öffne die Datei als normaler Benutzer. Schließe vorher deine Spiele. Bestätige die Treibereinrichtung im Systemdialog. Programme deines Kontos erhalten dabei Zugriff auf alle vier Motoren. Starte neu, falls die App dazu auffordert.

**Experimenteller Kernel-Treiber.** Abstürze, Startprobleme und Datenverlust sind möglich. Verwende ein Testsystem, das du wiederherstellen kannst.

## Checksums

Run this command in the download folder. Compare the entire result with the first row below using a trusted copy of this guide. If it differs, do not open the file.

Führe diesen Befehl im Downloadordner aus. Vergleiche den vollständigen Wert mit der ersten Zeile der Tabelle in einer vertrauenswürdigen Kopie dieser Anleitung. Öffne die Datei nur bei Übereinstimmung.

```sh
sha256sum GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32-x86_64.AppImage
```

[Signed catalog · Signierter Katalog](../updates/compact.json) · Revision 14 · 23 January 2027 at 17:37:30 UTC

[App source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/7faeb341492e0dd613ecfd81b4ef50e387ea6c27) · [Driver source](https://github.com/RetroGamerGER/gamesir-native-linux/commit/f497ea0887fbaf7bb3ba9444798f39ec4f09f891) · [SHA256SUMS](https://github.com/RetroGamerGER/gamesir-native-linux/releases/download/v0.1.0-pre-alpha.15/SHA256SUMS)

Use the [public build guide](COMPACT_REBUILD.md) with the corresponding source archive.
The source kit includes the previous alpha31 guide. The last row
covers the checksum list itself.

Verwende zum Nachbauen die [öffentliche Anleitung](COMPACT_REBUILD.md) mit dem
Quellarchiv. Die mitgelieferte Anleitung beschreibt noch alpha31.
Die letzte Zeile enthält die Prüfsumme der Liste selbst.

| File · Datei | SHA-256 |
| --- | --- |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32-x86_64.AppImage` | `8ca293f3393a121dd4d8569680c0451114ca9c068bc08cdaa05b8c57d96bd95b` |
| `gamesir-native-dkms-0.1.0.alpha3-36-x86_64.pkg.tar.gz` | `d8ec67a45569977d237eb14dddb599c48ebc0fb59ed4d8a695ba6cd84492f95e` |
| `GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32-Corresponding-Sources.tar.zst` | `f7a0ef1d761884e9d874d2a23b0e53f596d8141a2be6ea8ec3ed4ba05c16e479` |
| `BUILD_INPUTS.json` | `7e7a8ac7ac9819086915ecfbbed41ede6ab8bd58ca2a56fd65ba27092d4c43bf` |
| `DISTRIBUTION_LOCK.json` | `3bce053dcf72cd78b67b3ec80d62818fb3a79040b20e64f3879ef02ebc5212b0` |
| `RELEASE_NOTES.md` | `ee1c2b39f4cf51b85c966c6fc9727c05baab245ad49e1eb599385d00c8f329cd` |
| `SHA256SUMS` | `a942b2908b29a26e7b3d97f6223091876a2e528d099e3c3c010d364fa76c2e57` |
