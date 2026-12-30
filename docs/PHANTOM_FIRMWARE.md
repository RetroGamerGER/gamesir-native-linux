# Phantom Blade Zero · Control Center alpha43 and driver -41

This is a local development build. The evidence for the updated devices comes
from offline USB captures of one G7 Pro 8K Phantom Blade Zero on Windows.
A Linux hardware check with the updated firmware is still pending.

| USB ID | Accepted USB device revisions | Firmware display in the app |
| --- | --- | --- |
| 3537:0927, XInput cable | 0229, 0242 | Controller 2.2.9 or 2.4.2 |
| 3537:0928, XInput receiver | 0137, 0142 | Controller and receiver versions, separately |
| 3537:10b8, direct HID | 0137 with the verified layout | No firmware query |

The dashboard reads the versions on the confirmed XInput links. A receiver
can run 1.4.2 while its paired controller still runs 2.2.9. Only a matching
reply establishes both versions. The app can continue to show inputs when
the version read times out. USB revision 0142 on 10b8 still needs a separate
layout and protocol check. No automatic mode change or firmware flashing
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
