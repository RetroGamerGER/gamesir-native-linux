# G7 Pro 8K · Control Center alpha45 and driver -43

## XInput for every listed edition

Use the USB cable or 2.4 GHz receiver. If the app shows **XInput required**,
hold **View + Menu** together for **2 seconds** and release both. These are
the two small buttons to the left and right of the GameSir logo. Leave M
alone. The app shows their position and automatically opens the controls
when it detects XInput. The guide is available in English and German.

| G7 Pro 8K edition | XInput cable | XInput receiver |
| --- | --- | --- |
| Nioh 3 | `10c7` | `10c8` |
| Aimlabs | `10c5` | `10c6` |
| Royal2 | `1032` | `1033` |
| Championship | `10b7` | `10b9` |
| Black | `1034` | `1035` |
| White | `0913` | `0914` |
| Phantom Blade Zero | `0927` | `0928` |

The shared HID identity `3537:10b8` does not identify an edition. The app
uses USB metadata only and shows the same guide on every revision. There
is no HID mode activation, input reader, automatic USB switch, setup prompt
or firmware update on this identity. The [driver](../experimental/gs8_motion/README.md)
leaves it with Linux. A generic Switch ID alone cannot identify a GameSir.

In XInput mode, interface 0 carries the controls and the separate vendor
HID interface 1 still provides settings and sensor reports. The app checks
both interfaces before opening a session. The table lists recognised IDs.
Physical evidence below concerns the Phantom Blade Zero. The other editions
remain experimental. The regular G7 Pro uses its own native driver.

**Upgrading from an older test build** — if a previous driver still owns a
`10b8` receiver, turn off the controller before updating. The receiver can
stay connected. This prevents a live extended stream from being left with
the generic HID driver. No extra action is needed for an idle receiver.

## Earlier alpha44 and driver -42 HID observations

On a physical Phantom Blade Zero with receiver revision `0142`, the existing
decoder accepted 77,531 of 77,532 reports in a separate Linux measurement.
One report failed validation. All four stick axes, both triggers, the D-pad,
the standard controls, the upper L5/R5 and rear L4/R4 buttons, and three
axes each of gyro and acceleration were observed. Profile and firmware
queries on the second interface produced no usable response. These are
observations from a separate test before installing -42.

After the extended reader closed, ordinary Linux input remained silent
for 33 seconds despite button and stick movement. Power cycling the
controller restored A, B and all four stick axes with the receiver still
plugged in. The earlier -42 driver limited the start request to the two
measured receiver revisions `0137` and `0142`. Driver -43 removes this
request entirely.

## Earlier alpha43 and driver -41 snapshot

This is a local development build. The evidence for the updated devices comes
from offline USB captures of one G7 Pro 8K Phantom Blade Zero on Windows.
The table below records the earlier feature set.

| USB ID | Accepted USB device revisions | Firmware display in the app |
| --- | --- | --- |
| 3537:0927, XInput cable | 0229, 0242 | Controller 2.2.9 or 2.4.2 |
| 3537:0928, XInput receiver | 0137, 0142 | Controller and receiver versions, separately |
| 3537:10b8, direct HID | 0137 with the verified layout | No firmware query |

The dashboard reads the versions on the confirmed XInput links. A receiver
can run 1.4.2 while its paired controller still runs 2.2.9. Only a matching
reply establishes both versions. The app can continue to show inputs when
the version read times out. At this stage, USB revision 0142 on 10b8 still required a
separate layout and protocol check. No automatic mode change or firmware flashing
is included.

## Motion and profiles

* The display uses the faster device clock only after reading an active
  8,000 Hz profile and observing the corresponding tick spacing on that
  link. The setting is independent of the number of motion reports per
  second. Linux gyro units and axes remain unchanged.
* The receiver driver handles one missing radio report when the device
  counter and elapsed host time agree. A genuine stall still releases
  the buttons and clears the sensor readings.
* Shift appears as a read-only layer. Switch back physically and reload
  to edit profiles 1–4. Opening a profile never copies another bank.
  The editor preserves custom points and limits changes to recognised
  records. It saves the previous bytes of edited fields privately before
  writing. These records do not back up calibration or firmware.
* The app verifies a polling-rate change by reading the active bank
  again, even if the device keeps its USB address. It never repeats the
  write to force confirmation.

The public [ALPHA.2 notes](G7_PRO_8K.md) describe the older alpha37 build.
