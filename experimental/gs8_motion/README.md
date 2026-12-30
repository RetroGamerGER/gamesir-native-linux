# G7 Pro 8K · managed Linux motion

The local alpha39 experiment has two parts. The [AppImage](../../docs/PHANTOM_ALPHA39.md)
renders the cube from HID motion with or without the Linux module. The separate
DKMS module pairs a Linux gamepad with a motion sensor for SDL clients. The
AppImage still contains the regular driver -38 and does not install or remove
the extra module.

## Ownership and data flow

* Loading the module alone leaves existing bindings alone. There is no USB
  alias. The boot service and USB add rule request a handoff for 3537:0927
  revision 0229 and 3537:0928 revision 0137. Black, White, Royal2,
  Championship, Aimlabs and Nioh 3 are experimental (12 explicit IDs).
  The alternate 10b8 mode is excluded. Unknown descriptors keep xpad.
  No physical tests of the six additional editions have been performed.
* The root-only operations `acquire` and `release_xpad` take six decimal
  fields separated by one space, followed by a newline. They identify the
  bus number, device number, product ID, USB device inode and both interface
  inodes. The kernel checks the descriptor layout and current owner on the
  pinned USB instance. Only interface 0 changes. Interface 1 stays on
  usbhid. A failed native probe attempts to return the same free interface
  to xpad. The manager checks for matching input nodes and a sensor feed.
* `pad_state` reports `waiting` until the first valid gamepad report,
  `confirmed` after that report, and `stopped` when reception stops.
  A quiet controller may take many seconds to send a first change. Rumble
  stays gated until valid input. A confirmed report gives no ongoing
  guarantee about the wireless link.
* Open alpha39 and choose **Connect 8K** to supply motion samples. Keep it
  connected while playing. The paired inputs alone do not provide motion.
  The udev rule grants the active seat user access to the matching feed.
  Their processes can supply motion, so only one writer is admitted and
  only motion axes are emitted. Values clear after a 200 ms timeout or
  immediately on pause or close. No automatic profile or rate changes.
* The manager is a short oneshot. It does not subscribe to driver bind
  events, rebind on shutdown or continuously fight for a released interface.
  The disable flag `/etc/gamesir-8k-motion.disabled` prevents future managed
  handoffs. It does not interrupt an existing connection. Before removing
  the DKMS module, disable the service and hotplug rule, close clients and
  disconnect the 8K, or explicitly return the pinned device to xpad.

## Offline regression tests

From the repository root, use Python 3, Clang, GCC, Linux userspace headers
and both compilers' address and undefined-behavior sanitizers.

```sh
python3 -IB experimental/gs8_motion/test_adapter.py
python3 -B experimental/gs8_motion/test_manage.py
udevadm verify experimental/gs8_motion/70-gamesir-8k-motion.rules
systemd-analyze verify experimental/gs8_motion/gamesir-8k-motion@.service
```

These tests do not load a module or model actual USB scheduling. The
separate Kbuild target needs matching kernel headers. When staging it in
a temporary path without spaces, keep the relative layout of this directory
and `src/gs_protocol.c`, `src/gs_protocol.h` and `src/gs_g7_receivers.h`.
See `scripts/kernel_toolchain.py` for the kernel-specific build flags.

The first live tests used an earlier single-session build. See the [trial
results](../../docs/PHANTOM_ALPHA39.md) for what they establish. A temporary
session does not establish hotplug, boot, suspend or game compatibility.
