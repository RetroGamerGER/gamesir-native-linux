# G7 Pro 8K · autonomous motion in driver -42

The regular DKMS package builds gs_native and gs8_motion together. The
AppImage is optional during play. The separate alpha39 DKMS installation
is incompatible with this package and requires a separate migration.
Do not install the new sources using the prototype's dkms.conf.

## Direct HID input over 2.4 GHz

The Phantom Blade Zero receiver in HID mode uses product ID `3537:10b8`.
Driver -42 supports direct handoff on the measured receiver revisions
`0137` and `0142`. Both have the same two HID report descriptors. A product
ID alone cannot identify the edition or the paired controller's firmware.
The manager and module check the product name, full USB speed and both
descriptors before a handoff. The module also checks the interface,
endpoint and interval layout. Only the gamepad interface (IF0) changes
from usbhid to gs8_motion. The composite interface (IF1) stays with usbhid
and receives no commands from this driver.

An unrecognized receiver revision stays on its existing driver. The USB
add rule skips it, boot enumeration makes no claim, and the kernel rejects
even a manual acquire request before detaching anything. This preserves
basic HID input. A descriptor match by itself cannot establish a safe
return to basic input after enabling extended reports.

Once both Linux input nodes exist, the driver listens first. If necessary
it sends the [SDL extended-input request](https://github.com/libsdl-org/SDL/blob/a7d62f06fb3f1266f2ff9d455aff9b7f833c3521/src/joystick/hidapi/SDL_hidapi_gamesir.c#L176-L197)
on IF0 once per start or resume. It requires a valid 37-byte report within
a bounded wait. Failed probes attempt to restore usbhid on the same instance.
The kernel reports ordinary inputs, separate L4/R4/L5/R5 buttons and a
paired motion sensor without needing the app. A 200 ms silence releases
keys and centers axes. The app reads Linux input events. It does not send
a second start request. Battery, profiles, polling-rate control and rumble
are unavailable through this path.

**Power off the controller before removing, repairing or replacing a driver
that owns a 10b8 receiver.** Leave the receiver plugged in. Extended reports
can persist after closing a reader, and generic HID cannot interpret them.
If normal input fails after a probe error, power the controller off and on.
There is no established command to restore simple reports. No return to xpad
or change to 0928 is requested. A failed handoff is not a verified recovery.

Separate wireless diagnostics confirmed raw gyro, four distinct extra
buttons and recovery after a controller power cycle on both receiver
revisions. For `0142`, the decoder also read both sticks, analog triggers,
the D-pad, standard and special buttons and all six motion channels.
The active-profile and version reads returned no usable reply and the
live request produced no battery report on IF1. This test ran the C
decoder outside the kernel. Integrated USB handoff, suspend, axis
orientation and application mappings still need physical confirmation.
The IMU scale uses SDL's assumptions. Named paddle mappings vary by game.

## XInput activation and ownership

* The systemd boot job and USB add rule select 14 explicit USB IDs. The
  manager checks the firmware, report descriptor and current bindings.
  A privileged request names the exact bus, device, product and three
  sysfs inodes. The kernel checks the USB instance and interface layout
  again. Only IF0 is transferred from xpad. Failed probes attempt to
  restore xpad on this same device. The manager checks for both matching
  Linux input nodes and the native motion status.
* IF1 continues to use usbhid. The companion HID driver gs8_sensors takes
  over from hid-generic for the listed IDs when the module loads. It
  retains normal HID inputs and hidraw, which may be re-enumerated.
  Outside a checked pairing it does not request motion data. The kernel
  requires the vendor reports 0x0f, 0x10 and 0x12 with the expected layout.
  It uses the 0xf2 heartbeat and the observed 0x0b profile read for Phantom
  startup/recovery. There is no profile write, firmware or mode switch.
* The paired Linux gamepad and sensor share a unique session identifier.
  Valid 0x12 reports provide angular rate, acceleration, L4/R4/L5/R5
  (BTN_TRIGGER_HAPPY1–4), M (BTN_TRIGGER_HAPPY5) and Share (KEY_RECORD).
  Standard controls still come from IF0. Firmware remaps can additionally
  emit a regular button. This driver does not rewrite those mappings.
* A missing or malformed motion stream expires after at most the nominal
  200 ms watchdog interval plus scheduler latency. Motion and extra buttons
  are neutralized. A duplicate tick cannot refresh the timeout or wake
  an expired input. On the Phantom receiver (0928), a single lost 8 ms
  report may leave a 3400–3600 tick gap. Only when host time also advances
  by 12–20 ms (subject to kernel clock resolution) does the next real
  sample update motion and keys without an intermediate release. Both
  interfaces must be resumed before reports can restart. A replacement
  HID child may rejoin only on the same pinned USB interface. Full USB
  re-enumeration requires a new managed handoff.
* IF0 motion_state is waiting, live or stopped. pad_state tracks the
  standard gamepad separately. A live reading does not prove a specific
  game's mapping. There is no writable motion device. The app can read
  the same HID reports independently for its cube and profile controls.
* Idle 0575 stays excluded. On Phantom, 0927/0229 and 0928/0137 are the
  cable and wireless combinations measured during alpha39 development.
  Driver -41 added 0927/0242 and 0928/0142. Linux tests with 0928/0142
  confirmed input, motion and profile access over radio. Testing 0927/0242
  on Linux hardware is pending. The XInput revision checks are unchanged.
  No firmware update is performed. Six other editions are experimental.
  [Earlier hardware observations](../../docs/PHANTOM_ALPHA39.md)

## Maintenance

Close clients before unbinding or updating. The file
/etc/gamesir-8k-motion.disabled blocks new managed claims only. During
package removal or upgrade the guard calls the installed gs8_manage.py
release-all under the pairing lock. It requires verified return to xpad for
each matching XInput interface. Failed or ambiguous handoffs block removal.
Exclusive maintenance software must have the interface to itself. Do not
force a rebind or unload. The optional profile-to-stick mapping is unrelated
to native Linux sensor output.

## Offline checks

Run from the repository root with Python 3, Clang and GCC.

```sh
python3 -IB experimental/gs8_motion/test_adapter.py
python3 -B experimental/gs8_motion/test_manage.py
python3 -IB experimental/gs8_motion/test_motion.py
python3 -IB experimental/gs8_motion/test_direct.py
python3 -IB experimental/gs8_motion/test_receiver.py
udevadm verify experimental/gs8_motion/70-gamesir-8k-motion.rules
systemd-analyze verify experimental/gs8_motion/gamesir-8k-motion@.service
```

These fixtures exercise logic with simulated input devices. They cannot
verify real USB timing, PM ordering or scheduling under load.
