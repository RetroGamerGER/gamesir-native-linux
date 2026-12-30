# G7 Pro 8K · Phantom Blade Zero · lokaler Versuch mit alpha39

## Gyro in der App

Nach **8K verbinden** öffnet **Gyro** den Test mit dem 3D-Würfel. Die
Stick-Zuordnung darf auf „Aus“ bleiben. **Zentrieren** setzt nur die Ansicht
zurück. Die Orientierung ist relativ und kann mit der Zeit abweichen. Bei
einem Signalausfall wird die letzte Bewegung nicht weitergerechnet.

An einer Phantom Blade Zero wurden am Kabel (3537:0927, bcdDevice 0229)
und am Empfänger (3537:0928, 0137) die drei Drehrichtungen beobachtet.
Andere 8K-Firmwarestände behalten die bestehenden Bedienelemente. Die
neue Auswertung verändert weder Abfragerate noch Controllerprofil.

| Messung | Funk | Kabel |
|---|---:|---:|
| Ausgewertete Live-Berichte | 22.482 | 25.503 |
| Erweiterte Berichte pro Sekunde, ungefähr | 125 | 250 |
| Waagerechte Linksdrehung, geschätzte Hauptachse | 94° | 93° |
| Rückdrehung, geschätzte Hauptachse | −97° | −93° |

Die Werte beschreiben die erweiterten HID-Berichte. Sie messen weder die
XInput-Abfragerate noch die interne Abtastrate des Sensors. Die Handbewegungen
bestätigen die Achsen und die Größenordnung. Eine präzise Kalibrierung steht aus.

## Report layout and evidence

The existing HID profile/live exchange elicits 64-byte report 0x12. On the
two measured revisions, offsets 13/15/17 are signed little-endian angular
rates. Positive X raises the USB edge, positive Y turns it left, positive Z
raises the right grip. Offsets 19/21/23 track gravity at rest and respond to
linear motion. In the neutral position the second component was near +8192.
Use 2000 / 32768 degrees/s per count and 8192 counts/g as experimental scales.
A flat left turn also produced a smaller Z component. No exact board alignment,
factory offset or sensor part number is inferred.

The wrapping little-endian counter at offset 10 advanced approximately
216,000 counts/s against host monotonic time. The decoder uses its differences
to space samples from a single queued read. It excludes stale frames, ignores
duplicates and starts a fresh segment on a clock discontinuity. The motion
path requires an identified controller, valid layout, fresh non-empty gamepad
data and plausible report structure. The profile field named gyro only selects
stick mapping. It is not a sensor sample.

## Optional Linux experiment

The ordinary alpha39 AppImage still packages the released DKMS driver -38.
The separate [gs8_motion test module](../experimental/gs8_motion/gs8_motion.c)
does not autoload and is not installed by the app. It requires a separately
approved, supervised test on a specific existing USB instance. Do not treat
it as a persistent installation, a production driver or an automatic fallback.

On the test host xpad returned ENOENT for EVIOCGUNIQ. SDL could not associate
a standalone sensor with that pad. The experiment registers a Linux sensor
before registering the matching gamepad and gives both a shared, nonempty
instance ID. Only interface 0 changes ownership. Interface 1 stays on usbhid.
The app sends verified input reports to a restricted per-interface node only
when this module is bound. The kernel feed emits angular velocities and
acceleration only. A timeout, pause or close clears the previous values.
The app must be connected and polling. Without access to that node the local
cube is still available. “Linux-Sensor aktiv” confirms a successful transfer,
not that a specific game has selected or enabled the sensor.

A module build, simulated SDL probes and live SDL measurements are separate
checks. Steam Input and Eden each need their own application-level acceptance.
