# GameSir Native Linux v0.1.0-pre-alpha.5

This is an experimental **driver-only** update for manual installation. Thanks to Micael Dias (@mdias) for [PR #1](https://github.com/RetroGamerGER/gamesir-native-linux/pull/1).

- The native driver reports battery percentage and charging status through Linux power_supply for UPower and desktops such as KDE Plasma. The PR also adds reporting for the matching G7 Pro HID interface.
- If per-device battery setup fails, input continues with no battery entry.

## What was verified

On CachyOS, the standard wireless receiver (3537:109c) was tested with the same battery patch on the maintainer's local driver baseline. UPower/KDE showed the percentage and both charging and discharging; the four paddles worked and gyro was checked in Eden and Steam Input. The published package is built from public main, not from that local test build. The public source passed the offline test suite, including both battery harnesses, and the packaged source built against CachyOS 7.3.8-1 and 6.18.67-1 LTS headers. The revised HID/ZZZ paths were not retested live by the maintainer.

## Download and install

Use the x86-64 DKMS package and SHA256SUMS below, the matching package recipe, or the full source archive. The DKMS package contains source; it is not a precompiled module. Install matching headers for your kernel and follow [the manual installation and rollback guide](https://github.com/RetroGamerGER/gamesir-native-linux/blob/v0.1.0-pre-alpha.5/docs/INSTALLATION.md). Close Deadband and review any persistent manager pause before resuming the native driver after an upgrade.

The public package revision 0.1.0.alpha3-20.1 updates public -20; do not use it to downgrade a newer local build. The Control Center AppImages and signed update catalog are unchanged. This package is not offered through the in-app update check. Build metadata omits the build machine's unrelated installed-package inventory; the matching PKGBUILD and source are included.
