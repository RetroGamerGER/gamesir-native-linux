# G7 Pro 8K Phantom Blade Zero · Local alpha38

This local build keeps driver `0.1.0.alpha3-38` for standard G7 Pro devices.
Phantom Blade Zero uses a separate HID channel alongside xpad. The ALPHA.2
release notes describe the earlier alpha37 build.

## Einrichtung

1. Schließe Spiele und andere Konfigurationsprogramme. Verbinde die Phantom
   Blade Zero über ein USB-Datenkabel oder über ihren 2,4-GHz-Empfänger.
2. Wähle **USB einrichten**. Bei `3537:10b8` kann die App die Edition nicht
   unterscheiden. Bestätige nur, wenn du eine Phantom Blade Zero verwendest.
   Gib dein Systempasswort im Dialog des Desktops ein.
3. Im HID-Modus halte **Ansicht und Menü** links und rechts vom Logo zwei
   Sekunden gleichzeitig gedrückt. Lass beide los. Bei bereits aktivem
   XInput stecke das Kabel oder den Empfänger nach der Einrichtung neu ein.
4. Über **8K verbinden** liest du Eingaben und das aktive Profil aus.
   Erwarte `0927` am Kabel oder `0928` über Funk. Nach einer Änderung der
   Abfragerate warte auf die Erkennung und verbinde erneut, um die
   gespeicherte Rate zu prüfen.
5. **Zugriff entfernen** entfernt die eigenen USB-Dateien und die gemeinsame
   Zugriffsregel für die 8K-Modelle. Stecke den Empfänger oder das Kabel
   danach neu ein. Bei Konflikten bleiben fremde Einstellungen erhalten.

## Setup

1. Close games and other controller tools. Connect via USB data cable or
   the 2.4 GHz receiver. Select **Set up USB**. The HID fallback ID
   `3537:10b8` is shared. Confirm only for Phantom Blade Zero.
2. Approve the desktop prompt. In HID mode hold **View + Menu** together
   for two seconds and release. In XInput mode reconnect USB after setup.
3. Select **Connect 8K** to read inputs and the active profile. Look for
   `0927` wired or `0928` wireless. Reconnect after rate changes to check
   the stored value. **Remove access** removes the app's USB setup and its
   shared 8K access rule. Reconnect USB for the change to take effect.

## Technical scope

- First-party measurements on one Phantom Blade Zero before alpha38
  showed a setup error on cable (−71) and receiver (−110). With the USB
  compatibility flag each connection completed one successful test.
  Both provided gamepad input, separate L4/R4/L5/R5 reports over vendor
  HID, battery data and matching settings, including a stored 1,000 Hz
  in all four profiles. These samples do not establish an 8,000 Hz rate,
  live gyro, calibration or compatibility with other editions.
- The [Linux USB quirk parser](https://github.com/torvalds/linux/blob/master/drivers/usb/core/quirks.c)
  maps `r` to the Windows-style configuration descriptor request.
  Related reports for another model appear in
  [Deadband #44](https://github.com/broroeror/deadband/issues/44).
- Only a confirmed setup installs the rule
  `/etc/udev/rules.d/70-gamesir-native-g7-8k.rules`, the isolated helper
  `/etc/gamesir-native-8k-usb.py` and the one-shot
  `gamesir-native-8k-usb.service` in `/etc/systemd/system` with its
  `sysinit.target.wants` link. The rule grants the active local seat
  access to the vendor HID sibling on the listed 8K IDs. Other applications
  in that session can also use this access. No DKMS transaction is required.
- The helper merges `3537:0927:r` and `3537:0928:r` into the runtime list
  now and at boot. It refuses incompatible overrides, invalid or overlong
  lists and records its original value under `/run` for the current boot.
  Removal restores the list only if it still matches. Neither the boot
  loader nor initramfs is edited. Devices already enumerated at boot
  may still need a USB reconnect or the physical mode switch.
- The app never sends a mode-switch command to `10b8`. A successful
  profile read requires the expected USB layout, vendor report descriptor
  and a stable USB instance. Reconnects invalidate the previous session.
