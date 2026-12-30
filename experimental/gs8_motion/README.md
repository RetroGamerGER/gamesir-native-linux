# Phantom Blade Zero · Linux motion experiment

This is a supervised, single-session test driver for the two measured USB
revisions in [the alpha39 notes](../../docs/PHANTOM_ALPHA39.md). The regular
DKMS package and AppImage do not install this module. The cube works with
xpad on interface 0 and the ordinary HID connection on interface 1.

## Scope

* The module requires an existing xpad device and checks the port, device
  number, PID, revision, both interface objects and endpoint layouts. It
  has no hotplug alias. A handoff needs separate supervision and rollback.
* Only the original interface 0 can be claimed, once. The sensor and pad
  share a per-session identity for SDL pairing. Interface 1 stays on usbhid.
* `pad_state` reports `waiting` until the first valid gamepad report,
  `confirmed` after that report, and `stopped` when reception stops.
  A quiet controller may take many seconds to send a first change. Rumble
  stays gated until valid input. A confirmed report gives no ongoing
  guarantee about the wireless link.
* The app forwards motion reports while connected. The restricted feed
  accepts one writer. Only motion axes are emitted. On loss of the feed,
  values are cleared after 200 ms, or immediately on close or pause.
  The user of the feed must be trusted to supply genuine motion samples.

## Offline regression test

Run from the repository root with Python 3, Clang, GCC, Linux userspace
headers and both compilers' address and undefined-behavior sanitizers.

```sh
python3 -IB experimental/gs8_motion/test_adapter.py
```

The test compiles the USB checks, report decoder, input mapping and receive
callbacks against in-memory fixtures. It covers idle registration, the first
valid packet, failure and neutralization, input ranges and the reserved
rumble prefix. It does not load a module or model actual USB scheduling.

The separate Kbuild target needs matching kernel headers. When staging it in
a temporary path without spaces, keep the relative layout of this directory
and `src/gs_protocol.c`, `src/gs_protocol.h` and `src/gs_g7_receivers.h`.
See `scripts/kernel_toolchain.py` for the kernel-specific build flags.

## Limits

The measured session required the app to stay connected. A production
installation would need a persistent, narrowly scoped handoff and recovery
path, including unplug, suspend and shutdown handling. The hardware trials
did not cover these paths, live force feedback from the module, or end-to-end
input in Steam and Eden.
