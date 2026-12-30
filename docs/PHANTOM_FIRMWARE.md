# Phantom Blade Zero · Control Center alpha44 and driver -42

## Direct HID input over the receiver

This local build keeps the receiver in HID mode (`3537:10b8`). The
[driver](../experimental/gs8_motion/README.md) handles the extended reports
independently of the app. A compatible gamepad and a paired motion sensor
appear as Linux input devices. The app reads their state automatically.
The gyro view requires a live, matching sensor. If only the gamepad can be
read, its inputs remain available.

| Connection and observed capability | What the app can show |
| --- | --- |
| Standard HID gamepad with matching layout, any USB revision | Ordinary buttons, sticks, triggers and D-pad via Linux |
| Verified extended Linux input | Standard controls and separate L4/R4/L5/R5 buttons |
| Matching live motion sensor | Gyro axes and the 3D cube |
| Unrecognized layout or another product sharing the ID | USB diagnostics only |

The controller and receiver can have different firmware versions. The app
treats the USB revision as device metadata. On HID it cannot confirm the
paired controller firmware, battery status, profile, polling rate or motor
controls. Use the existing XInput path for these features. There is no
automatic change of USB mode or firmware.

## Evidence and limits

On a physical Phantom Blade Zero with receiver revision `0142`, the existing
decoder accepted 77,531 of 77,532 reports in a separate Linux measurement.
One report failed validation. All four stick axes, both triggers, the D-pad,
the standard controls, the upper L5/R5 and rear L4/R4 buttons, and three
axes each of gyro and acceleration were observed. Profile and firmware
queries on the second interface produced no usable response. These are
observations before the new package was installed, not an end-to-end test
of this build.

After the extended reader closed, ordinary Linux input remained silent
for 33 seconds despite button and stick movement. Power cycling the
controller restored A, B and all four stick axes with the receiver still
plugged in. The driver therefore limits the start request to the two
measured receiver revisions `0137` and `0142` with verified interfaces
and report descriptors. Other revisions retain the existing Linux driver.
The app can use their standard input without sending a command. An unknown
revision alone does not establish support for extended reports.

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
