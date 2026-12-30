# G7 Pro 8K · autonomous motion in driver -39

The regular DKMS package builds gs_native and gs8_motion together. The
AppImage is optional during play. The separate alpha39 DKMS installation
is incompatible with this package and requires a separate migration.
Do not install the new sources using the prototype's dkms.conf.

## Activation and ownership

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
  are neutralized. A duplicate tick never refreshes this timeout. Both
  interfaces must be resumed before reports can restart. A replacement
  HID child may rejoin only on the same pinned USB interface. Full USB
  re-enumeration requires a new managed handoff.
* IF0 motion_state is waiting, live or stopped. pad_state tracks the
  standard gamepad separately. A live reading does not prove a specific
  game's mapping. There is no writable motion device. The app can read
  the same HID reports independently for its cube and profile controls.
* The alternative mode 10b8 and idle 0575 remain excluded. On Phantom,
  0927/0229 and 0928/0137 are the cable and wireless combinations measured
  during alpha39 development. Six other editions are experimental.
  [Earlier hardware observations](../../docs/PHANTOM_ALPHA39.md)

## Maintenance

Close clients before unbinding or updating. The file
/etc/gamesir-8k-motion.disabled blocks new managed claims only. During
package removal or upgrade the guard calls the installed gs8_manage.py
release-all under the pairing lock. It requires verified return to xpad for
each matching interface. Failed or ambiguous handoffs block removal.
Exclusive maintenance software must have the interface to itself. Do not
force a rebind or unload. The optional profile-to-stick mapping is unrelated
to native Linux sensor output.

## Offline checks

Run from the repository root with Python 3, Clang and GCC.

```sh
python3 -IB experimental/gs8_motion/test_adapter.py
python3 -B experimental/gs8_motion/test_manage.py
python3 -IB experimental/gs8_motion/test_motion.py
udevadm verify experimental/gs8_motion/70-gamesir-8k-motion.rules
systemd-analyze verify experimental/gs8_motion/gamesir-8k-motion@.service
```

These fixtures exercise logic with simulated input devices. They cannot
verify real USB timing, PM ordering or scheduling under load.
